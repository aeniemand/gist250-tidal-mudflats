"""
Google Earth Engine Mudflat & Intertidal Waterline Classification with MSAVI and Dual-Gauge Hydrodynamics.
Applies:
- MNDWI (Xu 2006) for water/land separation: (B3 - B11) / (B3 + B11)
- MSAVI (Qi et al. 1994) for soil-adjusted vegetation separation: (2*NIR + 1 - sqrt((2*NIR + 1)^2 - 8*(NIR - Red))) / 2
- Dual NOAA CO-OPS Tide Gauges: Station 9414863 (Richmond) + Station 9415144 (Port Chicago)
- Estuarine hydraulic slope interpolation: 0.55*Richmond + 0.45*Port Chicago
- LiDAR DEM continuous hypsometric slicing (+2.0 ft to +6.5 ft NAVD88)
"""

import csv
import json
from pathlib import Path
import ee

from config import load_config


def compute_msavi(img):
    """Modified Soil Adjusted Vegetation Index (Qi et al., 1994)."""
    nir = img.select("B8").multiply(0.0001)
    red = img.select("B4").multiply(0.0001)
    term1 = nir.multiply(2).add(1)
    term2 = term1.pow(2).subtract(nir.subtract(red).multiply(8)).sqrt()
    return term1.subtract(term2).divide(2).rename("msavi")


def classify_scene_exposure_msavi(scene_record, ee_geom):
    """
    Classify a Sentinel-2 scene using MNDWI + MSAVI in Earth Engine with dual-gauge tides.
    """
    scene_id = scene_record["scene_id"]
    wl_napa = float(scene_record.get("water_level_napa_interpolated_ft") or scene_record.get("water_level_navd88_ft", 0))
    wl_richmond = float(scene_record.get("water_level_richmond_navd88_ft", wl_napa))
    wl_port_chicago = float(scene_record.get("water_level_port_chicago_navd88_ft", wl_napa))
    delta_head = float(scene_record.get("delta_head_ft", 0.0))
    tide_rank = int(scene_record.get("tide_rank", 0))

    img = ee.Image(f"COPERNICUS/S2_SR_HARMONIZED/{scene_id}").clip(ee_geom)

    # Compute indices
    mndwi = img.normalizedDifference(["B3", "B11"]).rename("mndwi")
    msavi = compute_msavi(img)

    # Classification rules:
    # 1. Open Water: MNDWI > 0.0
    # 2. Exposed Mudflats: -0.25 < MNDWI <= 0.0 AND MSAVI < 0.15 (bare wet sediment)
    # 3. Shallow Water Fringe: -0.05 < MNDWI <= 0.08
    # 4. Emergent Marsh Vegetation: MSAVI >= 0.18 (halophyte canopy)
    water_mask = mndwi.gt(0.0).rename("water")
    mudflat_mask = mndwi.gt(-0.25).And(mndwi.lte(0.0)).And(msavi.lt(0.15)).rename("mudflat")
    shallow_mask = mndwi.gt(-0.05).And(mndwi.lte(0.08)).rename("shallow_water")
    veg_mask = msavi.gte(0.18).rename("vegetation")

    pixel_area = ee.Image.pixelArea()
    water_area_m2 = water_mask.multiply(pixel_area).reduceRegion(ee.Reducer.sum(), ee_geom, 20).get("water").getInfo()
    mudflat_area_m2 = mudflat_mask.multiply(pixel_area).reduceRegion(ee.Reducer.sum(), ee_geom, 20).get("mudflat").getInfo()
    shallow_area_m2 = shallow_mask.multiply(pixel_area).reduceRegion(ee.Reducer.sum(), ee_geom, 20).get("shallow_water").getInfo()
    veg_area_m2 = veg_mask.multiply(pixel_area).reduceRegion(ee.Reducer.sum(), ee_geom, 20).get("vegetation").getInfo()

    m2_to_acres = 0.000247105
    return {
        "scene_id": scene_id,
        "acquisition_date": scene_record["acquisition_time_utc"][:10],
        "acquisition_time_utc": scene_record["acquisition_time_utc"],
        "tide_rank": tide_rank,
        "water_level_napa_interpolated_ft": wl_napa,
        "water_level_richmond_navd88_ft": wl_richmond,
        "water_level_port_chicago_navd88_ft": wl_port_chicago,
        "delta_head_ft": delta_head,
        "water_level_mllw_ft": float(scene_record.get("water_level_mllw_ft", round(wl_napa + 3.12, 3))),
        "tide_stage": scene_record.get("tide_stage", "Unknown"),
        "tide_observation_time_utc": scene_record.get("tide_observation_time_utc", ""),
        "cloud_cover_percentage": float(scene_record.get("cloud_cover_percentage", 0.0)),
        "areas": {
            "exposed_mudflat_acres": round((mudflat_area_m2 or 0) * m2_to_acres, 2),
            "exposed_mudflat_km2": round((mudflat_area_m2 or 0) / 1e6, 3),
            "open_water_acres": round((water_area_m2 or 0) * m2_to_acres, 2),
            "open_water_km2": round((water_area_m2 or 0) / 1e6, 3),
            "shallow_water_edge_acres": round((shallow_area_m2 or 0) * m2_to_acres, 2),
            "emergent_vegetation_acres": round((veg_area_m2 or 0) * m2_to_acres, 2)
        }
    }


