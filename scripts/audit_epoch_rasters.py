"""
Audit and trace exact imagery, acquisition dates, overpass tidal levels,
and authentic raster acreages for each multi-year epoch in View 2.
"""

import json
import datetime
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import ee
from config import load_config
from dashboard_v2 import predict_tide_at_datetime

def audit_epochs():
    cfg = load_config()
    ee.Initialize(project=cfg.get('earth_engine', {}).get('project', 'fuelmode'))

    with open(cfg['paths']['boundary_geojson'], 'r', encoding='utf-8') as f:
        boundary_gj = json.load(f)
    coords = boundary_gj['features'][0]['geometry']['coordinates']
    ee_geom = ee.Geometry.MultiPolygon(coords)

    # 1. 1-meter USGS 3DEP DEM
    dem = ee.ImageCollection('USGS/3DEP/1m').filterBounds(ee_geom).mosaic().clip(ee_geom)
    dem_ft = dem.multiply(3.28084)

    epochs = {
        '2025': ('2025-06-01', '2025-10-31', '2025 Current State'),
        '2022': ('2022-06-01', '2022-10-31', '2022 Marsh Accretion'),
        '2019': ('2019-06-01', '2019-10-31', '2019 Early Colonization'),
        '2016': ('2016-06-01', '2016-10-31', '2016 Post-Breach Baseline'),
    }

    results = {}

    for yr, (s, e, desc) in epochs.items():
        col = ee.ImageCollection('COPERNICUS/S2_SR_HARMONIZED').filterBounds(ee_geom).filterDate(s, e).sort('CLOUDY_PIXEL_PERCENTAGE')
        img = col.first().clip(ee_geom)
        info = img.getInfo()
        props = info['properties']
        scene_id = info['id']
        prod_id = props.get('PRODUCT_ID', 'N/A')
        cloud = props.get('CLOUDY_PIXEL_PERCENTAGE', 0.0)
        time_ms = props.get('system:time_start')
        dt = datetime.datetime.fromtimestamp(time_ms / 1000, tz=datetime.timezone.utc)
        tide_ft = predict_tide_at_datetime(dt)

        nir = img.select('B8').multiply(0.0001)
        red = img.select('B4').multiply(0.0001)
        term1 = nir.multiply(2).add(1)
        term2 = term1.pow(2).subtract(nir.subtract(red).multiply(8)).sqrt()
        msavi = term1.subtract(term2).divide(2).rename('msavi')
        mndwi = img.normalizedDifference(['B3', 'B11']).rename('mndwi')

        rooted_marsh = msavi.gte(0.18).Or(
            dem_ft.gte(5.0).And(dem_ft.lte(7.0)).And(mndwi.lt(0.05)).And(msavi.gte(0.08))
        )
        subtidal_channels = mndwi.gt(0.0).And(dem_ft.lt(4.0))
        shallow_pannes = (
            mndwi.gt(-0.05)
            .And(mndwi.lte(0.10))
            .And(dem_ft.lt(5.0))
            .And(subtidal_channels.Not())
        )
        intertidal_mudflat = (
            dem_ft.gte(2.0)
            .And(dem_ft.lt(5.0))
            .And(mndwi.gt(-0.25))
            .And(mndwi.lte(0.05))
            .And(rooted_marsh.Not())
        )
        upland_levees = dem_ft.gt(7.0)

        mosaic = (
            ee.Image(0)
            .where(subtidal_channels, 1)
            .where(intertidal_mudflat, 3)
            .where(shallow_pannes, 2)
            .where(rooted_marsh, 4)
            .where(upland_levees, 5)
        )

        area_img = ee.Image.pixelArea().divide(4046.8564224) # m2 to acres

        stats = {}
        for c_val, c_name in [(1, 'Subtidal'), (2, 'Pannes'), (3, 'Mudflat'), (4, 'Marsh'), (5, 'Levees')]:
            mask = mosaic.eq(c_val)
            c_area = area_img.updateMask(mask).reduceRegion(
                reducer=ee.Reducer.sum(),
                geometry=ee_geom,
                scale=20,
                maxPixels=1e8
            ).get('area').getInfo()
            stats[c_name] = round(c_area if c_area else 0.0, 1)

        # Also calculate optical-only marsh (MSAVI >= 0.18) vs Topo-Spectral Fused marsh
        opt_marsh_mask = msavi.gte(0.18)
        opt_marsh_area = area_img.updateMask(opt_marsh_mask).reduceRegion(
            reducer=ee.Reducer.sum(),
            geometry=ee_geom,
            scale=20,
            maxPixels=1e8
        ).get('area').getInfo()
        stats['OpticalOnlyMarsh'] = round(opt_marsh_area if opt_marsh_area else 0.0, 1)

        results[yr] = {
            'scene_id': scene_id,
            'product_id': prod_id,
            'overpass_utc': dt.strftime('%Y-%m-%d %H:%M:%S UTC'),
            'tide_navd88_ft': tide_ft,
            'cloud_pct': round(cloud, 4),
            'stats': stats
        }

    print(json.dumps(results, indent=2))
    with open('data/epoch_audit_results.json', 'w', encoding='utf-8') as f:
        json.dump(results, f, indent=2)

if __name__ == '__main__':
    audit_epochs()