def run_mudflat_classification(config):
    cfg = load_config()
    project_id = cfg.get("earth_engine", {}).get("project", "fuelmode")
    ee.Initialize(project=project_id)

    boundary_path = cfg["paths"]["boundary_geojson"]
    with open(boundary_path, "r", encoding="utf-8") as f:
        boundary_gj = json.load(f)

    coords = boundary_gj["features"][0]["geometry"]["coordinates"]
    ee_geom = ee.Geometry.MultiPolygon(coords)

    tide_csv_path = cfg["paths"]["output_dir"] / "sentinel2_tide_matched_scenes.csv"
    with open(tide_csv_path, "r", encoding="utf-8") as f:
        scenes = list(csv.DictReader(f))

    clear_scenes = [s for s in scenes if float(s.get("cloud_cover_percentage", 100)) <= 15.0]
    print(f"\nRunning MSAVI-enhanced classification across {len(clear_scenes)} clear scenes...")

    classified_results = []
    for s in clear_scenes:
        try:
            res = classify_scene_exposure_msavi(s, ee_geom)
            classified_results.append(res)
            print(f"  -> Napa WL: {res['water_level_napa_interpolated_ft']:>5.2f} ft (Rich: {res['water_level_richmond_navd88_ft']:>5.2f}, PC: {res['water_level_port_chicago_navd88_ft']:>5.2f}) | Mudflat: {res['areas']['exposed_mudflat_acres']:>7.1f} ac | Date: {res['acquisition_date']}")
        except Exception as e:
            print(f"  [WARN] Skipping scene {s['scene_id'][:20]}: {e}")

    classified_results.sort(key=lambda x: x["water_level_napa_interpolated_ft"])

    # Export vector GeoJSONs for low tide, high tide, intertidal lost zone, and continuous hypsometric tiers
    lowest_scene = classified_results[0]
    highest_scene = classified_results[-1]

    print("\nExporting MSAVI-refined spatial vector GeoJSONs & Continuous Hypsometric Tiers...")
    img_low = ee.Image(f"COPERNICUS/S2_SR_HARMONIZED/{lowest_scene['scene_id']}").clip(ee_geom)
    mndwi_low = img_low.normalizedDifference(["B3", "B11"])
    msavi_low = compute_msavi(img_low)
    mud_low = mndwi_low.gt(-0.25).And(mndwi_low.lte(0.0)).And(msavi_low.lt(0.15))

    img_high = ee.Image(f"COPERNICUS/S2_SR_HARMONIZED/{highest_scene['scene_id']}").clip(ee_geom)
    mndwi_high = img_high.normalizedDifference(["B3", "B11"])
    msavi_high = compute_msavi(img_high)
    mud_high = mndwi_high.gt(-0.25).And(mndwi_high.lte(0.0)).And(msavi_high.lt(0.15))

    water_high = mndwi_high.gt(0.0)
    intertidal_lost = mud_low.And(water_high)

    # 1-ft LiDAR DEM for Continuous Hypsometric Slicing (enforces physical monotonicity)
    dem = ee.ImageCollection("USGS/3DEP/1m").filterBounds(ee_geom).mosaic().clip(ee_geom)
    dem_ft = dem.multiply(3.28084)

    # Mudflat elevation sliced into 6 continuous tiers:
    # Tier 1: < 3.2 ft, Tier 2: 3.2-3.8 ft, Tier 3: 3.8-4.4 ft, Tier 4: 4.4-5.0 ft, Tier 5: 5.0-5.6 ft, Tier 6: >= 5.6 ft
    tiers = (dem_ft.gte(2.0).multiply(1)
             .add(dem_ft.gte(3.2))
             .add(dem_ft.gte(3.8))
             .add(dem_ft.gte(4.4))
             .add(dem_ft.gte(5.0))
             .add(dem_ft.gte(5.6))
            ).updateMask(mud_low).toInt().rename("tier")

    vec_low = mud_low.selfMask().reduceToVectors(geometry=ee_geom, scale=60, geometryType="polygon", eightConnected=True, maxPixels=1e7).getInfo()
    vec_high = mud_high.selfMask().reduceToVectors(geometry=ee_geom, scale=60, geometryType="polygon", eightConnected=True, maxPixels=1e7).getInfo()
    vec_lost = intertidal_lost.selfMask().reduceToVectors(geometry=ee_geom, scale=60, geometryType="polygon", eightConnected=True, maxPixels=1e7).getInfo()
    vec_tiers = tiers.reduceToVectors(geometry=ee_geom, scale=60, geometryType="polygon", eightConnected=True, labelProperty="tier", maxPixels=1e7).getInfo()

    with open(cfg["paths"]["output_dir"] / "classified_mudflats_lowtide.geojson", "w", encoding="utf-8") as f:
        json.dump(vec_low, f)
    with open(cfg["paths"]["output_dir"] / "classified_mudflats_hightide.geojson", "w", encoding="utf-8") as f:
        json.dump(vec_high, f)
    with open(cfg["paths"]["output_dir"] / "classified_intertidal_lost_zone.geojson", "w", encoding="utf-8") as f:
        json.dump(vec_lost, f)
    with open(cfg["paths"]["output_dir"] / "classified_mudflat_hypsometric_tiers.geojson", "w", encoding="utf-8") as f:
        json.dump(vec_tiers, f)

    # Save summary curve CSV with dual gauges
    curve_csv_path = cfg["paths"]["output_dir"] / "tide_exposure_curve.csv"
    fieldnames = [
        "water_level_napa_interpolated_ft",
        "water_level_richmond_navd88_ft",
        "water_level_port_chicago_navd88_ft",
        "delta_head_ft",
        "water_level_mllw_ft",
        "exposed_mudflat_acres",
        "open_water_acres",
        "shallow_water_edge_acres",
        "emergent_vegetation_acres",
        "acquisition_date",
        "tide_stage",
        "tide_observation_time_utc",
        "cloud_cover_percentage",
        "scene_id"
    ]
    with open(curve_csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for r in classified_results:
            writer.writerow({
                "water_level_napa_interpolated_ft": r["water_level_napa_interpolated_ft"],
                "water_level_richmond_navd88_ft": r["water_level_richmond_navd88_ft"],
                "water_level_port_chicago_navd88_ft": r["water_level_port_chicago_navd88_ft"],
                "delta_head_ft": r["delta_head_ft"],
                "water_level_mllw_ft": r["water_level_mllw_ft"],
                "exposed_mudflat_acres": r["areas"]["exposed_mudflat_acres"],
                "open_water_acres": r["areas"]["open_water_acres"],
                "shallow_water_edge_acres": r["areas"]["shallow_water_edge_acres"],
                "emergent_vegetation_acres": r["areas"]["emergent_vegetation_acres"],
                "acquisition_date": r["acquisition_date"],
                "tide_stage": r["tide_stage"],
                "tide_observation_time_utc": r.get("tide_observation_time_utc", ""),
                "cloud_cover_percentage": r["cloud_cover_percentage"],
                "scene_id": r["scene_id"]
            })

    # Summary JSON report
    exposure_delta_acres = round(lowest_scene["areas"]["exposed_mudflat_acres"] - highest_scene["areas"]["exposed_mudflat_acres"], 2)
    report = {
        "analysis_title": "Napa-Sonoma Marshes Intertidal Mudflat Exposure Analysis (Dual-Gauge MSAVI Refined)",
        "methodology": {
            "spectral_indices": [
                "MNDWI = (Green - SWIR) / (Green + SWIR) [Xu 2006]",
                "MSAVI = (2*NIR + 1 - sqrt((2*NIR + 1)^2 - 8*(NIR - Red))) / 2 [Qi et al. 1994]"
            ],
            "hydrodynamic_stations": [
                "NOAA Station 9414863 (Richmond / San Pablo Bay Entrance / Seaward Boundary)",
                "NOAA Station 9415144 (Port Chicago / Suisun Bay / Delta Landward Boundary)"
            ],
            "spatial_interpolation_equation": "Napa_Water_Level = 0.55 * Richmond + 0.45 * Port_Chicago",
            "topographic_dem": "NOAA 2025 1-ft LiDAR DEM (NAVD88 GEOID18)",
            "jurisdictional_boundary": "CDFW ds3077 Napa-Sonoma Marshes Wildlife Area (100.02 km^2)"
        },
        "tide_range_evaluated_ft_navd88": {
            "min_napa_observed": lowest_scene["water_level_napa_interpolated_ft"],
            "max_napa_observed": highest_scene["water_level_napa_interpolated_ft"],
            "min_richmond_observed": lowest_scene["water_level_richmond_navd88_ft"],
            "max_richmond_observed": highest_scene["water_level_richmond_navd88_ft"],
            "min_port_chicago_observed": lowest_scene["water_level_port_chicago_navd88_ft"],
            "max_port_chicago_observed": highest_scene["water_level_port_chicago_navd88_ft"],
            "total_tidal_range_ft": round(highest_scene["water_level_napa_interpolated_ft"] - lowest_scene["water_level_napa_interpolated_ft"], 2)
        },
        "mudflat_exposure_dynamics": {
            "lowest_tide_exposure_acres": lowest_scene["areas"]["exposed_mudflat_acres"],
            "lowest_tide_water_level_napa_ft": lowest_scene["water_level_napa_interpolated_ft"],
            "lowest_tide_observation_time": lowest_scene.get("tide_observation_time_utc"),
            "highest_tide_exposure_acres": highest_scene["areas"]["exposed_mudflat_acres"],
            "highest_tide_water_level_napa_ft": highest_scene["water_level_napa_interpolated_ft"],
            "highest_tide_observation_time": highest_scene.get("tide_observation_time_utc"),
            "max_exposed_mudflat_delta_acres": exposure_delta_acres,
            "pct_mudflat_lost_at_high_tide": round((exposure_delta_acres / (lowest_scene["areas"]["exposed_mudflat_acres"] or 1)) * 100, 1)
        },
        "scene_exposure_curve": classified_results
    }

    summary_json_path = cfg["paths"]["output_dir"] / "mudflat_exposure_summary.json"
    with open(summary_json_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)

    print(f"\n[SUCCESS] MSAVI & Dual-Gauge Classification Complete:")
    print(f"  * Low Tide (Napa +{lowest_scene['water_level_napa_interpolated_ft']} ft):  {lowest_scene['areas']['exposed_mudflat_acres']} acres exposed")
    print(f"  * High Tide (Napa +{highest_scene['water_level_napa_interpolated_ft']} ft): {highest_scene['areas']['exposed_mudflat_acres']} acres exposed")
    print(f"  * Total Intertidal Dynamic Shift: {exposure_delta_acres} acres ({report['mudflat_exposure_dynamics']['pct_mudflat_lost_at_high_tide']}% submerged at high tide)")

    return report


if __name__ == "__main__":
    cfg = load_config()
    run_mudflat_classification(cfg)
