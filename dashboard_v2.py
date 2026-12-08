#!/usr/bin/env python3
"""
GIST 250 - Term Project: Automated Multi-Source Mapping of Intertidal Mudflat Exposure
Napa-Sonoma Marshes Wildlife Area (CDFW ds3077)
Executive Dashboard v2.0 Generator (dashboard_v2.py)

Generates the complete standalone Scenario-First Hydrodynamic Dashboard at:
  data/dashboard_v2.html -> http://localhost:8080/data/dashboard_v2.html

Complete Methodological Alignment (METHODOLOGY_JUSTIFICATIONS.md Decisions 01–10):
- Decision 01: Native 20m delineation threshold (1,508.2 ac derived from lowest spring tide benchmark 2025-08-01).
- Decision 02: 0.1 ft continuous slicing & empirical LiDAR elevation percentiles (p10=2.82', p25=3.06', p50=3.45', p75=3.94').
- Decision 03: Estuarine terracing & non-linear marginal acreage distribution (Pond terraces 455.9 ac vs. slough cut banks 68.5 ac).
- Decision 04: Non-Tidal Residual (NTR) storm surge & Kelvin wave anomaly modeling (zero avian/foraging text).
- Decision 05: Executive 3-panel architecture (Scenario Sandbox, Storm/Kelvin Tracker, Model Training & Calibration).
- Decision 06: Full Cowardin wetland land-cover mosaic (Emergent marsh, mudflat, pannes, sloughs, levees).
- Decision 07: Micro-topographic NOAA bare-earth DEM tint & 315°/45° multi-directional hillshade.
- Decision 08: Restoration levee breach hydraulics & non-public agency data governance.
- Decision 09: Dynamic estuarine water surface tilt & tidal phase propagation (25-45 min lag, 0.4-0.6 ft tilt along Napa River).
- Decision 10: Hydrologic flow-path connectivity vs. bathtub levee disconnection (protects diked duck clubs/agriculture).
"""

import csv
import datetime
import json
import math
import sys
import urllib.request
from pathlib import Path

from config import load_config

# Geomorphic Hypsometric Curve Anchor Points (Decision 03 empirical LiDAR table)
HYPSO_ANCHORS = [
    (1.5, 1650.0),
    (2.1, 1637.5),
    (2.7, 1504.2),
    (2.9, 1270.3),
    (3.1, 1201.8),
    (3.3, 1138.7),
    (3.5, 682.8),
    (3.9, 326.1),
    (4.5, 119.2),
    (5.1, 40.6),
    (6.0, 15.0),
    (6.5, 0.0),
]


def interpolate_mudflat_acres(wl_navd88: float) -> float:
    """Monotonic piecewise-linear interpolation through empirical geomorphic anchor points."""
    if wl_navd88 <= HYPSO_ANCHORS[0][0]:
        return HYPSO_ANCHORS[0][1]
    if wl_navd88 >= HYPSO_ANCHORS[-1][0]:
        return HYPSO_ANCHORS[-1][1]
    for i in range(len(HYPSO_ANCHORS) - 1):
        x0, y0 = HYPSO_ANCHORS[i]
        x1, y1 = HYPSO_ANCHORS[i + 1]
        if x0 <= wl_navd88 <= x1:
            frac = (wl_navd88 - x0) / (x1 - x0)
            return y0 + frac * (y1 - y0)
    return 0.0


def predict_tide_at_datetime(dt: datetime.datetime) -> float:
    """
    Mixed semidiurnal tidal harmonic constituent model calibrated for San Pablo Bay / Napa Marshes.
    Datum: Mean Sea Level z0 = 3.90 ft NAVD88.
    """
    epoch = datetime.datetime(2025, 1, 1, 0, 0, tzinfo=datetime.timezone.utc)
    delta_hours = (dt - epoch).total_seconds() / 3600.0

    z0 = 3.90
    constituents = [
        ("M2", 1.78, 12.4206012, 1.25),
        ("S2", 0.42, 12.0000000, 2.10),
        ("N2", 0.36, 12.6583475, 0.85),
        ("K1", 0.96, 23.9344721, 3.40),
        ("O1", 0.58, 25.8193417, 2.80),
        ("P1", 0.31, 24.0658902, 3.20),
        ("M4", 0.08, 6.2103006, 0.50),
    ]

    wl = z0
    for name, amp, period, phase in constituents:
        wl += amp * math.cos(2.0 * math.pi * delta_hours / period - phase)
    return round(wl, 3)


def generate_day_tide_curve(target_date: datetime.date, ntr_offset: float = 0.0, slr_offset: float = 0.0, step_minutes: int = 6):
    """Fallback 24-hour tidal harmonic prediction curve when NOAA CO-OPS telemetry is unavailable or out of window."""
    points = []
    steps_per_day = (24 * 60) // step_minutes
    for idx in range(steps_per_day):
        total_min = idx * step_minutes
        h = total_min // 60
        m = total_min % 60
        dt = datetime.datetime(target_date.year, target_date.month, target_date.day, h, m, tzinfo=datetime.timezone.utc)
        astro = predict_tide_at_datetime(dt)
        total = astro + ntr_offset + slr_offset
        acres = interpolate_mudflat_acres(total)
        points.append({
            "idx": idx,
            "time_str": f"{h:02d}:{m:02d}",
            "dt_label": f"{h:02d}:{m:02d} UTC",
            "dt_iso": dt.isoformat(),
            "astro_tide": round(astro, 2),
            "total_tide": round(total, 2),
            "mudflat_acres": round(acres, 1),
            "submerged_acres": round(max(0.0, 1650.0 - acres), 1),
            "rich_wl": round(total, 2),
            "pc_wl": round(total, 2),
            "rich_pred": round(astro, 2),
            "pc_pred": round(astro, 2),
            "ntr": round(ntr_offset, 2),
            "qc": None,
            "source": "harmonic",
            "obs_available": False,
        })
    return points


def fetch_noaa_coops_product(station_id: str, begin_ymd: str, end_ymd: str, product: str, datum: str = "NAVD"):
    """Fetch 6-minute NOAA CO-OPS predictions or water_level in NAVD88 (English ft, GMT)."""
    url = (
        "https://api.tidesandcurrents.noaa.gov/api/prod/datagetter?"
        f"begin_date={begin_ymd}&end_date={end_ymd}&station={station_id}&"
        f"product={product}&datum={datum}&time_zone=gmt&units=english&"
        "application=GIST250_MudflatExposure&format=json"
    )
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=15) as resp:
        payload = json.loads(resp.read().decode("utf-8"))
    if "error" in payload:
        raise RuntimeError(payload["error"].get("message", f"NOAA API error for {station_id} {product}"))
    key = "predictions" if product == "predictions" else "data"
    return payload.get(key, [])


def fetch_noaa_telemetry_window(start_date: datetime.date, days: int = 3):
    """
    Fetch real 6-minute NOAA CO-OPS predictions and verified/preliminary water_level
    for Richmond (9414863) and Port Chicago (9415144) in NAVD88 for today + next 48 hours.
    Computes WL(Napa) = 0.55 * Richmond + 0.45 * Port Chicago and NTR = Observed - Predicted.
    """
    today_str = start_date.isoformat()
    end_date = start_date + datetime.timedelta(days=days - 1)
    begin_ymd = start_date.strftime("%Y%m%d")
    end_ymd = end_date.strftime("%Y%m%d")
    window_dates = [(start_date + datetime.timedelta(days=d)).isoformat() for d in range(days)]

    bundle = {
        "status": "Fallback",
        "error": None,
        "today": today_str,
        "window_dates": window_dates,
        "live_ntr": None,
        "today_mean_ntr": None,
        "latest_obs_utc": None,
        "latest_obs_index": 60,
        "latest_qc": None,
        "by_date": {},
    }

    try:
        rp_raw = fetch_noaa_coops_product("9414863", begin_ymd, end_ymd, "predictions", datum="NAVD")
        pp_raw = fetch_noaa_coops_product("9415144", begin_ymd, end_ymd, "predictions", datum="NAVD")
        rich_pred = {r["t"]: float(r["v"]) for r in rp_raw if r.get("v")}
        pc_pred = {r["t"]: float(r["v"]) for r in pp_raw if r.get("v")}

        if not rich_pred or not pc_pred:
            raise RuntimeError("Empty NOAA predictions payload")

        rich_obs = {}
        pc_obs = {}
        try:
            ro_raw = fetch_noaa_coops_product("9414863", begin_ymd, end_ymd, "water_level", datum="NAVD")
            po_raw = fetch_noaa_coops_product("9415144", begin_ymd, end_ymd, "water_level", datum="NAVD")
            rich_obs = {r["t"]: {"v": float(r["v"]), "q": r.get("q", "p")} for r in ro_raw if r.get("v")}
            pc_obs = {r["t"]: {"v": float(r["v"]), "q": r.get("q", "p")} for r in po_raw if r.get("v")}
        except Exception as obs_err:
            print(f"  [WARN] NOAA live water_level partial/unavailable (predictions still active): {obs_err}")

        by_date = {d: [] for d in window_dates}
        today_ntrs = []
        latest_obs_rec = None

        for ts in sorted(set(rich_pred) & set(pc_pred)):
            date_str, time_str = ts.split(" ")
            if date_str not in by_date:
                continue
            rp = round(rich_pred[ts], 3)
            pp = round(pc_pred[ts], 3)
            np = round(0.55 * rp + 0.45 * pp, 3)

            if ts in rich_obs and ts in pc_obs:
                ro = round(rich_obs[ts]["v"], 3)
                po = round(pc_obs[ts]["v"], 3)
                no = round(0.55 * ro + 0.45 * po, 3)
                ntr = round(no - np, 3)
                qc = "v" if (rich_obs[ts]["q"] == "v" and pc_obs[ts]["q"] == "v") else "p"
            else:
                ro = po = no = ntr = qc = None

            rec = {
                "t": time_str,
                "rp": rp,
                "pp": pp,
                "np": np,
                "ro": ro,
                "po": po,
                "no": no,
                "ntr": ntr,
                "qc": qc,
            }
            idx = len(by_date[date_str])
            by_date[date_str].append(rec)

            if ntr is not None and date_str == today_str:
                today_ntrs.append(ntr)
                latest_obs_rec = (ts, idx, ntr, qc)

        bundle["by_date"] = by_date
        bundle["status"] = "Active"
        if latest_obs_rec is not None:
            bundle["latest_obs_utc"] = latest_obs_rec[0]
            bundle["latest_obs_index"] = latest_obs_rec[1]
            bundle["live_ntr"] = round(latest_obs_rec[2], 2)
            bundle["today_mean_ntr"] = round(sum(today_ntrs) / len(today_ntrs), 2)
            bundle["latest_qc"] = latest_obs_rec[3]
        print(
            f"  [OK] NOAA CO-OPS 6-min Telemetry Active ({begin_ymd}-{end_ymd}): "
            f"{sum(len(v) for v in by_date.values())} steps | "
            f"Latest Obs={bundle['latest_obs_utc']} UTC | Live NTR={bundle['live_ntr']} ft"
        )
    except Exception as e:
        bundle["error"] = str(e)
        print(f"  [WARN] NOAA CO-OPS telemetry fetch failed, using harmonic fallback: {e}")

    return bundle


def _lookup_historical_napa_tide(date_str: str) -> float:
    """Lookup NOAA CO-OPS 6-min interpolated Napa water level (NAVD88 ft) near Sentinel-2 19:06 UTC overpass."""
    ymd = date_str.replace("-", "")
    try:
        r_recs = fetch_noaa_coops_product("9414863", ymd, ymd, "water_level", datum="NAVD")
        p_recs = fetch_noaa_coops_product("9415144", ymd, ymd, "water_level", datum="NAVD")
        r_map = {r["t"]: float(r["v"]) for r in r_recs if r.get("v")}
        p_map = {r["t"]: float(r["v"]) for r in p_recs if r.get("v")}
        target_ts = f"{date_str} 19:06"
        if target_ts in r_map and target_ts in p_map:
            return round(0.55 * r_map[target_ts] + 0.45 * p_map[target_ts], 2)
        common = sorted(t for t in (set(r_map) & set(p_map)) if t.endswith("19:00") or t.endswith("19:06") or t.endswith("19:12"))
        if common:
            t = common[0]
            return round(0.55 * r_map[t] + 0.45 * p_map[t], 2)
    except Exception:
        pass
    dt = datetime.datetime.strptime(f"{date_str} 19:04", "%Y-%m-%d %H:%M").replace(tzinfo=datetime.timezone.utc)
    return round(predict_tide_at_datetime(dt), 2)


def generate_earth_engine_tiles(cfg, boundary_coords):
    """
    Generate Earth Engine Map IDs and XYZ tile URLs for:
    1. Topo-Bathy continuous hypsometric DEM (1m USGS 3DEP)
    2. Multi-directional hillshade (315 deg, 45 deg alt)
    3. Date-Selectable Wetland Habitat Mosaic Time-Series (2016 -> 2025)
       with DEM + MSAVI + MNDWI fusion (vegetated levees/berms classified as vegetation).
    """
    ee_tiles = {
        "dem_url": None,
        "hillshade_url": None,
        "mosaic_url": None,
        "dem_static": None,
        "hillshade_static": None,
        "static_bounds": None,
        "mosaic_epochs": {},
        "mosaic_dates": {},
        "mosaic_static": {},
        "mosaic_meta": {},
        "status": "Disabled",
    }
    try:
        import ee

        project_id = cfg.get("earth_engine", {}).get("project", "fuelmode")
        ee.Initialize(project=project_id)
        ee_geom = ee.Geometry.MultiPolygon(boundary_coords)

        xs = [lon for poly in boundary_coords for ring in poly for lon, lat in ring]
        ys = [lat for poly in boundary_coords for ring in poly for lon, lat in ring]
        lon_min, lon_max = min(xs), max(xs)
        lat_min, lat_max = min(ys), max(ys)
        region_ring = [
            [lon_min, lat_min],
            [lon_max, lat_min],
            [lon_max, lat_max],
            [lon_min, lat_max],
            [lon_min, lat_min],
        ]
        ee_tiles["static_bounds"] = [[lat_min, lon_min], [lat_max, lon_max]]

        static_dir = cfg["paths"]["output_dir"] / "tiles_static"
        static_dir.mkdir(parents=True, exist_ok=True)

        def save_static_png(viz_img, out_name, dims=1400):
            thumb_url = viz_img.getThumbURL({
                "region": region_ring,
                "crs": "EPSG:3857",
                "dimensions": dims,
                "format": "png",
            })
            out_path = static_dir / out_name
            out_path.write_bytes(urllib.request.urlopen(thumb_url, timeout=45).read())
            return f"tiles_static/{out_name}"

        # 1. 1-meter Topo-Bathy DEM Mosaic
        dem = (
            ee.ImageCollection("USGS/3DEP/1m")
            .filterBounds(ee_geom)
            .mosaic()
            .setDefaultProjection("EPSG:4326", None, 5)
            .clip(ee_geom)
        )
        dem_ft = dem.multiply(3.28084)

        dem_viz = dem_ft.visualize(
            min=-3,
            max=10,
            palette=[
                "08306b", "08519c", "2171b5", "4292c6", "6baed6",  # Subtidal (< 0 to +2 ft)
                "fef3c7", "fde68a", "f59e0b", "d97706",            # Intertidal mudflat shelf (+2 to +4 ft)
                "86efac", "22c55e", "15803d",                      # Emergent marsh plain (+4 to +6 ft)
                "94a3b8", "64748b", "334155"                       # Bare crests / uplands (> +6 ft)
            ],
        )
        dem_map = dem_viz.getMapId()
        ee_tiles["dem_url"] = dem_map["tile_fetcher"].url_format
        ee_tiles["dem_static"] = save_static_png(dem_viz, "dem.png", dims=1400)

        # 2. Multi-Directional Hillshade
        terrain = ee.Terrain.hillshade(dem, 315, 45).clip(ee_geom)
        hs_viz = terrain.visualize(min=100, max=255, opacity=0.65)
        hs_map = hs_viz.getMapId()
        ee_tiles["hillshade_url"] = hs_map["tile_fetcher"].url_format
        ee_tiles["hillshade_static"] = save_static_png(hs_viz, "hillshade.png", dims=1400)

        # 3. Date-Selectable Multi-Year Wetland Habitat Mosaic (2016 -> 2025)
        # Uses exact cloud-free (<0.05% cloud) Sentinel-2 L2A scenes across every year plus key 2025 tidal stages.
        mosaic_catalog = [
            ("2025-10-20", "2025", "COPERNICUS/S2_SR_HARMONIZED/20251020T185329_20251020T185627_T10SEH", "Autumn Low Ebb (All 1995-2017 Breaches Active)"),
            ("2025-09-15", None,   "COPERNICUS/S2_SR_HARMONIZED/20250915T185031_20250915T185853_T10SEH", "Early Autumn Intermediate Ebb"),
            ("2025-08-01", None,   "COPERNICUS/S2_SR_HARMONIZED/20250801T184919_20250801T190325_T10SEH", "Summer Lowest Spring Tide Benchmark"),
            ("2024-09-30", None,   "COPERNICUS/S2_SR_HARMONIZED/20240930T185211_20240930T185242_T10SEH", "Autumn 2024 Clear Overpass"),
            ("2023-10-06", None,   "COPERNICUS/S2_SR_HARMONIZED/20231006T185241_20231006T185317_T10SEH", "Autumn 2023 Clear Overpass"),
            ("2022-09-06", "2022", "COPERNICUS/S2_SR_HARMONIZED/20220906T184919_20220906T185900_T10SEH", "Late Summer High Flood Tide"),
            ("2021-10-16", None,   "COPERNICUS/S2_SR_HARMONIZED/20211016T185401_20211016T190203_T10SEH", "Autumn 2021 Clear Overpass"),
            ("2020-10-16", None,   "COPERNICUS/S2_SR_HARMONIZED/20201016T185359_20201016T185722_T10SEH", "Autumn 2020 Clear Overpass"),
            ("2019-09-12", "2019", "COPERNICUS/S2_SR_HARMONIZED/20190912T184949_20190912T190314_T10SEH", "Late Summer Intermediate Tide"),
            ("2018-10-12", None,   "COPERNICUS/S2_SR_HARMONIZED/20181012T185321_20181012T185810_T10SEH", "Autumn 2018 Clear Overpass"),
            ("2017-10-07", None,   "COPERNICUS/S2_SR_HARMONIZED/20171007T190351_20171007T190347_T10SEH", "Pond 6A Breach Year (2017)"),
            ("2016-06-24", "2016", "COPERNICUS/S2_SR_HARMONIZED/20160624T184922_20160624T190210_T10SEH", "Post-CULL (2015) / Pre-Pond 6A (2017)"),
        ]

        acre_img = ee.Image.pixelArea().divide(4046.8564224)

        for date_str, epoch_yr, scene_id, desc in mosaic_catalog:
            img = ee.Image(scene_id).clip(ee_geom)
            nir = img.select("B8").multiply(0.0001)
            red = img.select("B4").multiply(0.0001)
            term1 = nir.multiply(2).add(1)
            term2 = term1.pow(2).subtract(nir.subtract(red).multiply(8)).sqrt()
            msavi = term1.subtract(term2).divide(2).rename("msavi")
            mndwi = img.normalizedDifference(["B3", "B11"]).rename("mndwi")

            # DEM + MSAVI + MNDWI Topo-Spectral Fusion:
            # - Emergent Marsh & Vegetated Berms: MSAVI >= 0.18 OR (DEM >= 5.0' & MNDWI < 0.05 & MSAVI >= 0.08)
            #   (Vegetated levees/berms above +7 ft classify as vegetation rather than grey levees.)
            rooted_marsh = msavi.gte(0.18).Or(
                dem_ft.gte(5.0).And(mndwi.lt(0.05)).And(msavi.gte(0.08))
            )
            # - Subtidal & Flooded Channels: (MNDWI > 0.0 & DEM < 4.5') OR deep channels (DEM < 1.5' & MNDWI > -0.15)
            subtidal_channels = (
                mndwi.gt(0.0).And(dem_ft.lt(4.5)).And(rooted_marsh.Not())
            ).Or(
                dem_ft.lt(1.5).And(mndwi.gt(-0.15)).And(rooted_marsh.Not())
            )
            # - Shallow Pannes & Wet Pond Beds: -0.04 < MNDWI <= 0.05 & DEM < 5.0' & NOT subtidal/marsh
            shallow_pannes = (
                mndwi.gt(-0.04)
                .And(mndwi.lte(0.05))
                .And(dem_ft.lt(5.0))
                .And(subtidal_channels.Not())
                .And(rooted_marsh.Not())
            )
            # - Intertidal Mudflat & Exposed Pond Floors: DEM 2.0-5.0' & -0.25 < MNDWI <= 0.0 & NOT water/marsh
            intertidal_mudflat = (
                dem_ft.gte(2.0)
                .And(dem_ft.lt(5.0))
                .And(mndwi.gt(-0.25))
                .And(mndwi.lte(0.0))
                .And(subtidal_channels.Not())
                .And(shallow_pannes.Not())
                .And(rooted_marsh.Not())
            )
            # - Bare Levee Crests & Roads: DEM > 7.0' & NOT vegetated (MSAVI < 0.08)
            upland_levees = dem_ft.gt(7.0).And(rooted_marsh.Not())

            # Class mapping:
            # 1: Subtidal & Flooded Channels (#1d4ed8)
            # 2: Shallow Pannes & Wet Pond Beds (#06b6d4)
            # 3: Intertidal Mudflat & Pond Floors (#d97706)
            # 4: Emergent Marsh & Vegetated Berms (#15803d)
            # 5: Bare Levee Crests & Roads (#64748b)
            mosaic = (
                ee.Image(0)
                .where(subtidal_channels, 1)
                .where(intertidal_mudflat, 3)
                .where(shallow_pannes, 2)
                .where(rooted_marsh, 4)
                .where(upland_levees, 5)
            )
            mosaic = mosaic.updateMask(mosaic.gt(0)).clip(ee_geom)

            mosaic_viz = mosaic.visualize(
                min=1,
                max=5,
                palette=["1d4ed8", "06b6d4", "d97706", "15803d", "64748b"],
                opacity=0.88,
            )
            mosaic_map = mosaic_viz.getMapId()
            tile_url = mosaic_map["tile_fetcher"].url_format
            ee_tiles["mosaic_dates"][date_str] = tile_url
            if epoch_yr:
                ee_tiles["mosaic_epochs"][epoch_yr] = tile_url

            mosaic_static_viz = mosaic.visualize(
                min=1,
                max=5,
                palette=["1d4ed8", "06b6d4", "d97706", "15803d", "64748b"],
            )
            ee_tiles["mosaic_static"][date_str] = save_static_png(
                mosaic_static_viz, f"mosaic_{date_str}.png", dims=1200
            )

            # Authentic 20m pixel acreages from GEE
            groups = (
                acre_img.addBands(mosaic)
                .reduceRegion(
                    reducer=ee.Reducer.sum().group(groupField=1, groupName="cls"),
                    geometry=ee_geom,
                    scale=20,
                    maxPixels=int(1e9),
                )
                .getInfo()
                .get("groups", [])
            )
            cls_map = {int(g["cls"]): round(float(g["sum"]), 1) for g in groups}
            tide_ft = _lookup_historical_napa_tide(date_str)
            ee_tiles["mosaic_meta"][date_str] = {
                "date": date_str,
                "epoch": epoch_yr or date_str[:4],
                "label": desc,
                "tide_ft": tide_ft,
                "stats": {
                    "Subtidal": cls_map.get(1, 0.0),
                    "Pannes": cls_map.get(2, 0.0),
                    "Mudflat": cls_map.get(3, 0.0),
                    "Marsh": cls_map.get(4, 0.0),
                    "Levees": cls_map.get(5, 0.0),
                },
            }
            print(
                f"  [OK] EE Mosaic {date_str} ({tide_ft:+.2f} ft): "
                f"Marsh/Veg={cls_map.get(4, 0):.1f} ac | Mudflat={cls_map.get(3, 0):.1f} ac | "
                f"BareLevee={cls_map.get(5, 0):.1f} ac"
            )

        # Set default active mosaic URL to 2025-10-20
        ee_tiles["mosaic_url"] = ee_tiles["mosaic_dates"].get("2025-10-20") or ee_tiles["mosaic_epochs"].get("2025")
        ee_tiles["status"] = "Active"
        print("  [OK] All Earth Engine Map IDs & date-indexed mosaics generated successfully.")
    except Exception as e:
        print(f"  [WARN] Earth Engine tile generation skipped or offline: {e}")
        ee_tiles["status"] = f"Offline ({e})"

    return ee_tiles

# Alias for backwards compatibility
get_earth_engine_tiles = generate_earth_engine_tiles


def build_dashboard_v2():
    print("=" * 80)
    print(" GIST 250: Building Hydrodynamic Inundation Dashboard v2.0 (dashboard_v2.html)")
    print("=" * 80)

    cfg = load_config()
    output_dir = cfg["paths"]["output_dir"]
    output_html_path = output_dir / "dashboard_v2.html"

    # 1. Load Boundary & Metadata
    with open(cfg["paths"]["boundary_geojson"], "r", encoding="utf-8") as f:
        boundary_gj = json.load(f)

    with open(cfg["paths"]["dem_metadata_json"], "r", encoding="utf-8") as f:
        dem_metadata = json.load(f)

    # 2. Load NOAA LiDAR Tiles CSV & Acquisition Metadata Summary
    tiles_csv = []
    with open(cfg["paths"]["noaa_tiles_csv"], "r", encoding="utf-8") as f:
        tiles_csv = list(csv.DictReader(f))
    lidar_dataset_name = dem_metadata.get(
        "dataset_name",
        "2025 Lidar DEM (Hydro-flattened): San Francisco Bay - Delta Estuary, CA",
    )
    lidar_distributor = dem_metadata.get("source_metadata_summary", {}).get(
        "source_distributor",
        "NOAA Office for Coastal Management",
    )
    lidar_v_epsg = dem_metadata.get("vertical_datum_epsg", 6360)
    lidar_v_accuracy = dem_metadata.get(
        "vertical_accuracy",
        "Tested 28.89 cm VVA (Vegetated Vertical Accuracy) at the 95th percentile",
    )
    lidar_tile_summary = dem_metadata.get("tile_inventory_summary", {})
    lidar_tiles_total = lidar_tile_summary.get("intersecting_tiles_total", len(tiles_csv))
    lidar_tiles_exact = lidar_tile_summary.get("exact_polygon_tiles", sum(1 for t in tiles_csv if t.get("exact_intersection") == "True"))

    # 3. Load Sentinel-2 Matched Tide Training Scenes
    tide_scenes_path = output_dir / "sentinel2_tide_matched_scenes.csv"
    scenes_data = []
    if tide_scenes_path.exists():
        with open(tide_scenes_path, "r", encoding="utf-8") as f:
            scenes_data = list(csv.DictReader(f))

    # 4. Load Tide Exposure Curve CSV & Topo-Spectral Epoch Audit JSON
    curve_csv_path = output_dir / "tide_exposure_curve.csv"
    curve_data = []
    if curve_csv_path.exists():
        with open(curve_csv_path, "r", encoding="utf-8") as f:
            curve_data = list(csv.DictReader(f))

    epoch_audit_path = output_dir / "epoch_audit_results.json"
    epoch_audit_data = {}
    if epoch_audit_path.exists():
        with open(epoch_audit_path, "r", encoding="utf-8") as f:
            epoch_audit_data = json.load(f)

    # 5. Helper to load GeoJSON
    def load_gj(fname):
        p = output_dir / fname
        if p.exists():
            with open(p, "r", encoding="utf-8") as f:
                return json.load(f)
        return {"type": "FeatureCollection", "features": []}

    mud_low_gj = load_gj("classified_mudflats_lowtide.geojson")
    mud_high_gj = load_gj("classified_mudflats_hightide.geojson")
    intertidal_lost_gj = load_gj("classified_intertidal_lost_zone.geojson")
    shallow_gj = load_gj("classified_shallow_water.geojson")

    # Native 20m high-resolution vectors calibrated from true lowest tide benchmark (Decision 01)
    tiers_20m_path = output_dir / "classified_mudflat_hypsometric_tiers_20m.geojson"
    if tiers_20m_path.exists():
        print("  [OK] Using verified native 20m hypsometric tiers vector (Decision 01).")
        with open(tiers_20m_path, "r", encoding="utf-8") as f:
            tiers_gj = json.load(f)
    else:
        print("  [INFO] Fallback to standard hypsometric tiers vector.")
        tiers_gj = load_gj("classified_mudflat_hypsometric_tiers.geojson")

    sample_tile_id = dem_metadata.get("sample_tile", {}).get("tile_id", "")
    tile_features = []
    for t in tiles_csv:
        xmin = float(t["min_lon"])
        ymin = float(t["min_lat"])
        xmax = float(t["max_lon"])
        ymax = float(t["max_lat"])
        is_sample = t["tile_id"] == sample_tile_id
        is_exact = t.get("exact_intersection") == "True"
        tile_features.append({
            "type": "Feature",
            "geometry": {
                "type": "Polygon",
                "coordinates": [[[xmin, ymin], [xmax, ymin], [xmax, ymax], [xmin, ymax], [xmin, ymin]]],
            },
            "properties": {
                "tile_id": t["tile_id"],
                "filename": t["filename"],
                "srs": t["srs"],
                "url": t["download_url"],
                "exact": is_exact,
                "is_sample": is_sample,
            },
        })
    tiles_geojson = {"type": "FeatureCollection", "features": tile_features}

    # 6. Earth Engine XYZ tile URLs
    boundary_coords = boundary_gj["features"][0]["geometry"]["coordinates"]
    ee_tiles = generate_earth_engine_tiles(cfg, boundary_coords)

    # 7. Real NOAA CO-OPS 6-Minute Telemetry & 48-Hr Forecast (Default Today: 2026-12-04)
    today_date = datetime.date.today()
    today_str = today_date.isoformat()
    tomorrow_str = (today_date + datetime.timedelta(days=1)).isoformat()
    day_after_str = (today_date + datetime.timedelta(days=2)).isoformat()

    noaa_bundle = fetch_noaa_telemetry_window(today_date, days=3)
    default_live_ntr = noaa_bundle["live_ntr"] if noaa_bundle["live_ntr"] is not None else 0.0
    default_scrub_idx = noaa_bundle["latest_obs_index"] if noaa_bundle["status"] == "Active" else 60

    today_noaa_recs = noaa_bundle.get("by_date", {}).get(today_str, [])
    if noaa_bundle["status"] == "Active" and today_noaa_recs:
        initial_day_curve = []
        for idx, rec in enumerate(today_noaa_recs):
            astro = rec["np"]
            if rec["no"] is not None:
                total = rec["no"]
                active_ntr = rec["ntr"]
                rich_wl = rec["ro"]
                pc_wl = rec["po"]
                src = "noaa_obs"
                obs_avail = True
            else:
                active_ntr = default_live_ntr
                total = astro + active_ntr
                rich_wl = rec["rp"] + active_ntr
                pc_wl = rec["pp"] + active_ntr
                src = "noaa_pred"
                obs_avail = False
            acres = interpolate_mudflat_acres(total)
            initial_day_curve.append({
                "idx": idx,
                "time_str": rec["t"],
                "dt_label": f"{rec['t']} UTC",
                "astro_tide": round(astro, 2),
                "total_tide": round(total, 2),
                "mudflat_acres": round(acres, 1),
                "submerged_acres": round(max(0.0, 1650.0 - acres), 1),
                "rich_wl": round(rich_wl, 2),
                "pc_wl": round(pc_wl, 2),
                "rich_pred": rec["rp"],
                "pc_pred": rec["pp"],
                "ntr": round(active_ntr, 2),
                "qc": rec["qc"],
                "source": src,
                "obs_available": obs_avail,
            })
    else:
        initial_day_curve = generate_day_tide_curve(today_date, ntr_offset=default_live_ntr, slr_offset=0.0)

    # 8. Convert payloads to JSON strings
    boundary_str = json.dumps(boundary_gj)
    mud_low_str = json.dumps(mud_low_gj)
    mud_high_str = json.dumps(mud_high_gj)
    intertidal_lost_str = json.dumps(intertidal_lost_gj)
    shallow_str = json.dumps(shallow_gj)
    tiers_str = json.dumps(tiers_gj)
    tiles_str = json.dumps(tiles_geojson)
    scenes_str = json.dumps(scenes_data)
    curve_str = json.dumps(curve_data)
    epoch_audit_str = json.dumps(epoch_audit_data)
    noaa_telemetry_str = json.dumps(noaa_bundle)
    initial_curve_str = json.dumps(initial_day_curve)
    anchors_str = json.dumps(HYPSO_ANCHORS)
    ee_tiles_str = json.dumps(ee_tiles)
    noaa_source_badge = (
        f"NOAA 6-Min Live + 48h ({noaa_bundle['latest_obs_utc']} UTC)"
        if noaa_bundle["status"] == "Active" and noaa_bundle["latest_obs_utc"]
        else ("NOAA 6-Min Predictions" if noaa_bundle["status"] == "Active" else "Harmonic Fallback")
    )

    html_content = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>GIST 250: Napa–Sonoma Marshes Hydrodynamic Inundation Dashboard (v2.0)</title>
  
  <!-- Leaflet & Chart.js -->
  <link rel="stylesheet" href="../leaflet/leaflet.css" onerror="this.onerror=null;this.href='https://unpkg.com/leaflet@1.9.4/dist/leaflet.css';" />
  <script src="../leaflet/leaflet.js" onerror="this.onerror=null;this.src='https://unpkg.com/leaflet@1.9.4/dist/leaflet.js';"></script>
  <script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.1/dist/chart.umd.min.js"></script>

  <style>
    :root {{
      --primary: #0284c7;
      --primary-dark: #0369a1;
      --amber: #d97706;
      --emerald: #15803d;
      --magenta: #ec4899;
      --bg-dark: #0f172a;
      --bg-card: #ffffff;
      --border: #e2e8f0;
      --text-main: #0f172a;
      --text-muted: #64748b;
    }}

    * {{ box-sizing: border-box; }}
    body, html {{
      margin: 0; padding: 0; height: 100%; width: 100%;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
      background: #f8fafc; color: var(--text-main);
      overflow: hidden;
    }}

    /* TOP EXECUTIVE APP BAR */
    .app-header {{
      height: 56px; width: 100%; background: #0f172a; color: #fff;
      display: flex; align-items: center; justify-content: space-between;
      padding: 0 18px; border-bottom: 1px solid #1e293b; z-index: 1000;
    }}
    .header-branding {{
      display: flex; align-items: center; gap: 12px;
    }}
    .header-tag {{
      background: #0284c7; color: #fff; font-size: 10px; font-weight: 700;
      padding: 3px 7px; border-radius: 4px; text-transform: uppercase; letter-spacing: 0.5px;
    }}
    .header-title {{
      font-size: 15px; font-weight: 700; letter-spacing: -0.2px; margin: 0;
    }}
    .header-subtitle {{
      font-size: 11px; color: #94a3b8; margin: 0;
    }}

    /* 3-WAY CURATED VIEW SWITCHER */
    .view-switcher {{
      display: flex; background: #1e293b; border-radius: 8px; padding: 3px; gap: 4px;
      border: 1px solid #334155;
    }}
    .view-btn {{
      background: transparent; color: #cbd5e1; border: none; padding: 6px 14px;
      border-radius: 6px; font-size: 12px; font-weight: 600; cursor: pointer;
      display: flex; align-items: center; gap: 6px; transition: all 0.2s ease;
    }}
    .view-btn:hover {{
      color: #fff; background: rgba(255, 255, 255, 0.08);
    }}
    .view-btn.active {{
      background: #0284c7; color: #ffffff; box-shadow: 0 1px 3px rgba(0, 0, 0, 0.3);
    }}
    .header-actions {{
      display: flex; align-items: center; gap: 10px;
    }}
    .status-pill {{
      display: flex; align-items: center; gap: 6px; font-size: 11px;
      background: #1e293b; color: #38bdf8; padding: 4px 10px; border-radius: 20px;
      border: 1px solid #334155;
    }}
    .status-dot {{
      width: 7px; height: 7px; border-radius: 50%; background: #22c55e;
      box-shadow: 0 0 6px #22c55e;
    }}
    .btn-modal {{
      background: #334155; color: #f1f5f9; border: 1px solid #475569;
      padding: 5px 11px; border-radius: 6px; font-size: 11.5px; font-weight: 600;
      cursor: pointer; transition: all 0.15s;
    }}
    .btn-modal:hover {{ background: #475569; }}

    /* MAIN WORKSPACE LAYOUT */
    .app-workspace {{
      display: flex; height: calc(100vh - 56px); width: 100vw; position: relative;
    }}

    /* 3-PANEL STREAMLINED SIDEBAR */
    .sidebar {{
      width: 460px; min-width: 460px; height: 100%; background: #ffffff;
      border-right: 1px solid var(--border); display: flex; flex-direction: column;
      box-shadow: 2px 0 8px rgba(0,0,0,0.04); z-index: 500;
    }}

    .sidebar-tabs {{
      display: flex; background: #f1f5f9; border-bottom: 1px solid var(--border);
      padding: 6px 8px 0 8px; gap: 4px;
    }}
    .tab-btn {{
      flex: 1; padding: 9px 4px; border: none; background: transparent;
      font-size: 10.5px; font-weight: 600; color: #64748b; cursor: pointer;
      border-top-left-radius: 6px; border-top-right-radius: 6px;
      text-align: center; transition: all 0.15s;
    }}
    .tab-btn:hover {{ color: #0f172a; background: #e2e8f0; }}
    .tab-btn.active {{
      background: #ffffff; color: var(--primary-dark); font-weight: 700;
      border-top: 2px solid var(--primary);
    }}

    .sidebar-content {{
      flex: 1; overflow-y: auto; padding: 15px;
    }}
    .panel-pane {{ display: none; }}
    .panel-pane.active {{ display: block; }}

    /* CARDS & CONTAINERS */
    .card {{
      background: #ffffff; border: 1px solid var(--border); border-radius: 8px;
      padding: 13px; margin-bottom: 13px; box-shadow: 0 1px 2px rgba(0,0,0,0.02);
    }}
    .card-title {{
      font-size: 12px; font-weight: 700; color: #0f172a; margin: 0 0 7px 0;
      display: flex; align-items: center; justify-content: space-between;
    }}
    .card-subtitle {{
      font-size: 10.5px; color: #64748b; margin: -3px 0 10px 0; line-height: 1.45;
    }}

    /* KPI METRIC TILES */
    .kpi-grid-3 {{
      display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 8px; margin-bottom: 11px;
    }}
    .kpi-tile {{
      background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 6px;
      padding: 7px 9px; text-align: left;
    }}
    .kpi-tile.highlight {{
      background: #eff6ff; border-color: #bfdbfe;
    }}
    .kpi-tile.penalty {{
      background: #fdf2f8; border-color: #fbcfe8;
    }}
    .kpi-label {{
      font-size: 8.5px; font-weight: 600; text-transform: uppercase; color: #64748b; letter-spacing: 0.4px;
    }}
    .kpi-val {{
      font-size: 15px; font-weight: 800; color: #0f172a; margin-top: 2px;
    }}
    .kpi-tile.penalty .kpi-val {{ color: #be185d; }}
    .kpi-sub {{
      font-size: 8.5px; color: #94a3b8; margin-top: 1px;
    }}

    /* CONTROLS & SLIDERS */
    .control-row {{
      margin-bottom: 11px;
    }}
    .slider-header {{
      display: flex; justify-content: space-between; align-items: center; margin-bottom: 4px;
    }}
    .slider-label {{
      font-size: 11px; font-weight: 600; color: #1e293b;
    }}
    .slider-badge {{
      background: #0284c7; color: #fff; font-size: 10.5px; font-weight: 700;
      padding: 2px 6px; border-radius: 4px;
    }}
    input[type=range] {{
      width: 100%; height: 5px; border-radius: 3px; background: #e2e8f0;
      outline: none; -webkit-appearance: none;
    }}
    input[type=range]::-webkit-slider-thumb {{
      -webkit-appearance: none; appearance: none; width: 17px; height: 17px;
      border-radius: 50%; background: #0284c7; cursor: pointer;
      box-shadow: 0 1px 3px rgba(0,0,0,0.3);
    }}

    /* DATE / TIME INPUTS */
    .input-date {{
      width: 100%; padding: 7px 10px; border: 1.5px solid #cbd5e1; border-radius: 6px;
      font-size: 12px; font-weight: 600; background: #ffffff; color: #0f172a;
      outline: none; transition: border-color 0.15s;
    }}
    .input-date:focus {{ border-color: #0284c7; }}

    .preset-pill-group {{
      display: flex; flex-wrap: wrap; gap: 5px; margin-top: 7px;
    }}
    .preset-pill {{
      background: #f1f5f9; border: 1px solid #cbd5e1; border-radius: 14px;
      padding: 3px 9px; font-size: 10px; font-weight: 600; color: #475569;
      cursor: pointer; transition: all 0.15s;
    }}
    .preset-pill:hover {{ background: #e2e8f0; color: #0f172a; }}
    .preset-pill.active {{ background: #0284c7; color: #fff; border-color: #0284c7; }}

    /* ACTION BUTTONS */
    .btn-action {{
      width: 100%; padding: 8px 12px; border-radius: 6px; font-size: 11.5px;
      font-weight: 600; cursor: pointer; border: none; transition: all 0.15s ease;
      display: flex; align-items: center; justify-content: center; gap: 6px;
    }}
    .btn-primary {{
      background: #0284c7; color: #ffffff;
    }}
    .btn-primary:hover {{ background: #0369a1; }}
    .btn-storm {{
      background: #ec4899; color: #ffffff;
    }}
    .btn-storm:hover {{ background: #db2777; }}

    /* MAP CONTAINER */
    .map-pane {{
      flex: 1; height: 100%; position: relative;
    }}
    #map {{
      height: 100%; width: 100%;
    }}

    /* DYNAMIC CONTEXT-AWARE MAP LEGEND */
    .dynamic-legend {{
      position: absolute; bottom: 24px; right: 24px; z-index: 1000;
      background: rgba(255, 255, 255, 0.95); backdrop-filter: blur(8px);
      border: 1px solid #cbd5e1; border-radius: 8px; padding: 12px 14px;
      box-shadow: 0 4px 16px rgba(0,0,0,0.14); width: 330px; max-width: calc(100vw - 520px);
      font-size: 11px; transition: all 0.25s ease; max-height: calc(100vh - 120px); overflow-y: auto;
    }}
    .legend-header {{
      font-size: 12px; font-weight: 700; color: #0f172a; margin-bottom: 8px;
      display: flex; align-items: center; justify-content: space-between;
      border-bottom: 1.5px solid #e2e8f0; padding-bottom: 6px;
    }}
    .legend-item {{
      display: flex; align-items: center; justify-content: space-between;
      margin-bottom: 5px; font-size: 10.5px;
    }}
    .legend-swatch-box {{
      display: flex; align-items: center; gap: 7px;
    }}
    .legend-swatch {{
      width: 14px; height: 14px; border-radius: 3px; border: 1px solid rgba(0,0,0,0.25);
      flex-shrink: 0;
    }}
    .legend-status-badge {{
      font-size: 9px; font-weight: 700; padding: 1px 5px; border-radius: 3px;
    }}
    .status-exp {{ background: #fef3c7; color: #b45309; }}
    .status-sub {{ background: #e0f2fe; color: #0284c7; }}

    /* FLOATING TOP-RIGHT VIEW INDICATOR ON MAP */
    .map-view-banner {{
      position: absolute; top: 16px; left: 60px; z-index: 1000;
      background: rgba(15, 23, 42, 0.88); backdrop-filter: blur(6px);
      color: #fff; padding: 7px 14px; border-radius: 20px; font-size: 11.5px;
      font-weight: 600; display: flex; align-items: center; gap: 8px;
      box-shadow: 0 2px 8px rgba(0,0,0,0.2); border: 1px solid rgba(255,255,255,0.15);
    }}

    /* MODAL WINDOW */
    .modal-overlay {{
      display: none; position: fixed; top: 0; left: 0; width: 100vw; height: 100vh;
      background: rgba(15, 23, 42, 0.65); backdrop-filter: blur(4px);
      z-index: 2000; align-items: center; justify-content: center;
    }}
    .modal-overlay.open {{ display: flex; }}
    .modal-card {{
      background: #ffffff; border-radius: 10px; width: 740px; max-width: 90vw;
      max-height: 85vh; overflow-y: auto; padding: 24px; position: relative;
      box-shadow: 0 10px 25px rgba(0,0,0,0.3);
    }}
    .modal-close {{
      position: absolute; top: 16px; right: 18px; font-size: 20px;
      cursor: pointer; color: #64748b; border: none; background: none;
    }}

    /* DATA TABLES */
    .table-container {{
      max-height: 200px; overflow-y: auto; border: 1px solid #e2e8f0; border-radius: 6px;
    }}
    table.data-table {{
      width: 100%; border-collapse: collapse; font-size: 10.5px; text-align: left;
    }}
    table.data-table th {{
      background: #f1f5f9; padding: 6px 8px; font-weight: 700; color: #475569;
      position: sticky; top: 0; border-bottom: 1px solid #cbd5e1;
    }}
    table.data-table td {{
      padding: 5px 8px; border-bottom: 1px solid #f1f5f9; color: #334155;
    }}
    table.data-table tr:hover td {{ background: #f8fafc; }}
  </style>
</head>
<body>

  <!-- EXECUTIVE TOP HEADER -->
  <header class="app-header">
    <div class="header-branding">
      <span class="header-tag">GIST 250 v2.0</span>
      <div>
        <h1 class="header-title">Napa–Sonoma Marshes: Intertidal Inundation & Mudflat Modeling</h1>
        <p class="header-subtitle">Continuous Estuarine Hydrodynamics, LiDAR Bare-Earth Hypsometry & Remote Sensing</p>
      </div>
    </div>

    <!-- 3-WAY CURATED VIEW SWITCHER -->
    <div class="view-switcher">
      <button id="btnViewSimulator" class="view-btn active" onclick="switchCuratedView('simulator')">
        <span>🌊</span> Dynamic Inundation Simulator
      </button>
      <button id="btnViewMosaic" class="view-btn" onclick="switchCuratedView('mosaic')">
        <span>🌿</span> Wetland Habitat Mosaic
      </button>
      <button id="btnViewLidar" class="view-btn" onclick="switchCuratedView('lidar')">
        <span>🏔️</span> LiDAR Geomorphology
      </button>
    </div>

    <div class="header-actions">
      <div class="status-pill">
        <span class="status-dot"></span>
        <span id="geeStatusText">Native 20m Vectors Active</span>
      </div>
      <button class="btn-modal" onclick="openMethodologyModal()">📖 Methodology & Decisions</button>
    </div>
  </header>

  <!-- WORKSPACE -->
  <div class="app-workspace">

    <!-- 3-PANEL STREAMLINED SIDEBAR -->
    <aside class="sidebar">
      <!-- PANEL TABS -->
      <div class="sidebar-tabs">
        <button id="tabBtn1" class="tab-btn active" onclick="switchSidebarPanel(1)">🎛️ Scenario Sandbox & Tide Predictor</button>
        <button id="tabBtn2" class="tab-btn" onclick="switchSidebarPanel(2)">⚡ Storm Surge & Kelvin Tracker</button>
        <button id="tabBtn3" class="tab-btn" onclick="switchSidebarPanel(3)">📐 Model Training & Calibration</button>
      </div>

      <div class="sidebar-content">

        <!-- VIEW 2: WETLAND HABITAT MOSAIC SIDEBAR CONTROLS -->
        <div id="view2MosaicCard" class="card" style="border-top:3.5px solid #15803d; border-left:4px solid #15803d; display:none; background:#fcfdfc; margin-bottom:12px;">
          <div class="card-title" style="color:#15803d;">
            <span>🌿 Wetland Habitat Mosaic (View 2)</span>
            <span id="activeMosaicEpochBadge" style="font-size:10px; background:#dcfce7; color:#166534; padding:2px 7px; border-radius:4px; font-weight:700;">2025-10-20</span>
          </div>
          <div class="card-subtitle">
            Date-selectable DEM + MSAVI + MNDWI fusion (2016–2025) classifying vegetated berms/levees as vegetation and tracking tidal stage across phased pond breaches.
          </div>

          <!-- CLIENT-SIDE DATE PICKER & SCENE SELECTOR -->
          <div class="control-row" style="margin-top:8px;">
            <label for="mosaicDatePicker" style="display:block; font-size:11px; font-weight:700; color:#1e293b; margin-bottom:4px;">
              Pick Target Date (Snaps to Nearest Clear Sentinel-2 Pass):
            </label>
            <input type="date" id="mosaicDatePicker" class="input-date" min="2016-01-01" max="2025-12-31" value="2025-10-20" onchange="onMosaicDatePick(this.value)" style="margin-bottom:7px;">

            <label for="selectMosaicYear" style="display:block; font-size:10.5px; font-weight:700; color:#475569; margin-bottom:4px;">
              Or Choose Cloud-Free Acquisition Date (2016–2025):
            </label>
            <select id="selectMosaicYear" class="input-select" style="width:100%; padding:7px 10px; font-size:11.5px; font-weight:600; border:1.5px solid #cbd5e1; border-radius:6px; background:#ffffff; color:#0f172a; cursor:pointer;" onchange="onMosaicYearChange(this.value)">
              <option value="2025-10-20" selected>2025-10-20 — Autumn Low Ebb (All 1995–2017 Breaches Active)</option>
              <option value="2025-09-15">2025-09-15 — Early Autumn Intermediate Ebb</option>
              <option value="2025-08-01">2025-08-01 — Summer Lowest Spring Tide Benchmark</option>
              <option value="2024-09-30">2024-09-30 — Autumn 2024 Clear Overpass</option>
              <option value="2023-10-06">2023-10-06 — Autumn 2023 Clear Overpass</option>
              <option value="2022-09-06">2022-09-06 — Late Summer High Flood Tide</option>
              <option value="2021-10-16">2021-10-16 — Autumn 2021 Clear Overpass</option>
              <option value="2020-10-16">2020-10-16 — Autumn 2020 Clear Overpass</option>
              <option value="2019-09-12">2019-09-12 — Late Summer Intermediate Tide</option>
              <option value="2018-10-12">2018-10-12 — Autumn 2018 Clear Overpass</option>
              <option value="2017-10-07">2017-10-07 — Pond 6A Breach Year (Autumn Overpass)</option>
              <option value="2016-06-24">2016-06-24 — Post-CULL (2015) / Pre-Pond 6A (2017)</option>
            </select>
            <div class="preset-pill-group" style="margin-top:8px;">
              <span class="preset-pill active" id="pillMosaic2025" onclick="setMosaicYearPreset('2025')">2025</span>
              <span class="preset-pill" id="pillMosaic2022" onclick="setMosaicYearPreset('2022')">2022</span>
              <span class="preset-pill" id="pillMosaic2019" onclick="setMosaicYearPreset('2019')">2019</span>
              <span class="preset-pill" id="pillMosaic2016" onclick="setMosaicYearPreset('2016')">2016</span>
            </div>
          </div>

          <!-- ACQUISITION TIDE CALLOUT -->
          <div id="mosaicAcquisitionTideBox" style="margin-top:8px; padding:7px 10px; background:#eff6ff; border:1px solid #93c5fd; border-radius:6px; display:flex; justify-content:space-between; align-items:center;">
            <span style="font-size:10px; font-weight:700; color:#1e40af; text-transform:uppercase;">🌊 Tide at Acquisition:</span>
            <span id="mosaicAcquisitionTideVal" style="font-size:11.5px; font-weight:800; color:#1d4ed8;">-- ft NAVD88</span>
          </div>

          <!-- OVERLAY MUDFLAT EXPOSURE TIERS TOGGLE + TIDE/FLOOD COMPARE -->
          <div style="margin-top:8px; padding:7px 10px; background:#fffbeb; border:1px solid #fcd34d; border-radius:6px;">
            <label style="display:flex; align-items:center; gap:8px; cursor:pointer; font-size:10.5px; font-weight:700; color:#92400e;">
              <input type="checkbox" id="chkMosaicMudflatOverlay" onchange="toggleMosaicMudflatOverlay(this.checked)" style="width:14px; height:14px; accent-color:#d97706; cursor:pointer;">
              <span>Overlay LiDAR Mudflat Tiers on Habitat</span>
            </label>
            <div id="mosaicOverlayTestBar" style="display:none; margin-top:6px; gap:5px; flex-wrap:wrap;">
              <button type="button" onclick="applyMosaicOverlayOffset(0)" style="font-size:9.5px; font-weight:700; padding:3px 7px; border-radius:4px; border:1px solid #93c5fd; background:#eff6ff; color:#1d4ed8; cursor:pointer;">Acquisition Tide</button>
              <button type="button" onclick="applyMosaicOverlayOffset(1.0)" style="font-size:9.5px; font-weight:700; padding:3px 7px; border-radius:4px; border:1px solid #f9a8d4; background:#fdf2f8; color:#be185d; cursor:pointer;">+1.0 ft Flood Test</button>
              <button type="button" onclick="applyMosaicOverlayOffset(-1.0)" style="font-size:9.5px; font-weight:700; padding:3px 7px; border-radius:4px; border:1px solid #fcd34d; background:#fef3c7; color:#92400e; cursor:pointer;">-1.0 ft Low Tide</button>
            </div>
          </div>

          <div id="mosaicEpochDescription" style="margin-top:8px; padding:8px 10px; background:#f0fdf4; border:1px solid #bbf7d0; border-radius:6px; font-size:10.5px; color:#166534; line-height:1.45;">
            <strong>2025-10-20 Overpass:</strong> Autumn low ebb; vegetated berms/levees and senescent pickleweed plains mapped with DEM + MSAVI.
          </div>

          <!-- PHASED RESTORATION HISTORY NOTE -->
          <div style="margin-top:8px; padding:7px 9px; background:#fffbeb; border:1px solid #fde68a; border-radius:6px; font-size:9.5px; color:#78350f; line-height:1.4;">
            <strong>Phased Levee Breach History:</strong> Ponds were breached over two decades—<strong>2A</strong> (1995), <strong>3</strong> (2002), <strong>4 &amp; 5</strong> (2006), <strong>910</strong> (2008), <strong>WASH</strong> (2009), <strong>CRYS</strong> (2010), <strong>CULL</strong> (2015), <strong>6A</strong> (2017)—while <strong>Ponds 1, 1A, 2, 6, 7, 7A, 8</strong> remain managed.
          </div>

          <!-- TOPO-SPECTRAL FUSION TECHNICAL SUMMARY -->
          <div style="margin-top:8px; padding:8px 10px; background:#f8fafc; border:1px solid #e2e8f0; border-radius:6px; font-size:10px; color:#334155; line-height:1.4;">
            <div style="font-weight:700; color:#0f172a; margin-bottom:3px;">🔬 DEM + MSAVI + MNDWI Habitat Rules:</div>
            <div>• <strong>Emergent Marsh &amp; Vegetated Berms:</strong> MSAVI &ge; 0.18 OR (DEM &ge; 5.0' &amp; MNDWI &lt; 0.05 &amp; MSAVI &ge; 0.08)</div>
            <div>• <strong>Intertidal Mudflat / Pond Floors:</strong> DEM 2.0–5.0' &amp; -0.25 &lt; MNDWI &le; 0.0 &amp; NOT veg/water</div>
            <div>• <strong>Subtidal &amp; Flooded Channels:</strong> (MNDWI &gt; 0.0 &amp; DEM &lt; 4.5') OR (DEM &lt; 1.5' &amp; MNDWI &gt; -0.15)</div>
            <div>• <strong>Shallow Pannes &amp; Wet Beds:</strong> -0.04 &lt; MNDWI &le; 0.05 &amp; DEM &lt; 5.0' &amp; NOT channels</div>
            <div>• <strong>Bare Levee Crests / Roads:</strong> LiDAR DEM &gt; 7.0' &amp; MSAVI &lt; 0.08</div>
          </div>
        </div>

        <!-- VIEW 3: LIDAR GEOMORPHOLOGY ACQUISITION DETAILS CARD -->
        <div id="view3LidarCard" class="card" style="border-top:3.5px solid #0284c7; border-left:4px solid #0284c7; display:none; background:#f8fafc; margin-bottom:12px;">
          <div class="card-title" style="color:#0369a1;">
            <span>🏔️ LiDAR Acquisition Details (View 3)</span>
            <span style="font-size:10px; background:#e0f2fe; color:#0369a1; padding:2px 7px; border-radius:4px; font-weight:700;">1.0 ftUS</span>
          </div>
          <div class="card-subtitle">
            Verified bare-earth topo-bathy elevation source metadata from NOAA Office for Coastal Management &amp; USGS 3DEP.
          </div>

          <div style="font-size:10.5px; color:#334155; line-height:1.5; background:#ffffff; border:1px solid #e2e8f0; border-radius:6px; padding:9px 10px;">
            <div style="margin-bottom:6px;">
              <strong>Dataset:</strong> <code>{lidar_dataset_name}</code> ({lidar_distributor})
            </div>
            <div style="margin-bottom:6px;">
              <strong>Resolution &amp; CRS:</strong> <code>1.0 ftUS</code> native grid | California State Plane Zone 2 (<code>EPSG:6418</code>) | Vertical Datum <code>NAVD88 GEOID18</code> (<code>EPSG:{lidar_v_epsg}</code>)
            </div>
            <div style="margin-bottom:6px;">
              <strong>Vertical Accuracy &amp; Tile Coverage:</strong> {lidar_v_accuracy} | <code>{lidar_tiles_total}</code> candidate intersecting tiles (<code>{lidar_tiles_exact}</code> exact wetland overlap)
            </div>
            <div style="margin-top:7px; padding:7px 9px; background:#eff6ff; border:1px solid #bfdbfe; border-radius:5px; font-size:10px; color:#1e40af; line-height:1.45;">
              <strong>Hydro-Flattening &amp; Visualization Note:</strong> NOAA hydro-flattening holds permanent open-water surfaces flat at the LiDAR flight-epoch tide (masking deeper subtidal bathymetry). View 3 renders the seamless <code>USGS 3DEP 1m</code> (<code>NAVD88</code>) bare-earth elevation + 315&deg;/45&deg; multidirectional hillshade over the NOAA 1-ft tile grid (<code>noaaGridLayer</code>).
            </div>
          </div>
        </div>

        <!-- PANEL 1: DATE/TIME SCENARIO SANDBOX & TIDE PREDICTOR -->
        <div id="panel1" class="panel-pane active">

          <!-- 1. DATE PICKER & SCENARIO SELECTOR -->
          <div class="card" style="border-top:3px solid #0284c7;">
            <div class="card-title">
              <span>📅 Select Scenario Target Date</span>
              <span id="badgeTargetDate" style="font-size:10px; background:#e0f2fe; color:#0369a1; padding:2px 7px; border-radius:4px; font-weight:700;">{today_str}</span>
            </div>
            <div class="card-subtitle" style="display:flex; justify-content:space-between; align-items:center; gap:6px; flex-wrap:wrap;">
              <span>6-minute NOAA CO-OPS telemetry (today + 48h forecast) with harmonic fallback for custom dates.</span>
              <span id="badgeNoaaMode" style="font-size:9px; font-weight:700; padding:2px 6px; border-radius:10px; background:#dcfce7; color:#166534;">{noaa_source_badge}</span>
            </div>

            <div class="control-row">
              <input type="date" id="scenarioDatePicker" class="input-date" value="{today_str}" onchange="onTargetDateChange(this.value)">
              <div class="preset-pill-group">
                <span class="preset-pill active" id="presetToday" onclick="setPresetDate('{today_str}', this)">Today ({today_str[5:]})</span>
                <span class="preset-pill" onclick="setPresetDate('{tomorrow_str}', this)">Tomorrow (+24h)</span>
                <span class="preset-pill" onclick="setPresetDate('{day_after_str}', this)">+48h Forecast</span>
                <span class="preset-pill" onclick="setPresetDate('2026-12-23', this)">👑 Winter Solstice King Tide</span>
                <span class="preset-pill" onclick="setPresetDate('2026-06-21', this)">Summer Solstice Spring</span>
                <span class="preset-pill" onclick="setPresetDate('2025-08-01', this)">Lowest Benchmark (Aug 2025)</span>
              </div>
            </div>

            <!-- 24-HOUR DYNAMIC TIDAL CURVE -->
            <div style="height: 190px; width: 100%; margin-top: 10px; position: relative;">
              <canvas id="dayTideChart"></canvas>
            </div>

            <!-- INTERACTIVE SCRUB BANNER -->
            <div style="background:#f1f5f9; border:1px solid #cbd5e1; border-radius:6px; padding:7px 10px; font-size:10.5px; margin: 9px 0 6px 0; display:flex; justify-content:space-between; align-items:center;">
              <div><strong>Time:</strong> <span id="scrubHourDisplay">--:-- UTC</span></div>
              <div><strong>Tide:</strong> <span id="scrubTideDisplay" style="color:#0284c7; font-weight:700;">--</span></div>
              <div><strong>Mudflat:</strong> <span id="scrubMudflatDisplay" style="color:#d97706; font-weight:700;">--</span></div>
            </div>

            <!-- DAILY LOW-TIDE MUDFLAT EXPOSURE WINDOW CALLOUT -->
            <div id="exposureWindowCallout" style="background:#fffbeb; border:1px solid #fde68a; border-radius:6px; padding:8px 10px; margin-bottom:9px;">
              <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:4px;">
                <span style="font-size:10px; font-weight:700; color:#92400e; text-transform:uppercase; letter-spacing:0.3px;">☀️ Daily Low-Tide Mudflat Exposure Window</span>
                <span id="scrubSourceBadge" style="font-size:8.5px; font-weight:700; padding:1px 6px; border-radius:10px; background:#fef3c7; color:#b45309;">NOAA 6-Min</span>
              </div>
              <div style="display:grid; grid-template-columns:1fr 1fr; gap:8px;">
                <div onclick="jumpToPeakExposure()" title="Click to jump scrubber to Peak Exposure" style="cursor:pointer; background:#ffffff; border:1px solid #fcd34d; border-radius:5px; padding:5px 7px;">
                  <div style="font-size:8.5px; font-weight:600; color:#78350f; text-transform:uppercase;">Peak Exposure (Click)</div>
                  <div style="font-size:12px; font-weight:800; color:#b45309;" id="windowPeakAcres">-- ac</div>
                  <div style="font-size:9px; color:#92400e;" id="windowPeakTime">@ --:-- UTC (-- ft)</div>
                </div>
                <div style="background:#ffffff; border:1px solid #fcd34d; border-radius:5px; padding:5px 7px;">
                  <div style="font-size:8.5px; font-weight:600; color:#78350f; text-transform:uppercase;">Shelf Window (&le; +3.8 ft)</div>
                  <div style="font-size:12px; font-weight:800; color:#b45309;" id="windowDurationHrs">-- hrs / 24h</div>
                  <div style="font-size:9px; color:#92400e;">Primary &gt;500 ac shelf</div>
                </div>
              </div>
            </div>

            <!-- TIME SCRUBBER SLIDER -->
            <div class="control-row">
              <div class="slider-header">
                <span class="slider-label">Scrub Time of Day (6-Min Steps):</span>
                <span id="timeSliderVal" class="slider-badge">--:-- UTC</span>
              </div>
              <input type="range" id="timeScrubSlider" min="0" max="239" step="1" value="{default_scrub_idx}" oninput="onTimeScrubChange(this.value)">
              <div style="display:flex; justify-content:space-between; font-size:9px; color:#94a3b8; margin-top:2px;">
                <span>00:00</span>
                <span>06:00</span>
                <span>12:00</span>
                <span>18:00</span>
                <span>23:54 UTC</span>
              </div>
            </div>
          </div>

          <!-- 2. SCENARIO STRESS MODIFIERS (STORM + SLR) -->
          <div class="card">
            <div class="card-title">
              <span>Scenario Modifiers: Surge & Climate SLR</span>
              <button id="btnResetLiveNtr" onclick="resetToLiveNtr()" style="display:none; font-size:9.5px; font-weight:700; padding:2px 7px; border-radius:4px; border:1px solid #f472b6; background:#fdf2f8; color:#be185d; cursor:pointer;">Reset to Live NTR</button>
            </div>
            <div class="card-subtitle">
              Initialized with real NOAA observed Non-Tidal Residual (Observed &minus; Predicted). Drag slider to test storm or sea-level rise scenarios.
            </div>

            <!-- STORM SURGE SLIDER -->
            <div class="control-row">
              <div class="slider-header">
                <span class="slider-label">Storm Surge / Kelvin Wave Offset (NTR):</span>
                <span id="ntrSliderVal" class="slider-badge" style="background:#ec4899;">{default_live_ntr:+.2f} ft</span>
              </div>
              <input type="range" id="ntrSlider" min="-0.5" max="2.5" step="0.01" value="{default_live_ntr:.2f}" oninput="onNtrSliderChange(this.value)">
              <div style="display:flex; justify-content:space-between; font-size:9px; color:#94a3b8; margin-top:2px;">
                <span>-0.5 ft (High Pressure)</span>
                <span>0.0 (Astro)</span>
                <span>+0.65 ft (AR)</span>
                <span>+2.5 ft (Extreme)</span>
              </div>
            </div>

            <!-- SLR PRESET BUTTONS -->
            <div class="control-row">
              <span class="slider-label" style="display:block; margin-bottom:5px;">Sea Level Rise (SLR) Scenario Offset:</span>
              <div style="display:flex; flex-wrap:wrap; gap:5px;">
                <button class="preset-pill active" id="slrBtn0" onclick="setSlrOffset(0.0, this)">Baseline (+0')</button>
                <button class="preset-pill" id="slrBtn1" onclick="setSlrOffset(0.5, this)">+0.5 ft (2040)</button>
                <button class="preset-pill" id="slrBtn2" onclick="setSlrOffset(1.2, this)">+1.2 ft (2060)</button>
                <button class="preset-pill" id="slrBtn3" onclick="setSlrOffset(2.0, this)">+2.0 ft (2080)</button>
                <button class="preset-pill" id="slrBtn4" onclick="setSlrOffset(3.5, this)">+3.5 ft (2100)</button>
              </div>
            </div>
          </div>

          <!-- 3. CONTINUOUS ELEVATION SLICING & GEOMORPHIC BENCH -->
          <div class="card">
            <div class="card-title">Continuous 0.1 ft LiDAR Hypsometric Slicing</div>
            <div class="card-subtitle">
              Directly manipulate water elevation across the 1-ft bare-earth LiDAR DEM.
            </div>

            <div class="control-row">
              <div class="slider-header">
                <span class="slider-label">Water Level Elevation (NAVD88):</span>
                <span id="sandboxSliderVal" class="slider-badge">+3.30 ft</span>
              </div>
              <input type="range" id="sandboxSlider" min="1.5" max="6.5" step="0.1" value="3.3" oninput="onManualElevationSliderChange(this.value)">
              <div style="display:flex; justify-content:space-between; font-size:9px; color:#94a3b8; margin-top:2px;">
                <span>+1.5 ft (Extreme Ebb)</span>
                <span>+3.5 ft (Salt Pond Shelf)</span>
                <span>+6.5 ft (King High)</span>
              </div>
            </div>

            <!-- GEOMORPHIC BENCH IDENTIFIER (Decision 03) -->
            <div id="geomorphicBenchBox" style="background:#f8fafc; border:1px solid #e2e8f0; border-radius:6px; padding:8px 10px; margin-bottom:10px;">
              <div style="font-size:9.5px; font-weight:700; color:#64748b; text-transform:uppercase;">Active Geomorphic Feature:</div>
              <div id="geomorphicBenchText" style="font-size:12px; font-weight:700; color:#0284c7; margin-top:2px;">
                Major Restored Pond Sediment Plain (Ponds 1, 2, 2A, 3)
              </div>
              <div id="geomorphicBenchSub" style="font-size:9.5px; color:#64748b; margin-top:2px;">
                Slope &theta; &lt; 0.03%: 455.9 acres emerge across this single 0.2 ft vertical drop!
              </div>
            </div>

            <!-- SANDBOX STATS GRID -->
            <div class="kpi-grid-3">
              <div class="kpi-tile highlight">
                <div class="kpi-label">Exposed Mudflat</div>
                <div class="kpi-val" id="sandboxMudflatAcres">1,138.7 ac</div>
                <div class="kpi-sub" id="sandboxMudflatKm2">4.61 km&sup2;</div>
              </div>
              <div class="kpi-tile">
                <div class="kpi-label">Submerged Mudflat</div>
                <div class="kpi-val" id="sandboxSubmergedAcres">511.3 ac</div>
                <div class="kpi-sub">Intertidal Shelf</div>
              </div>
              <div class="kpi-tile">
                <div class="kpi-label">Deep Slough Water</div>
                <div class="kpi-val" id="sandboxWaterAcres">7,512 ac</div>
                <div class="kpi-sub">Navigation Axis</div>
              </div>
            </div>

            <!-- EMPIRICAL LIDAR HYPSOMETRY SUMMARY TABLE (Decision 02 & 03) -->
            <details style="margin-top:8px; font-size:10px; color:#475569; cursor:pointer;">
              <summary><strong>📊 View Estuarine Terracing Marginal Acreage Table (Decision 03)</strong></summary>
              <table style="width:100%; border-collapse:collapse; margin-top:6px; font-size:9.5px;">
                <thead>
                  <tr style="background:#f1f5f9; text-align:left;">
                    <th style="padding:4px;">Water Level</th>
                    <th style="padding:4px;">Cumulative Area</th>
                    <th style="padding:4px;">Marginal &Delta;A</th>
                    <th style="padding:4px;">Geomorphic Landscape Feature</th>
                  </tr>
                </thead>
                <tbody>
                  <tr><td style="padding:3px;">+5.1 ft</td><td>40.6 ac</td><td>+25.9 ac</td><td>High Marsh Ecotone</td></tr>
                  <tr><td style="padding:3px;">+4.5 ft</td><td>119.2 ac</td><td>+40.7 ac</td><td>Upper Mudflat Margin</td></tr>
                  <tr><td style="padding:3px;">+3.9 ft</td><td>326.1 ac</td><td>+78.5 ac</td><td>Intermediate Channel Flats</td></tr>
                  <tr style="background:#fef3c7; font-weight:700;"><td style="padding:3px;">+3.3 ft</td><td>1,138.7 ac</td><td>+455.9 ac</td><td>Major Restored Pond Sediment Plain</td></tr>
                  <tr><td style="padding:3px;">+3.1 ft</td><td>1,201.8 ac</td><td>+63.1 ac</td><td>Incised Slough Channel Banks</td></tr>
                  <tr><td style="padding:3px;">+2.9 ft</td><td>1,270.3 ac</td><td>+68.5 ac</td><td>Incised Slough Channel Banks</td></tr>
                  <tr style="background:#ecfeff; font-weight:700;"><td style="padding:3px;">+2.7 ft</td><td>1,504.2 ac</td><td>+233.9 ac</td><td>Outer San Pablo Bay Delta Bench</td></tr>
                  <tr><td style="padding:3px;">+2.1 ft</td><td>1,637.5 ac</td><td>+78.2 ac</td><td>Subtidal Shoal Margin</td></tr>
                </tbody>
              </table>
              <div style="font-size:9px; color:#64748b; margin-top:4px;">
                Empirical Percentiles (Decision 02): p10 = +2.82', p25 = +3.06', p50 = +3.45', p75 = +3.94' NAVD88.
              </div>
            </details>
          </div>

        </div>

        <!-- PANEL 2: REAL-TIME STORM SURGE & KELVIN WAVE TRACKER -->
        <div id="panel2" class="panel-pane">
          <div class="card">
            <div class="card-title">
              <span>Dual NOAA CO-OPS Estuarine Telemetry</span>
              <span id="badgePanel2Time" style="font-size:9.5px; background:#e0f2fe; color:#0369a1; padding:2px 6px; border-radius:4px; font-weight:700;">--</span>
            </div>
            <div class="card-subtitle">
              Synchronized estuarine interpolation accounting for the Carquinez Strait hydraulic head offset (Cheng &amp; Gartner 1985).
            </div>

            <div style="display:grid; grid-template-columns:1fr 1fr; gap:8px; margin-bottom:12px;">
              <div style="background:#f8fafc; border:1px solid #e2e8f0; border-radius:6px; padding:8px;">
                <div style="font-size:9.5px; font-weight:700; color:#0369a1;">STATION #9414863 (Richmond)</div>
                <div style="font-size:9px; color:#64748b;">San Pablo Bay Marine Seaward</div>
                <div id="valRichmondGauge" style="font-size:16px; font-weight:800; color:#0f172a; margin-top:2px;">-- ft</div>
                <div id="lblRichmondSource" style="font-size:9px; color:#64748b;">NAVD88 (Synced)</div>
              </div>

              <div style="background:#f8fafc; border:1px solid #e2e8f0; border-radius:6px; padding:8px;">
                <div style="font-size:9.5px; font-weight:700; color:#0369a1;">STATION #9415144 (Port Chicago)</div>
                <div style="font-size:9px; color:#64748b;">Suisun Bay / Delta Landward</div>
                <div id="valPortChicagoGauge" style="font-size:16px; font-weight:800; color:#0f172a; margin-top:2px;">-- ft</div>
                <div id="lblPortChicagoSource" style="font-size:9px; color:#64748b;">NAVD88 (Synced)</div>
              </div>
            </div>

            <!-- LOCALIZED NAPA INTERPOLATION -->
            <div style="background:#eff6ff; border:1.5px solid #93c5fd; border-radius:6px; padding:10px; margin-bottom:12px;">
              <div style="display:flex; justify-content:space-between; align-items:center;">
                <div>
                  <div style="font-size:10px; font-weight:700; color:#1d4ed8; text-transform:uppercase;">Napa Marshes Hydraulic Level</div>
                  <div style="font-size:9px; color:#64748b;">0.55&times;Richmond + 0.45&times;Port Chicago</div>
                </div>
                <div id="valNapaCalculated" style="font-size:20px; font-weight:800; color:#1d4ed8;">-- ft</div>
              </div>
              <div style="display:flex; justify-content:space-between; margin-top:6px; font-size:10px; color:#475569; border-top:1px dashed #bfdbfe; padding-top:4px;">
                <span>Estuarine Head Offset: <strong id="valHeadOffset">-- ft</strong></span>
                <span>MLLW Equivalent: <strong id="valMllwCalc">-- ft</strong></span>
              </div>
            </div>
          </div>

          <!-- NON-TIDAL RESIDUAL (NTR) DECOMPOSITION -->
          <div class="card" style="border-left:4px solid #ec4899;">
            <div class="card-title">
              <span>Non-Tidal Residual (NTR) Decomposition</span>
              <span style="font-size:10px; background:#fce7f3; color:#be185d; padding:2px 6px; border-radius:4px; font-weight:700;">STORM FORCING</span>
            </div>
            
            <div class="kpi-grid-3">
              <div class="kpi-tile">
                <div class="kpi-label">Astronomical</div>
                <div class="kpi-val" id="valAstroTide">-- ft</div>
                <div class="kpi-sub">Predicted Tide</div>
              </div>
              <div class="kpi-tile penalty">
                <div class="kpi-label">NTR Anomaly</div>
                <div class="kpi-val" id="valNtrOffset">-- ft</div>
                <div class="kpi-sub" id="lblNtrSource">Obs &minus; Pred</div>
              </div>
              <div class="kpi-tile highlight">
                <div class="kpi-label">Total Water</div>
                <div class="kpi-val" id="valObsTide">-- ft</div>
                <div class="kpi-sub" id="lblObsSource">NAVD88 Surface</div>
              </div>
            </div>

            <!-- STORM HABITAT PENALTY CALLOUT -->
            <div style="background:#fdf2f8; border:1px solid #fbcfe8; border-radius:6px; padding:10px; margin-bottom:12px;">
              <div style="font-size:11px; font-weight:700; color:#9d174d; margin-bottom:3px;">
                🚨 Storm-Drowned Intertidal Zone: <span id="valStormPenaltyAcres">0.0 Acres</span>
              </div>
              <p id="stormPenaltyDesc" style="font-size:10.5px; color:#831843; margin:0; line-height:1.45;">
                Synchronizing storm-drowned mudflat acreage with active tidal step...
              </p>
            </div>

            <button id="btnHighlightStorm" class="btn-action btn-storm" onclick="toggleStormFootprintHighlight()">
              🌸 Toggle Storm Anomaly Footprint on Map
            </button>
          </div>

          <!-- DECISION 09: ESTUARINE WATER SURFACE TILT & TIDAL PHASE PROPAGATION -->
          <div class="card" style="border-left:4px solid #0891b2;">
            <div class="card-title">
              <span>Estuarine Water Surface Tilt & Phase Lag (Decision 09)</span>
              <span style="font-size:9.5px; color:#0891b2; font-weight:700;">c = &radic;(gH) &approx; 6 m/s</span>
            </div>
            <p style="font-size:10.5px; color:#334155; line-height:1.45; margin:0 0 8px 0;">
              Along the 20 km axis from San Pablo Bay up the Napa River, shallow-water wave celerity creates a <strong>25 to 45 minute tidal phase lag</strong>. During mid-flood and mid-ebb, this introduces a <strong>0.4 to 0.6 ft vertical surface tilt</strong>.
            </p>
            <div style="display:grid; grid-template-columns:1fr 1fr; gap:6px; font-size:10px;">
              <div style="background:#f0fdfa; padding:6px; border-radius:4px; border:1px solid #ccfbf1;">
                <strong>Seaward (South Bay):</strong> Phase 0 min<br>
                <span style="color:#0f766e;">Direct ocean tide entry</span>
              </div>
              <div style="background:#f0fdfa; padding:6px; border-radius:4px; border:1px solid #ccfbf1;">
                <strong>Landward (North Napa):</strong> Phase +35 min<br>
                <span style="color:#0f766e;">Surface delta: &plusmn;0.45 ft</span>
              </div>
            </div>
          </div>
        </div>

        <!-- PANEL 3: MODEL TRAINING & SENTINEL-2 CALIBRATION -->
        <div id="panel3" class="panel-pane">
          <div class="card">
            <div class="card-title">Waterline Method & Sentinel-2 Calibration</div>
            <div class="card-subtitle">
              How optical satellite waterlines were cross-checked against and replaced by the continuous 1-ft LiDAR hypsometric curve.
            </div>
            <p style="font-size:11px; color:#334155; line-height:1.5; margin:0 0 10px 0;">
              In accordance with <em>Murray et al. (2019)</em> and <em>Ryu et al. (2002)</em>, {len(scenes_data)} Sentinel-2 MSI overpasses (Aug–Oct 2025) were temporally matched to 6-minute NOAA tide gauge observations; {len(curve_data)} cloud-clear scenes (&lt;14% cloud) yielded optical MNDWI/MSAVI waterlines at the native 20m constraint (Decision 01).
            </p>

            <!-- TURBIDITY & DAMP-EDGE BIAS CALLOUT -->
            <div style="background:#eff6ff; border:1px solid #bfdbfe; border-radius:6px; padding:10px; margin-bottom:4px;">
              <div style="font-size:11px; font-weight:700; color:#1d4ed8; margin-bottom:3px;">
                💡 Why Raw Optical Calibration Fails Alone (R&sup2; &approx; 0.41&ndash;0.43)
              </div>
              <p style="font-size:10.5px; color:#1e40af; margin:0; line-height:1.45;">
                Raw optical scenes show high scatter: <strong>2025-08-11</strong> spiked to <strong>3,064.8 ac</strong> from suspended sediment plumes, and high-tide scenes (&gt;+4.5 ft) suffer damp-edge spectral bias (705&ndash;1,147 ac vs. &le;119 ac LiDAR). Anchoring to the 1-ft bare-earth LiDAR DEM guarantees physical monotonicity.
              </p>
            </div>
          </div>

          <!-- TRAINING SCENES TABLE -->
          <div class="card">
            <div class="card-title">
              <span>Sentinel-2 Calibration Scenes ({len(scenes_data)} Matched / {len(curve_data)} Clear)</span>
              <span style="font-size:9.5px; color:#64748b;">Aug–Oct 2025</span>
            </div>
            <div class="table-container">
              <table class="data-table" id="trainingScenesTable">
                <thead>
                  <tr>
                    <th>Rank</th>
                    <th>Date</th>
                    <th>Napa WL</th>
                    <th>Raw Optical</th>
                    <th>LiDAR Model</th>
                  </tr>
                </thead>
                <tbody>
                  <!-- Populated via JS -->
                </tbody>
              </table>
            </div>
          </div>

          <!-- EMPIRICAL VS LIDAR CURVE CHART -->
          <div class="card">
            <div class="card-title">Empirical Satellite Waterlines vs. LiDAR Model</div>
            <div class="card-subtitle" id="calibChartSubtitle">
              Raw optical MNDWI/MSAVI vs. tidal stage (R&sup2; = 0.41 all scenes; 0.43 excl. 2025-08-11 3,064.8 ac turbidity outlier) due to high-tide damp-edge spectral bias.
            </div>
            <div style="height: 215px; width: 100%; position: relative;">
              <canvas id="calibrationChart"></canvas>
            </div>
          </div>

          <!-- 2016-2025 TOPO-SPECTRAL FUSION VALIDATION SUMMARY CARD -->
          <div class="card" style="border-left:4px solid #15803d;">
            <div class="card-title">
              <span>2016&ndash;2025 Topo-Spectral Fusion Validation</span>
              <span style="font-size:9.5px; background:#dcfce7; color:#166534; padding:2px 6px; border-radius:4px; font-weight:700;">GEE PIXEL AUDIT</span>
            </div>
            <div class="card-subtitle">
              Fusing USGS 3DEP 1-ft LiDAR DEM with Sentinel-2 MSAVI/MNDWI recovers senescent autumn pickleweed &amp; wetted fringe marsh missed by optical-only classifiers.
            </div>

            <div style="display:grid; grid-template-columns:1fr 1fr; gap:8px; margin-bottom:10px;">
              <div style="background:#f0fdf4; border:1px solid #bbf7d0; border-radius:6px; padding:7px 9px;">
                <div style="font-size:8.5px; font-weight:700; color:#166534; text-transform:uppercase;">2025 Marsh Recovered</div>
                <div style="font-size:15px; font-weight:800; color:#15803d;" id="auditDelta2025">+764.4 ac</div>
                <div style="font-size:8.5px; color:#166534;">3,181.3 vs 2,416.9 ac optical</div>
              </div>
              <div style="background:#f0fdf4; border:1px solid #bbf7d0; border-radius:6px; padding:7px 9px;">
                <div style="font-size:8.5px; font-weight:700; color:#166534; text-transform:uppercase;">2022 Marsh Recovered</div>
                <div style="font-size:15px; font-weight:800; color:#15803d;" id="auditDelta2022">+1,000.2 ac</div>
                <div style="font-size:8.5px; color:#166534;">2,754.6 vs 1,754.4 ac optical</div>
              </div>
            </div>

            <div class="table-container" style="max-height:150px;">
              <table class="data-table" id="epochAuditTable">
                <thead>
                  <tr>
                    <th>Epoch</th>
                    <th>Tide (NAVD)</th>
                    <th>Mudflat</th>
                    <th>Topo-Spec Marsh</th>
                    <th>Optical-Only</th>
                    <th>Delta</th>
                  </tr>
                </thead>
                <tbody>
                  <!-- Populated via JS from epochAuditData -->
                </tbody>
              </table>
            </div>
            <div style="font-size:9px; color:#64748b; margin-top:6px; line-height:1.35;">
              Note: Positive deltas in autumn scenes (2022, 2025) reflect senescent pickleweed recovery; negative deltas in peak-summer scenes (2016, 2019) reflect upland levee vegetation (&gt;+7.0 ft) excluded from emergent marsh.
            </div>
          </div>
        </div>

      </div>
    </aside>

    <!-- MAP CONTAINER -->
    <main class="map-pane">
      <div id="map"></div>

      <!-- ACTIVE VIEW BANNER -->
      <div id="mapViewBanner" class="map-view-banner">
        <span id="bannerIcon">🌊</span>
        <span id="bannerTitle">Dynamic Inundation Simulator (0.1 ft Slicing)</span>
      </div>

      <!-- DYNAMIC CONTEXT-AWARE LEGEND -->
      <div id="dynamicLegend" class="dynamic-legend">
        <!-- Injected via JavaScript -->
      </div>
    </main>

  </div>

  <!-- SCIENTIFIC METHODOLOGY MODAL -->
  <div id="methodologyModal" class="modal-overlay" onclick="closeMethodologyModal(event)">
    <div class="modal-card" onclick="event.stopPropagation()">
      <button class="modal-close" onclick="closeMethodologyModal()">&times;</button>
      <h2 style="font-size:18px; color:#0f172a; margin-top:0;">GIST 250: Scientific Justifications & Methodology Ledger</h2>
      <p style="font-size:12px; color:#64748b; margin-bottom:16px;">
        Documented in <code>METHODOLOGY_JUSTIFICATIONS.md</code> | Reference Datums: NAVD88 (GEOID18) & NAD83 CA State Plane II.
      </p>

      <div style="font-size:11.5px; line-height:1.6; color:#334155;">
        <h4 style="color:#0284c7; margin:12px 0 4px 0;">Decision 01: Multi-Sensor Resolution & Native 20m Delineation Threshold</h4>
        <p>Because Sentinel-2 SWIR Band 11 (governing MNDWI water extraction) is natively 20 meters, optical mudflats are physically capped at 20m. Re-vectorizing at native 20m with an explicit 1,600 m&sup2; MMU eliminates coarse 60m stair-step chunk artifacts without false precision.</p>

        <h4 style="color:#0284c7; margin:12px 0 4px 0;">Decision 02 & 03: 0.1 ft Slicing & Estuarine Terracing</h4>
        <p>LiDAR DEM analysis revealed 55% of all mudflat habitat (812.6 acres) lies within an 11-inch vertical window (+3.3 to +3.9 ft NAVD88). Continuous 0.1 ft slicing mirrors physical depositional shelves (breached salt pond plains: 455.9 ac vs. steep cut banks: 68.5 ac).</p>

        <h4 style="color:#0284c7; margin:12px 0 4px 0;">Decision 04: Non-Tidal Residual (NTR) & Kelvin Waves</h4>
        <p>Coastally trapped poleward Kelvin waves and winter atmospheric rivers elevate bay water levels by +0.5 to +1.2 ft, drowning hundreds of acres of intertidal mudflats even during predicted astronomical low tides.</p>

        <h4 style="color:#0284c7; margin:12px 0 4px 0;">Decision 06: Full Wetland Land-Cover Mosaic</h4>
        <p>Classified via Cowardin wetland standards: Rooted Emergent Marsh (MSAVI &ge; 0.18), Exposed Mudflat (-0.25 &lt; MNDWI &le; 0.0 & MSAVI &lt; 0.15), Shallow Pannes (-0.05 &lt; MNDWI &le; 0.08), Subtidal Sloughs (MNDWI &gt; 0.0), and Levees (DEM &gt; 6.5 ft).</p>

        <h4 style="color:#0284c7; margin:12px 0 4px 0;">Decision 07: Micro-Topographic LiDAR & Hillshade</h4>
        <p>1-ft NOAA bare-earth DEM reveals dendritic relic channels and levee breach sills otherwise invisible under optical imagery.</p>

        <h4 style="color:#0284c7; margin:12px 0 4px 0;">Decision 08: Restoration Levee Breach Hydraulics & Non-Public Data</h4>
        <p>Ethical handling of non-public agency data (culvert flap-gates and weir discharge dimensions) by documenting physical hysteresis without disclosing restricted infrastructure.</p>

        <h4 style="color:#0284c7; margin:12px 0 4px 0;">Decision 09: Dynamic Estuarine Water Surface Tilt & Phase Lag</h4>
        <p>Along the 20 km axis from San Pablo Bay up the Napa River, shallow-water wave celerity produces a 25 to 45 minute tidal phase lag, causing 0.4 to 0.6 ft surface tilt during mid-ebb and mid-flood.</p>

        <h4 style="color:#0284c7; margin:12px 0 4px 0;">Decision 10: Hydrologic Flow-Path Connectivity vs. Bathtub Flooding</h4>
        <p>Interior subsided basins (e.g. managed seasonal duck clubs at +2.5 ft) are protected behind +7.5 ft agricultural levees. Strict 8-connected flood fill from open tidal waters prevents false interior bathtub inundation.</p>
      </div>
    </div>
  </div>

  <!-- EMBEDDED GEOSPATIAL PAYLOADS & ENGINE LOGIC -->
  <script>
    // Embedded Data Payloads
    var boundaryData = {boundary_str};
    var mudLowData = {mud_low_str};
    var mudHighData = {mud_high_str};
    var intertidalLostData = {intertidal_lost_str};
    var shallowData = {shallow_str};
    var tiersData = {tiers_str};
    var tilesData = {tiles_str};
    var scenesData = {scenes_str};
    var curveData = {curve_str};
    var epochAuditData = {epoch_audit_str};
    var noaaTelemetry = {noaa_telemetry_str};
    var currentDayCurve = {initial_curve_str};
    var hypsoAnchors = {anchors_str};
    var eeTiles = {ee_tiles_str};

    // State Variables
    var currentCuratedView = 'simulator'; // 'simulator', 'mosaic', 'lidar'
    var stormFootprintActive = false;
    var currentWaterLevel = 3.30;
    var currentAstroTide = 3.18;
    var currentNtrOffset = {default_live_ntr:.2f};
    var currentSlrOffset = 0.0;
    var ntrUserOverride = false;
    var activeScrubIndex = {default_scrub_idx};
    var peakExposureIndex = 0;
    var selectedTargetDate = '{today_str}';
    var colorByTiersMode = true; // true = distinct hypsometric colors, false = uniform sediment amber
    var mosaicMudflatOverlayActive = false;

    // Harmonic Tidal Prediction in Client-Side JavaScript
    function calculateAstroTide(dt) {{
      var epoch = new Date('2025-01-01T00:00:00Z');
      var deltaHours = (dt.getTime() - epoch.getTime()) / (1000 * 3600.0);
      var z0 = 3.90;
      var constituents = [
        {{ name: 'M2', amp: 1.78, period: 12.4206012, phase: 1.25 }},
        {{ name: 'S2', amp: 0.42, period: 12.0000000, phase: 2.10 }},
        {{ name: 'N2', amp: 0.36, period: 12.6583475, phase: 0.85 }},
        {{ name: 'K1', amp: 0.96, period: 23.9344721, phase: 3.40 }},
        {{ name: 'O1', amp: 0.58, period: 25.8193417, phase: 2.80 }},
        {{ name: 'P1', amp: 0.31, period: 24.0658902, phase: 3.20 }},
        {{ name: 'M4', amp: 0.08, period: 6.2103006, phase: 0.50 }}
      ];
      var wl = z0;
      for (var i = 0; i < constituents.length; i++) {{
        var c = constituents[i];
        wl += c.amp * Math.cos((2.0 * Math.PI * deltaHours / c.period) - c.phase);
      }}
      return Math.round(wl * 100) / 100;
    }}

    // Piecewise Linear Hypsometric Interpolation (Decision 03)
    function getMudflatAcresAtWaterLevel(wl) {{
      if (wl <= hypsoAnchors[0][0]) return hypsoAnchors[0][1];
      if (wl >= hypsoAnchors[hypsoAnchors.length - 1][0]) return hypsoAnchors[hypsoAnchors.length - 1][1];
      for (var i = 0; i < hypsoAnchors.length - 1; i++) {{
        var x0 = hypsoAnchors[i][0];
        var y0 = hypsoAnchors[i][1];
        var x1 = hypsoAnchors[i + 1][0];
        var y1 = hypsoAnchors[i + 1][1];
        if (wl >= x0 && wl <= x1) {{
          var frac = (wl - x0) / (x1 - x0);
          return y0 + frac * (y1 - y0);
        }}
      }}
      return 0.0;
    }}

    // INITIALIZE LEAFLET MAP
    var map = L.map('map', {{
      center: [38.16, -122.35],
      zoom: 12,
      zoomControl: true
    }});

    // Basemaps
    var esriSatellite = L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{{z}}/{{y}}/{{x}}', {{
      attribution: 'Esri World Imagery, Maxar, Earthstar Geographics'
    }}).addTo(map);

    // Renamed Boundary Layer (Descriptive, No cryptic ds3077 in label)
    var boundaryLayer = L.geoJSON(boundaryData, {{
      style: {{ color: '#0284c7', weight: 2.2, fillOpacity: 0.04, dashArray: '5,5' }},
      onEachFeature: function(f, l) {{
        l.bindPopup('<strong>Napa–Sonoma Marshes Wildlife Area</strong><br>California Dept. of Fish and Wildlife (CDFW Public Lands ds3077)<br>Total Area: 24,716 acres (100.02 km&sup2;)');
      }}
    }}).addTo(map);

    // View 1: Dynamic Tiers Layer (High-Contrast Vibrant Hypsometric Palette)
    var tierThresholds = {{ 1: 3.2, 2: 3.8, 3: 4.4, 4: 5.0, 5: 5.6, 6: 6.5 }};
    var tierColors = ['#facc15', '#f59e0b', '#d97706', '#ea580c', '#c2410c', '#7c2d12'];

    function getFeatureStyle(f) {{
      var t = f.properties.tier || 1;
      var thresh = tierThresholds[t] || 5.0;
      var isMosaicOverlay = (currentCuratedView === 'mosaic');

      // Check if feature is drowned specifically by Storm / Kelvin anomaly
      if (stormFootprintActive && thresh > currentAstroTide && thresh <= currentWaterLevel) {{
        return isMosaicOverlay
          ? {{ color: '#be185d', weight: 1.8, fillColor: '#ec4899', fillOpacity: 0.45 }}
          : {{ color: '#be185d', weight: 1.5, fillColor: '#ec4899', fillOpacity: 0.90 }};
      }}

      // Exposed vs Submerged
      if (currentWaterLevel < thresh) {{
        var col = colorByTiersMode ? tierColors[Math.min(t - 1, 5)] : '#d97706';
        return isMosaicOverlay
          ? {{ color: '#fef08a', weight: 1.5, fillColor: col, fillOpacity: 0.34 }}
          : {{ color: '#78350f', weight: 0.8, fillColor: col, fillOpacity: 0.84 }};
      }} else {{
        return isMosaicOverlay
          ? {{ color: 'transparent', weight: 0, opacity: 0, fillColor: 'transparent', fillOpacity: 0 }}
          : {{ color: '#0369a1', weight: 0.3, fillColor: '#0284c7', fillOpacity: 0.12 }};
      }}
    }}

    var dynamicTiersLayer = L.geoJSON(tiersData, {{
      style: getFeatureStyle,
      onEachFeature: function(f, l) {{
        var t = f.properties.tier || 1;
        var thresh = tierThresholds[t] || 5.0;
        l.bindPopup('<strong>Hypsometric Mudflat Tier ' + t + '</strong><br>Inundation Threshold: +' + thresh.toFixed(1) + ' ft NAVD88<br>Derived from NOAA 1-ft Bare-Earth LiDAR');
      }}
    }}).addTo(map);

    // NOAA Tide Gauge Stations
    var stationRichmond = L.circleMarker([37.9283, -122.4000], {{
      radius: 7, color: '#0369a1', fillColor: '#38bdf8', fillOpacity: 0.9, weight: 2
    }}).addTo(map).bindPopup('<strong>NOAA Station #9414863 (Richmond)</strong><br>San Pablo Bay Seaward Entrance');

    var stationPortChicago = L.circleMarker([38.0560, -122.0395], {{
      radius: 7, color: '#0369a1', fillColor: '#38bdf8', fillOpacity: 0.9, weight: 2
    }}).addTo(map).bindPopup('<strong>NOAA Station #9415144 (Port Chicago)</strong><br>Suisun Bay / Delta Landward Boundary');

    // Helper: create persistent static EPSG:3857 PNG overlay (never expires on GitHub Pages)
    // with GEE XYZ tile fallback if static asset is absent.
    function createRasterOverlay(staticRelUrl, geeTileUrl, opacity) {{
      if (staticRelUrl && eeTiles && eeTiles.static_bounds) {{
        return L.imageOverlay(staticRelUrl, eeTiles.static_bounds, {{ opacity: opacity, interactive: false }});
      }}
      if (geeTileUrl) {{
        return L.tileLayer(geeTileUrl, {{ maxZoom: 18, opacity: opacity }});
      }}
      return null;
    }}

    // View 2: Wetland Habitat Mosaic (Static GEE Raster + Vector Fallback)
    var defaultMosaicDate = '2025-10-20';
    var defaultStaticMosaic = (eeTiles.mosaic_static && eeTiles.mosaic_static[defaultMosaicDate]) || null;
    var defaultMosaicUrl = (eeTiles.mosaic_epochs && eeTiles.mosaic_epochs['2025']) || eeTiles.mosaic_url;
    var mosaicTileLayer = createRasterOverlay(defaultStaticMosaic, defaultMosaicUrl, 0.88);
    var shallowLayer = L.geoJSON(shallowData, {{
      style: {{ color: '#06b6d4', weight: 1, fillColor: '#06b6d4', fillOpacity: 0.55 }}
    }});
    var mudLowLayer = L.geoJSON(mudLowData, {{
      style: {{ color: '#b45309', weight: 1.2, fillColor: '#d97706', fillOpacity: 0.70 }}
    }});

    // View 3: LiDAR Geomorphology (Static 3DEP DEM & Hillshade + NOAA Grid)
    var demTileLayer = createRasterOverlay(eeTiles.dem_static, eeTiles.dem_url, 0.82);
    var hillshadeTileLayer = createRasterOverlay(eeTiles.hillshade_static, eeTiles.hillshade_url, 0.65);
    var noaaGridLayer = L.geoJSON(tilesData, {{
      style: function(f) {{
        return f.properties.is_sample
          ? {{ color: '#dc2626', weight: 2.5, fillColor: '#dc2626', fillOpacity: 0.4 }}
          : {{ color: '#ca8a04', weight: 1, dashArray: '4,4', fillColor: '#facc15', fillOpacity: 0.08 }};
      }},
      onEachFeature: function(f, l) {{
        var p = f.properties;
        l.bindPopup('<strong>NOAA LiDAR Tile:</strong> ' + p.tile_id + '<br><strong>File:</strong> ' + p.filename + '<br><a href=\"' + p.url + '\" target=\"_blank\">Download GeoTIFF</a>');
      }}
    }});

    map.fitBounds(boundaryLayer.getBounds(), {{ padding: [25, 25] }});

    // -------------------------------------------------------------
    // 3-WAY CURATED MAP VIEW SWITCHER LOGIC
    // -------------------------------------------------------------
    function switchCuratedView(viewId) {{
      currentCuratedView = viewId;

      document.getElementById('btnViewSimulator').classList.toggle('active', viewId === 'simulator');
      document.getElementById('btnViewMosaic').classList.toggle('active', viewId === 'mosaic');
      document.getElementById('btnViewLidar').classList.toggle('active', viewId === 'lidar');

      var bannerIcon = document.getElementById('bannerIcon');
      var bannerTitle = document.getElementById('bannerTitle');

      // Clear layers
      if (map.hasLayer(dynamicTiersLayer)) map.removeLayer(dynamicTiersLayer);
      if (map.hasLayer(shallowLayer)) map.removeLayer(shallowLayer);
      if (map.hasLayer(mudLowLayer)) map.removeLayer(mudLowLayer);
      if (mosaicTileLayer && map.hasLayer(mosaicTileLayer)) map.removeLayer(mosaicTileLayer);
      if (demTileLayer && map.hasLayer(demTileLayer)) map.removeLayer(demTileLayer);
      if (hillshadeTileLayer && map.hasLayer(hillshadeTileLayer)) map.removeLayer(hillshadeTileLayer);
      if (map.hasLayer(noaaGridLayer)) map.removeLayer(noaaGridLayer);

      var v2Card = document.getElementById('view2MosaicCard');
      var v3Card = document.getElementById('view3LidarCard');

      if (viewId === 'simulator') {{
        bannerIcon.textContent = '🌊';
        bannerTitle.textContent = 'Dynamic Inundation Simulator (0.1 ft Continuous Slicing)';
        dynamicTiersLayer.setStyle(getFeatureStyle);
        map.addLayer(dynamicTiersLayer);
        map.addLayer(stationRichmond);
        map.addLayer(stationPortChicago);
        if (v2Card) v2Card.style.display = 'none';
        if (v3Card) v3Card.style.display = 'none';
      }} else if (viewId === 'mosaic') {{
        bannerIcon.textContent = '🌿';
        var activeVal = document.getElementById('selectMosaicYear') ? document.getElementById('selectMosaicYear').value : '2025-10-20';
        var resolvedDate = resolveMosaicDate(activeVal);
        var meta = (eeTiles && eeTiles.mosaic_meta && eeTiles.mosaic_meta[resolvedDate]) ? eeTiles.mosaic_meta[resolvedDate] : null;
        var tideStr = meta ? (' @ ' + (meta.tide_ft >= 0 ? '+' : '') + meta.tide_ft.toFixed(2) + ' ft NAVD88') : '';
        bannerTitle.textContent = 'Wetland Habitat Mosaic (' + resolvedDate + tideStr + ' — DEM + MSAVI)';
        var targetStatic = (eeTiles && eeTiles.mosaic_static && eeTiles.mosaic_static[resolvedDate]) || null;
        var targetUrl = (eeTiles && eeTiles.mosaic_dates && eeTiles.mosaic_dates[resolvedDate]) || (eeTiles && eeTiles.mosaic_epochs && eeTiles.mosaic_epochs[resolvedDate.slice(0, 4)]) || (eeTiles && eeTiles.mosaic_url);
        if (!mosaicTileLayer) {{
          mosaicTileLayer = createRasterOverlay(targetStatic, targetUrl, 0.88);
        }} else if (targetStatic && eeTiles && eeTiles.static_bounds) {{
          mosaicTileLayer.setUrl(targetStatic);
        }} else if (targetUrl) {{
          mosaicTileLayer.setUrl(targetUrl);
        }}
        if (mosaicTileLayer) {{
          map.addLayer(mosaicTileLayer);
        }} else {{
          map.addLayer(shallowLayer);
          map.addLayer(mudLowLayer);
        }}
        if (mosaicMudflatOverlayActive) {{
          if (meta && typeof meta.tide_ft === 'number') {{
            updateWaterLevel(meta.tide_ft, 'mosaic_sync');
          }}
          dynamicTiersLayer.setStyle(getFeatureStyle);
          map.addLayer(dynamicTiersLayer);
          dynamicTiersLayer.bringToFront();
        }}
        var barEl = document.getElementById('mosaicOverlayTestBar');
        if (barEl) barEl.style.display = mosaicMudflatOverlayActive ? 'flex' : 'none';
        if (v3Card) v3Card.style.display = 'none';
        if (v2Card) {{
          v2Card.style.display = 'block';
          v2Card.scrollIntoView({{ behavior: 'smooth', block: 'nearest' }});
        }}
      }} else if (viewId === 'lidar') {{
        bannerIcon.textContent = '🏔️';
        bannerTitle.textContent = 'NOAA 1-ft Bare-Earth Topo-Bathy DEM & Hillshade';
        if (demTileLayer) map.addLayer(demTileLayer);
        if (hillshadeTileLayer) map.addLayer(hillshadeTileLayer);
        map.addLayer(noaaGridLayer);
        if (v2Card) v2Card.style.display = 'none';
        if (v3Card) {{
          v3Card.style.display = 'block';
          v3Card.scrollIntoView({{ behavior: 'smooth', block: 'nearest' }});
        }}
      }}

      updateDynamicLegend();
    }}

    function formatMosaicTideStage(tideFt) {{
      if (tideFt < 2.5) return 'Extreme Low Tide';
      if (tideFt < 3.5) return 'Low Ebb';
      if (tideFt < 4.5) return 'Intermediate Tide';
      if (tideFt < 5.5) return 'Mid-High Tide';
      return 'High Flood Tide';
    }}

    function getActiveMosaicMeta() {{
      var activeVal = document.getElementById('selectMosaicYear') ? document.getElementById('selectMosaicYear').value : '2025-10-20';
      var resolvedDate = resolveMosaicDate(activeVal);
      return (eeTiles && eeTiles.mosaic_meta && eeTiles.mosaic_meta[resolvedDate]) ? eeTiles.mosaic_meta[resolvedDate] : null;
    }}

    function applyMosaicOverlayOffset(offsetFt) {{
      var meta = getActiveMosaicMeta();
      if (!meta || typeof meta.tide_ft !== 'number') return;
      var targetWl = Math.max(1.5, Math.min(6.5, meta.tide_ft + offsetFt));
      updateWaterLevel(targetWl, 'mosaic_sync');
    }}

    function toggleMosaicMudflatOverlay(checked) {{
      mosaicMudflatOverlayActive = !!checked;
      var barEl = document.getElementById('mosaicOverlayTestBar');
      if (barEl) barEl.style.display = mosaicMudflatOverlayActive ? 'flex' : 'none';
      if (currentCuratedView === 'mosaic') {{
        if (mosaicMudflatOverlayActive) {{
          var meta = getActiveMosaicMeta();
          if (meta && typeof meta.tide_ft === 'number') {{
            updateWaterLevel(meta.tide_ft, 'mosaic_sync');
          }}
          dynamicTiersLayer.setStyle(getFeatureStyle);
          if (!map.hasLayer(dynamicTiersLayer)) map.addLayer(dynamicTiersLayer);
          dynamicTiersLayer.bringToFront();
        }} else {{
          if (map.hasLayer(dynamicTiersLayer)) map.removeLayer(dynamicTiersLayer);
        }}
        updateDynamicLegend();
      }}
    }}

    function toggleColorMode() {{
      colorByTiersMode = !colorByTiersMode;
      dynamicTiersLayer.setStyle(getFeatureStyle);
      updateDynamicLegend();
    }}

    // -------------------------------------------------------------
    // DYNAMIC CONTEXT-AWARE MAP LEGEND (EXPLICIT COLOR EXPLANATIONS)
    // -------------------------------------------------------------
    function updateDynamicLegend() {{
      var legend = document.getElementById('dynamicLegend');
      var exposedAcres = getMudflatAcresAtWaterLevel(currentWaterLevel);
      var submergedAcres = Math.max(0, 1650.0 - exposedAcres);

      if (currentCuratedView === 'simulator') {{
        var stormRow = '';
        if (stormFootprintActive) {{
          var stormLost = Math.max(0, getMudflatAcresAtWaterLevel(currentAstroTide) - exposedAcres);
          stormRow = '<div class=\"legend-item\" style=\"background:#fdf2f8; padding:3px 5px; border-radius:4px; margin-top:4px;\">' +
                     '<div class=\"legend-swatch-box\"><span class=\"legend-swatch\" style=\"background:#ec4899; border-color:#be185d;\"></span><strong>🌸 Storm Surge Drowned Zone</strong></div>' +
                     '<span class=\"legend-status-badge\" style=\"background:#fbcfe8; color:#be185d;\">-' + stormLost.toFixed(1) + ' ac</span>' +
                     '</div>';
        }}

        // Detailed Tier Items with explicit vibrant colors, thresholds, and live status
        var tierDescriptions = [
          {{ name: 'Tier 1 (&lt; 3.2 ft)', thresh: 3.2, color: '#facc15', sub: 'Low Mudflat Shelf' }},
          {{ name: 'Tier 2 (3.2–3.8 ft)', thresh: 3.8, color: '#f59e0b', sub: 'Major Salt Pond Plain' }},
          {{ name: 'Tier 3 (3.8–4.4 ft)', thresh: 4.4, color: '#d97706', sub: 'Intermediate Bench' }},
          {{ name: 'Tier 4 (4.4–5.0 ft)', thresh: 5.0, color: '#ea580c', sub: 'Channel Bank Margin' }},
          {{ name: 'Tier 5 (5.0–5.6 ft)', thresh: 5.6, color: '#c2410c', sub: 'High Marsh Fringe' }},
          {{ name: 'Tier 6 (&ge; 5.6 ft)', thresh: 6.5, color: '#7c2d12', sub: 'High Crest Ecotone' }}
        ];

        var tierRowsHtml = tierDescriptions.map(function(td) {{
          var isExp = currentWaterLevel < td.thresh;
          var badge = isExp
            ? '<span class=\"legend-status-badge status-exp\">EXPOSED</span>'
            : '<span class=\"legend-status-badge status-sub\">SUBMERGED</span>';
          return '<div class=\"legend-item\">' +
                   '<div class=\"legend-swatch-box\">' +
                     '<span class=\"legend-swatch\" style=\"background:' + td.color + ';\"></span>' +
                     '<span><strong>' + td.name + '</strong> <span style=\"color:#64748b; font-size:9.5px;\">(' + td.sub + ')</span></span>' +
                   '</div>' +
                   badge +
                 '</div>';
        }}).join('');

        legend.innerHTML =
          '<div class=\"legend-header\">' +
            '<div>' +
              '<span>🌊 Dynamic Inundation (NAVD88)</span>' +
              '<div style=\"font-size:9.5px; color:#64748b; font-weight:normal;\">Bare-Earth LiDAR Hypsometric Tiers</div>' +
            '</div>' +
            '<span style=\"color:#0284c7; font-weight:800; font-size:13px;\">+' + currentWaterLevel.toFixed(2) + ' ft</span>' +
          '</div>' +

          '<div style=\"display:flex; justify-content:space-between; align-items:center; margin-bottom:8px; padding-bottom:5px; border-bottom:1px solid #f1f5f9;\">' +
            '<span>Exposed Mudflat: <strong>' + exposedAcres.toFixed(1) + ' ac</strong></span>' +
            '<button onclick=\"toggleColorMode()\" style=\"font-size:9px; font-weight:600; padding:2px 6px; border-radius:4px; border:1px solid #cbd5e1; background:#f8fafc; cursor:pointer;\">' +
              (colorByTiersMode ? 'Palette: Elevation Tiers' : 'Palette: Uniform Amber') +
            '</button>' +
          '</div>' +

          '<div style=\"margin-bottom:6px;\">' + tierRowsHtml + '</div>' +

          '<div class=\"legend-item\" style=\"margin-top:4px;\">' +
            '<div class=\"legend-swatch-box\"><span class=\"legend-swatch\" style=\"background:#0284c7;\"></span><span>Submerged Intertidal Extent</span></div>' +
            '<span class=\"legend-acre-badge\" style=\"color:#0284c7;\">' + submergedAcres.toFixed(1) + ' ac</span>' +
          '</div>' +

          stormRow +

          '<div class=\"legend-item\" style=\"margin-top:6px; border-top:1px solid #f1f5f9; padding-top:5px;\">' +
            '<div class=\"legend-swatch-box\"><span class=\"legend-swatch\" style=\"background:transparent; border:1.5px dashed #0284c7;\"></span><span><strong>Napa–Sonoma Marshes Wildlife Area Boundary</strong></span></div>' +
            '<span style=\"color:#64748b; font-size:10px;\">100 km&sup2;</span>' +
          '</div>' +

          '<div style=\"font-size:9px; color:#64748b; margin-top:5px; line-height:1.35;\">' +
            'Native 20m vectors (Decision 01) | Slicing at 0.1 ft step honors bare-earth LiDAR RMSE<sub>z</sub> &le; 0.16 ft' +
          '</div>';

      }} else if (currentCuratedView === 'mosaic') {{
        var rawSel = document.getElementById('selectMosaicYear') ? document.getElementById('selectMosaicYear').value : '2025-10-20';
        var activeDate = resolveMosaicDate(rawSel);
        var meta = (eeTiles && eeTiles.mosaic_meta && eeTiles.mosaic_meta[activeDate]) ? eeTiles.mosaic_meta[activeDate] : null;
        var stageStr = meta ? (' (' + formatMosaicTideStage(meta.tide_ft) + ')') : '';
        var curStat = meta ? {{
          marsh: meta.stats.Marsh.toFixed(1) + ' ac',
          mud: meta.stats.Mudflat.toFixed(1) + ' ac',
          pannes: meta.stats.Pannes.toFixed(1) + ' ac',
          sloughs: meta.stats.Subtidal.toFixed(1) + ' ac',
          levees: meta.stats.Levees.toFixed(1) + ' ac',
          tide: (meta.tide_ft >= 0 ? '+' : '') + meta.tide_ft.toFixed(2) + ' ft NAVD88',
          date: meta.date
        }} : {{ marsh: '--', mud: '--', pannes: '--', sloughs: '--', levees: '--', tide: '--', date: activeDate }};
        var overlayLegendHtml = '';
        if (mosaicMudflatOverlayActive) {{
          overlayLegendHtml =
            '<div class=\"legend-item\" style=\"background:#fffbeb; padding:4px 6px; border-radius:4px; border:1px solid #fcd34d; margin-top:5px;\">' +
              '<div class=\"legend-swatch-box\"><span class=\"legend-swatch\" style=\"background:rgba(245,158,11,0.35); border:1.5px solid #fef08a;\"></span><span><strong>Mudflat Tiers Overlay</strong> (+' + currentWaterLevel.toFixed(2) + ' ft)</span></div>' +
              '<span class=\"legend-acre-badge\" style=\"color:#b45309; font-weight:700;\">' + exposedAcres.toFixed(1) + ' ac</span>' +
            '</div>';
        }}
        legend.innerHTML =
          '<div class=\"legend-header\">' +
            '<div>' +
              '<span>🌿 Wetland Habitat Classes</span>' +
              '<div style=\"font-size:9.5px; color:#1d4ed8; font-weight:700;\">Acquisition Tide: ' + curStat.tide + stageStr + '</div>' +
            '</div>' +
            '<span style=\"font-size:10px; background:#dcfce7; color:#166534; padding:1px 6px; border-radius:3px; font-weight:700;\">' + curStat.date + '</span>' +
          '</div>' +
          '<div class=\"legend-item\">' +
            '<div class=\"legend-swatch-box\"><span class=\"legend-swatch\" style=\"background:#15803d;\"></span><span><strong>Emergent Marsh &amp; Vegetated Berms</strong> (MSAVI &ge; 0.18 OR DEM &ge; 5.0 ft &amp; MSAVI &ge; 0.08)</span></div>' +
            '<span class=\"legend-acre-badge\" style=\"color:#15803d; font-weight:700;\">' + curStat.marsh + '</span>' +
          '</div>' +
          '<div class=\"legend-item\">' +
            '<div class=\"legend-swatch-box\"><span class=\"legend-swatch\" style=\"background:#d97706;\"></span><span><strong>Intertidal Mudflat &amp; Pond Floors</strong> (DEM 2.0–5.0 ft, -0.25 &lt; MNDWI &le; 0.0)</span></div>' +
            '<span class=\"legend-acre-badge\" style=\"color:#d97706; font-weight:700;\">' + curStat.mud + '</span>' +
          '</div>' +
          '<div class=\"legend-item\">' +
            '<div class=\"legend-swatch-box\"><span class=\"legend-swatch\" style=\"background:#06b6d4;\"></span><span><strong>Shallow Pannes &amp; Wet Beds</strong> (-0.04 &lt; MNDWI &le; 0.05, DEM &lt; 5.0 ft)</span></div>' +
            '<span class=\"legend-acre-badge\" style=\"color:#0891b2; font-weight:700;\">' + curStat.pannes + '</span>' +
          '</div>' +
          '<div class=\"legend-item\">' +
            '<div class=\"legend-swatch-box\"><span class=\"legend-swatch\" style=\"background:#1d4ed8;\"></span><span><strong>Subtidal &amp; Flooded Channels</strong> (MNDWI &gt; 0 &amp; DEM &lt; 4.5 ft)</span></div>' +
            '<span class=\"legend-acre-badge\" style=\"color:#1d4ed8; font-weight:700;\">' + curStat.sloughs + '</span>' +
          '</div>' +
          '<div class=\"legend-item\">' +
            '<div class=\"legend-swatch-box\"><span class=\"legend-swatch\" style=\"background:#64748b;\"></span><span><strong>Bare Levee Crests / Roads</strong> (DEM &gt; 7.0 ft &amp; MSAVI &lt; 0.08)</span></div>' +
            '<span class=\"legend-acre-badge\" style=\"color:#64748b; font-weight:700;\">' + curStat.levees + '</span>' +
          '</div>' +
          overlayLegendHtml +
          '<div class=\"legend-item\" style=\"margin-top:6px; border-top:1px solid #f1f5f9; padding-top:5px;\">' +
            '<div class=\"legend-swatch-box\"><span class=\"legend-swatch\" style=\"background:transparent; border:1.5px dashed #0284c7;\"></span><span><strong>Napa–Sonoma Marshes Wildlife Area Boundary</strong></span></div>' +
            '<span style=\"color:#64748b; font-size:10px;\">100 km&sup2;</span>' +
          '</div>' +
          '<div style=\"font-size:9px; color:#64748b; margin-top:5px; line-height:1.35;\">' +
            'GEE 20m pixel sums | Overpass: ' + curStat.date + ' @ ' + curStat.tide + stageStr + ' | 3DEP LiDAR + Sentinel-2' +
          '</div>';

      }} else if (currentCuratedView === 'lidar') {{
        legend.innerHTML =
          '<div class=\"legend-header\">' +
            '<span>🏔️ Topo-Bathy DEM & Hillshade</span>' +
            '<span style=\"color:#0f172a;\">1-ft LiDAR</span>' +
          '</div>' +
          '<div style=\"margin:6px 0;\">' +
            '<div style=\"height:12px; width:100%; border-radius:3px; background:linear-gradient(to right, #08306b, #4292c6, #fef3c7, #d97706, #15803d, #64748b);\"></div>' +
            '<div style=\"display:flex; justify-content:space-between; font-size:9px; color:#64748b; margin-top:2px;\">' +
              '<span>-3 ft (Sloughs)</span><span>+2 ft</span><span>+3.5 ft (Mud)</span><span>+6 ft (Marsh)</span><span>+10 ft (Levees)</span>' +
            '</div>' +
          '</div>' +
          '<div class=\"legend-item\">' +
            '<div class=\"legend-swatch-box\"><span class=\"legend-swatch\" style=\"background:#cbd5e1; border:1px solid #94a3b8;\"></span><span>Multidirectional Shaded Relief</span></div>' +
            '<span style=\"font-size:10px; color:#64748b;\">315&deg; / 45&deg; Alt</span>' +
          '</div>' +
          '<div class=\"legend-item\">' +
            '<div class=\"legend-swatch-box\"><span class=\"legend-swatch\" style=\"background:rgba(250,204,21,0.2); border:1px dashed #ca8a04;\"></span><span>NOAA Bare-Earth Tile Grid (599 tiles)</span></div>' +
            '<span style=\"font-size:10px; color:#64748b;\">1.0 ft Cell</span>' +
          '</div>' +
          '<div class=\"legend-item\" style=\"margin-top:6px; border-top:1px solid #f1f5f9; padding-top:5px;\">' +
            '<div class=\"legend-swatch-box\"><span class=\"legend-swatch\" style=\"background:transparent; border:1.5px dashed #0284c7;\"></span><span><strong>Napa–Sonoma Marshes Wildlife Area Boundary</strong></span></div>' +
            '<span style=\"color:#64748b; font-size:10px;\">100 km&sup2;</span>' +
          '</div>';
      }}
    }}

    // -------------------------------------------------------------
    // WATER LEVEL, PANEL 2 SYNC & GEOMORPHIC SLICING LOGIC
    // -------------------------------------------------------------
    function updatePanel2Telemetry(newWl, source, rec) {{
      var astro = rec ? rec.astro_tide : currentAstroTide;
      var richWl, pcWl, richLabel, pcLabel, ntrVal, ntrLabel, obsLabel;

      if (source === 'manual_slider') {{
        var delta = rec ? (newWl - rec.total_tide) : 0;
        richWl = rec ? (rec.rich_wl + delta) : newWl;
        pcWl = rec ? (rec.pc_wl + delta) : newWl;
        ntrVal = newWl - astro - currentSlrOffset;
        richLabel = 'NAVD88 (Manual Slice)';
        pcLabel = 'NAVD88 (Manual Slice)';
        ntrLabel = 'Manual Offset';
        obsLabel = 'Manual Slice';
      }} else {{
        richWl = rec ? rec.rich_wl : newWl;
        pcWl = rec ? rec.pc_wl : newWl;
        ntrVal = rec ? rec.ntr : currentNtrOffset;
        if (rec && rec.source === 'noaa_obs') {{
          var qcTag = (rec.qc === 'v') ? 'NOAA Verified' : 'NOAA Prelim';
          richLabel = 'NAVD88 (' + qcTag + ')';
          pcLabel = 'NAVD88 (' + qcTag + ')';
          ntrLabel = 'Observed (Obs - Pred)';
          obsLabel = currentSlrOffset > 0 ? 'Obs + SLR' : 'NOAA Observed';
        }} else if (rec && rec.source === 'noaa_pred') {{
          richLabel = 'NAVD88 (NOAA Forecast)';
          pcLabel = 'NAVD88 (NOAA Forecast)';
          ntrLabel = ntrUserOverride ? 'User Scenario NTR' : 'Persisted Live NTR';
          obsLabel = 'Forecast + NTR' + (currentSlrOffset > 0 ? ' + SLR' : '');
        }} else {{
          richLabel = 'NAVD88 (Harmonic Est.)';
          pcLabel = 'NAVD88 (Harmonic Est.)';
          ntrLabel = 'Scenario NTR';
          obsLabel = 'Harmonic + NTR' + (currentSlrOffset > 0 ? ' + SLR' : '');
        }}
      }}

      var headOffset = pcWl - richWl;
      var mllw = newWl + 3.12;
      var astroAcres = getMudflatAcresAtWaterLevel(astro);
      var totalAcres = getMudflatAcresAtWaterLevel(newWl);
      var stormPenalty = Math.max(0, astroAcres - totalAcres);

      var fmt = function(v) {{ return (v >= 0 ? '+' : '') + v.toFixed(2) + ' ft'; }};

      document.getElementById('badgePanel2Time').textContent = selectedTargetDate + (rec ? (' ' + rec.dt_label) : '');
      document.getElementById('valRichmondGauge').textContent = fmt(richWl);
      document.getElementById('lblRichmondSource').textContent = richLabel;
      document.getElementById('valPortChicagoGauge').textContent = fmt(pcWl);
      document.getElementById('lblPortChicagoSource').textContent = pcLabel;
      document.getElementById('valNapaCalculated').textContent = fmt(newWl);
      document.getElementById('valHeadOffset').textContent = fmt(headOffset);
      document.getElementById('valMllwCalc').textContent = fmt(mllw);

      document.getElementById('valAstroTide').textContent = fmt(astro);
      document.getElementById('valNtrOffset').textContent = fmt(ntrVal);
      document.getElementById('lblNtrSource').textContent = ntrLabel + (currentSlrOffset > 0 ? (' (+' + currentSlrOffset.toFixed(1) + ' ft SLR)') : '');
      document.getElementById('valObsTide').textContent = fmt(newWl);
      document.getElementById('lblObsSource').textContent = obsLabel;
      document.getElementById('valStormPenaltyAcres').textContent = stormPenalty.toFixed(1) + ' Acres';

      var descEl = document.getElementById('stormPenaltyDesc');
      if (stormPenalty > 0.05) {{
        descEl.textContent =
          'At ' + selectedTargetDate + ' ' + (rec ? rec.dt_label : '') +
          ', total water level (' + fmt(newWl) + ') vs. astronomical tide (' + fmt(astro) +
          ') drowns ' + stormPenalty.toFixed(1) + ' additional acres of intertidal mudflat.';
      }} else if (newWl < astro - 0.01) {{
        var extraExp = Math.max(0, totalAcres - astroAcres);
        descEl.textContent =
          'Negative surge / high atmospheric pressure (' + (newWl - astro).toFixed(2) +
          ' ft) exposes ' + extraExp.toFixed(1) + ' extra acres beyond astronomical prediction.';
      }} else {{
        descEl.textContent = 'No net storm-driven drowning at this step (total water level matches astronomical prediction).';
      }}
    }}

    function updateWaterLevel(newWl, source) {{
      newWl = Math.round(parseFloat(newWl) * 100) / 100;
      currentWaterLevel = newWl;

      // Update Slider value displays
      document.getElementById('sandboxSlider').value = Math.min(6.5, Math.max(1.5, newWl));
      document.getElementById('sandboxSliderVal').textContent = (newWl >= 0 ? '+' : '') + newWl.toFixed(2) + ' ft';

      var acres = getMudflatAcresAtWaterLevel(newWl);
      var submerged = Math.max(0, 1650.0 - acres);

      document.getElementById('sandboxMudflatAcres').textContent = acres.toFixed(1) + ' ac';
      document.getElementById('sandboxMudflatKm2').textContent = (acres * 0.00404686).toFixed(2) + ' km\u00B2';
      document.getElementById('sandboxSubmergedAcres').textContent = submerged.toFixed(1) + ' ac';

      // Update Geomorphic Bench Description (Decision 03)
      var benchTitle = '';
      var benchSub = '';
      if (newWl <= 2.8) {{
        benchTitle = 'Outer San Pablo Bay Delta Bench Exposed';
        benchSub = 'Extensive intertidal delta terraces emerge at river mouths (+2.7 to +2.9 ft NAVD88).';
      }} else if (newWl <= 3.2) {{
        benchTitle = 'Incised Slough Channel Banks';
        benchSub = 'Steep cut banks along Napa River and Dutchman Slough (~68 ac / 0.2 ft drop).';
      }} else if (newWl <= 3.6) {{
        benchTitle = 'Major Restored Pond Sediment Plain (Ponds 1, 2, 2A, 3)';
        benchSub = 'Vast flat depositional shelf: 455.9 acres emerge across this single 0.2 ft drop!';
      }} else if (newWl <= 4.2) {{
        benchTitle = 'Intermediate Channel Flats';
        benchSub = 'Secondary mud ribbons fringing tidal slough drainage networks.';
      }} else if (newWl <= 5.2) {{
        benchTitle = 'High Marsh Ecotone';
        benchSub = 'Transition zone into dense pickleweed (Salicornia pacifica) marsh plain.';
      }} else {{
        benchTitle = 'Spring High Inundation (Subtidal Flooding)';
        benchSub = 'Over 98% of mudflat habitat is fully inundated beneath high tides.';
      }}
      document.getElementById('geomorphicBenchText').textContent = benchTitle;
      document.getElementById('geomorphicBenchSub').textContent = benchSub;

      // Synchronize Panel 2 Telemetry & Storm-Drowned Intertidal Zone
      var activeRec = currentDayCurve[activeScrubIndex] || null;
      updatePanel2Telemetry(newWl, source || 'time_scrub', activeRec);

      // Restyle Map Layer
      dynamicTiersLayer.setStyle(getFeatureStyle);

      // Update Dynamic Legend
      updateDynamicLegend();
    }}

    function onManualElevationSliderChange(val) {{
      updateWaterLevel(val, 'manual_slider');
    }}

    function toggleStormFootprintHighlight() {{
      stormFootprintActive = !stormFootprintActive;
      var btn = document.getElementById('btnHighlightStorm');
      if (stormFootprintActive) {{
        btn.textContent = '❌ Disable Storm Highlight';
        btn.style.background = '#be185d';
        if (currentCuratedView !== 'simulator') switchCuratedView('simulator');
      }} else {{
        btn.textContent = '🌸 Toggle Storm Anomaly Footprint on Map';
        btn.style.background = '#ec4899';
      }}
      dynamicTiersLayer.setStyle(getFeatureStyle);
      updateDynamicLegend();
    }}

    // -------------------------------------------------------------
    // DAILY LOW-TIDE MUDFLAT EXPOSURE WINDOW CALLOUT
    // -------------------------------------------------------------
    function updateExposureWindowSummary() {{
      if (!currentDayCurve || currentDayCurve.length === 0) return;

      var maxRec = currentDayCurve[0];
      var maxIdx = 0;
      var windowCount = 0;

      for (var i = 0; i < currentDayCurve.length; i++) {{
        var d = currentDayCurve[i];
        if (d.mudflat_acres > maxRec.mudflat_acres ||
            (d.mudflat_acres === maxRec.mudflat_acres && d.total_tide < maxRec.total_tide)) {{
          maxRec = d;
          maxIdx = i;
        }}
        if (d.total_tide <= 3.8) {{
          windowCount++;
        }}
      }}

      peakExposureIndex = maxIdx;
      var hoursPerStep = 24.0 / currentDayCurve.length;
      var windowHours = windowCount * hoursPerStep;

      document.getElementById('windowPeakAcres').textContent = maxRec.mudflat_acres.toFixed(1) + ' ac';
      document.getElementById('windowPeakTime').textContent =
        '@ ' + maxRec.dt_label + ' (' + (maxRec.total_tide >= 0 ? '+' : '') + maxRec.total_tide.toFixed(2) + ' ft)';
      document.getElementById('windowDurationHrs').textContent = windowHours.toFixed(1) + ' hrs / 24h';
    }}

    function jumpToPeakExposure() {{
      var slider = document.getElementById('timeScrubSlider');
      if (slider) slider.value = peakExposureIndex;
      onTimeScrubChange(peakExposureIndex);
    }}

    // -------------------------------------------------------------
    // SCENARIO ENGINE: DATE PICKER & TIME SCRUBBING
    // -------------------------------------------------------------
    function onTargetDateChange(dateStr) {{
      if (!dateStr) return;
      selectedTargetDate = dateStr;
      document.getElementById('badgeTargetDate').textContent = dateStr;

      recalculateDayCurve();
    }}

    function setPresetDate(dateStr, btn) {{
      document.getElementById('scenarioDatePicker').value = dateStr;
      document.querySelectorAll('.preset-pill-group .preset-pill').forEach(function(b) {{ b.classList.remove('active'); }});
      if (btn) btn.classList.add('active');
      onTargetDateChange(dateStr);
    }}

    function onNtrSliderChange(val) {{
      ntrUserOverride = true;
      currentNtrOffset = parseFloat(val);
      document.getElementById('ntrSliderVal').textContent = (currentNtrOffset >= 0 ? '+' : '') + currentNtrOffset.toFixed(2) + ' ft';
      var resetBtn = document.getElementById('btnResetLiveNtr');
      if (resetBtn && noaaTelemetry && noaaTelemetry.live_ntr !== null) {{
        resetBtn.style.display = 'inline-block';
      }}
      recalculateDayCurve();
    }}

    function resetToLiveNtr() {{
      if (!noaaTelemetry || noaaTelemetry.live_ntr === null) return;
      ntrUserOverride = false;
      currentNtrOffset = Math.round(noaaTelemetry.live_ntr * 100) / 100;
      document.getElementById('ntrSlider').value = currentNtrOffset;
      document.getElementById('ntrSliderVal').textContent = (currentNtrOffset >= 0 ? '+' : '') + currentNtrOffset.toFixed(2) + ' ft';
      var resetBtn = document.getElementById('btnResetLiveNtr');
      if (resetBtn) resetBtn.style.display = 'none';
      recalculateDayCurve();
    }}

    function setSlrOffset(slrVal, btn) {{
      currentSlrOffset = parseFloat(slrVal);
      document.querySelectorAll('#panel1 .preset-pill').forEach(function(b) {{
        if (b.id.startsWith('slrBtn')) b.classList.remove('active');
      }});
      if (btn) btn.classList.add('active');

      recalculateDayCurve();
    }}

    function onTimeScrubChange(idx) {{
      activeScrubIndex = Math.min(Math.max(0, parseInt(idx, 10) || 0), Math.max(0, currentDayCurve.length - 1));
      var rec = currentDayCurve[activeScrubIndex];
      if (rec) {{
        currentAstroTide = rec.astro_tide;
        document.getElementById('timeSliderVal').textContent = rec.dt_label;
        document.getElementById('scrubHourDisplay').textContent = rec.dt_label;
        document.getElementById('scrubTideDisplay').textContent = (rec.total_tide >= 0 ? '+' : '') + rec.total_tide.toFixed(2) + ' ft';
        document.getElementById('scrubMudflatDisplay').textContent = rec.mudflat_acres.toFixed(1) + ' ac';

        var srcBadge = document.getElementById('scrubSourceBadge');
        if (srcBadge) {{
          if (rec.source === 'noaa_obs') {{
            srcBadge.textContent = rec.qc === 'v' ? 'NOAA Verified Obs' : 'NOAA Prelim Obs';
            srcBadge.style.background = '#dcfce7';
            srcBadge.style.color = '#166534';
          }} else if (rec.source === 'noaa_pred') {{
            srcBadge.textContent = 'NOAA 48h Forecast';
            srcBadge.style.background = '#e0f2fe';
            srcBadge.style.color = '#0369a1';
          }} else {{
            srcBadge.textContent = 'Harmonic Fallback';
            srcBadge.style.background = '#f1f5f9';
            srcBadge.style.color = '#475569';
          }}
        }}

        if (typeof dayTideChart !== 'undefined' && dayTideChart) {{
          dayTideChart.update('none');
        }}

        // Update live water level on map, Panel 1, and Panel 2
        updateWaterLevel(rec.total_tide, 'time_scrub');
      }}
    }}

    function recalculateDayCurve() {{
      var noaaRecs = (noaaTelemetry && noaaTelemetry.by_date && noaaTelemetry.by_date[selectedTargetDate])
        ? noaaTelemetry.by_date[selectedTargetDate]
        : null;

      currentDayCurve = [];
      var modeBadge = document.getElementById('badgeNoaaMode');

      if (noaaRecs && noaaRecs.length > 0) {{
        for (var i = 0; i < noaaRecs.length; i++) {{
          var r = noaaRecs[i];
          var astro = r.np;
          var total, activeNtr, richWl, pcWl, src;
          var obsAvail = (r.no !== null && r.no !== undefined);

          if (obsAvail && !ntrUserOverride) {{
            total = r.no + currentSlrOffset;
            activeNtr = r.ntr;
            richWl = r.ro + currentSlrOffset;
            pcWl = r.po + currentSlrOffset;
            src = 'noaa_obs';
          }} else {{
            activeNtr = currentNtrOffset;
            total = astro + activeNtr + currentSlrOffset;
            richWl = r.rp + activeNtr + currentSlrOffset;
            pcWl = r.pp + activeNtr + currentSlrOffset;
            src = 'noaa_pred';
          }}
          var acres = getMudflatAcresAtWaterLevel(total);
          currentDayCurve.push({{
            idx: i,
            time_str: r.t,
            dt_label: r.t + ' UTC',
            astro_tide: Math.round(astro * 100) / 100,
            total_tide: Math.round(total * 100) / 100,
            mudflat_acres: Math.round(acres * 10) / 10,
            rich_wl: Math.round(richWl * 100) / 100,
            pc_wl: Math.round(pcWl * 100) / 100,
            rich_pred: r.rp,
            pc_pred: r.pp,
            ntr: Math.round(activeNtr * 100) / 100,
            qc: r.qc,
            source: src,
            obs_available: obsAvail
          }});
        }}
        if (modeBadge) {{
          modeBadge.textContent = 'NOAA 6-Min Live + 48h';
          modeBadge.style.background = '#dcfce7';
          modeBadge.style.color = '#166534';
        }}
      }} else {{
        var parts = selectedTargetDate.split('-');
        var y = parseInt(parts[0], 10);
        var m = parseInt(parts[1], 10) - 1;
        var d = parseInt(parts[2], 10);

        for (var idx = 0; idx < 240; idx++) {{
          var totalMin = idx * 6;
          var h = Math.floor(totalMin / 60);
          var min = totalMin % 60;
          var tStr = (h < 10 ? '0' : '') + h + ':' + (min < 10 ? '0' : '') + min;
          var dt = new Date(Date.UTC(y, m, d, h, min, 0));
          var astroH = calculateAstroTide(dt);
          var totalH = astroH + currentNtrOffset + currentSlrOffset;
          var acresH = getMudflatAcresAtWaterLevel(totalH);
          currentDayCurve.push({{
            idx: idx,
            time_str: tStr,
            dt_label: tStr + ' UTC',
            astro_tide: astroH,
            total_tide: Math.round(totalH * 100) / 100,
            mudflat_acres: Math.round(acresH * 10) / 10,
            rich_wl: Math.round(totalH * 100) / 100,
            pc_wl: Math.round(totalH * 100) / 100,
            rich_pred: astroH,
            pc_pred: astroH,
            ntr: Math.round(currentNtrOffset * 100) / 100,
            qc: null,
            source: 'harmonic',
            obs_available: false
          }});
        }}
        if (modeBadge) {{
          modeBadge.textContent = 'Harmonic Model Fallback';
          modeBadge.style.background = '#fef3c7';
          modeBadge.style.color = '#92400e';
        }}
      }}

      var slider = document.getElementById('timeScrubSlider');
      if (slider) {{
        slider.max = Math.max(0, currentDayCurve.length - 1);
        activeScrubIndex = Math.min(activeScrubIndex, currentDayCurve.length - 1);
        slider.value = activeScrubIndex;
      }}

      // Update Chart.js datasets
      dayTideChart.data.labels = currentDayCurve.map(function(d) {{ return d.time_str; }});
      dayTideChart.data.datasets[0].data = currentDayCurve.map(function(d) {{ return d.total_tide; }});
      dayTideChart.data.datasets[1].data = currentDayCurve.map(function(d) {{ return d.astro_tide; }});
      dayTideChart.data.datasets[2].data = currentDayCurve.map(function(d) {{ return d.mudflat_acres; }});
      dayTideChart.update();

      updateExposureWindowSummary();
      onTimeScrubChange(activeScrubIndex);
    }}

    // -------------------------------------------------------------
    // SIDEBAR TAB NAVIGATION
    // -------------------------------------------------------------
    function switchSidebarPanel(panelNum) {{
      document.querySelectorAll('.panel-pane').forEach(function(p) {{ p.classList.remove('active'); }});
      document.querySelectorAll('.tab-btn').forEach(function(b) {{ b.classList.remove('active'); }});
      document.getElementById('panel' + panelNum).classList.add('active');
      document.getElementById('tabBtn' + panelNum).classList.add('active');
    }}

    // -------------------------------------------------------------
    // WETLAND HABITAT MOSAIC DATE & EPOCH SWITCHER (VIEW 2)
    // -------------------------------------------------------------
    var epochDefaultDate = {{
      '2025': '2025-10-20',
      '2022': '2022-09-06',
      '2019': '2019-09-12',
      '2016': '2016-06-24'
    }};

    function resolveMosaicDate(val) {{
      if (epochDefaultDate[val]) return epochDefaultDate[val];
      if (eeTiles && eeTiles.mosaic_dates && eeTiles.mosaic_dates[val]) return val;
      return '2025-10-20';
    }}

    function onMosaicDatePick(pickedDate) {{
      if (!pickedDate || !eeTiles || !eeTiles.mosaic_dates) return;
      var availableDates = Object.keys(eeTiles.mosaic_dates);
      if (availableDates.length === 0) return;

      var pickedMs = new Date(pickedDate + 'T00:00:00Z').getTime();
      var bestDate = availableDates[0];
      var bestDiff = Infinity;
      availableDates.forEach(function(d) {{
        var diff = Math.abs(new Date(d + 'T00:00:00Z').getTime() - pickedMs);
        if (diff < bestDiff) {{
          bestDiff = diff;
          bestDate = d;
        }}
      }});
      onMosaicYearChange(bestDate);
    }}

    function onMosaicYearChange(yearOrDate) {{
      var dateKey = resolveMosaicDate(yearOrDate);
      var targetStatic = (eeTiles && eeTiles.mosaic_static && eeTiles.mosaic_static[dateKey]) || null;
      var targetUrl = (eeTiles && eeTiles.mosaic_dates && eeTiles.mosaic_dates[dateKey])
        || (eeTiles && eeTiles.mosaic_epochs && eeTiles.mosaic_epochs[yearOrDate]);
      var chosenSrc = targetStatic || targetUrl;
      if (!chosenSrc) {{
        console.warn('No mosaic source found for date:', yearOrDate);
        return;
      }}
      if (mosaicTileLayer) {{
        mosaicTileLayer.setUrl(chosenSrc);
      }} else {{
        mosaicTileLayer = createRasterOverlay(targetStatic, targetUrl, 0.88);
        if (mosaicTileLayer && currentCuratedView === 'mosaic') {{
          map.addLayer(mosaicTileLayer);
        }}
      }}

      // Sync dropdown & date picker
      var sel = document.getElementById('selectMosaicYear');
      if (sel && sel.value !== dateKey) sel.value = dateKey;
      var dp = document.getElementById('mosaicDatePicker');
      if (dp && dp.value !== dateKey) dp.value = dateKey;

      // Sync quick year pills
      ['2025', '2022', '2019', '2016'].forEach(function(y) {{
        var p = document.getElementById('pillMosaic' + y);
        if (p) p.classList.toggle('active', dateKey.slice(0, 4) === y);
      }});

      var meta = (eeTiles && eeTiles.mosaic_meta && eeTiles.mosaic_meta[dateKey]) ? eeTiles.mosaic_meta[dateKey] : null;
      var badge = document.getElementById('activeMosaicEpochBadge');
      if (badge) badge.textContent = dateKey;

      var tideValEl = document.getElementById('mosaicAcquisitionTideVal');
      var tideTxt = meta ? ((meta.tide_ft >= 0 ? '+' : '') + meta.tide_ft.toFixed(2) + ' ft NAVD88') : '-- ft NAVD88';
      var stageTxt = meta ? formatMosaicTideStage(meta.tide_ft) : '';
      if (tideValEl) {{
        tideValEl.textContent = meta ? (tideTxt + ' (' + stageTxt + ')') : '-- ft NAVD88';
      }}

      var descEl = document.getElementById('mosaicEpochDescription');
      if (descEl) {{
        var labelTxt = meta ? meta.label : dateKey;
        var extraNote = '';
        if (dateKey === '2016-06-24') {{
          extraNote = ' Ponds 2A (1995), 3 (2002), 4–5 (2006), 910 (2008), WASH (2009), CRYS (2010), and CULL (2015) were already breached; Pond 6A was still diked until 2017, and Ponds 1, 1A, 2, 6, 7, 7A, 8 remain managed.';
        }} else if (dateKey === '2017-10-07') {{
          extraNote = ' Pond 6A breached in 2017; Ponds 1, 1A, 2, 6, 7, 7A, 8 remain managed.';
        }} else {{
          extraNote = ' Vegetated levees/berms and emergent marsh mapped jointly via DEM + MSAVI.';
        }}
        descEl.innerHTML = '<strong>' + dateKey + ' (' + tideTxt + '):</strong> ' + labelTxt + '.' + extraNote;
      }}

      // Update banner title & legend if in mosaic view
      if (currentCuratedView === 'mosaic') {{
        if (mosaicMudflatOverlayActive && meta && typeof meta.tide_ft === 'number') {{
          updateWaterLevel(meta.tide_ft, 'mosaic_sync');
        }}
        var bannerTitle = document.getElementById('bannerTitle');
        if (bannerTitle) {{
          bannerTitle.textContent = 'Wetland Habitat Mosaic (' + dateKey + ' @ ' + tideTxt + ' — DEM + MSAVI)';
        }}
        updateDynamicLegend();
      }}
    }}

    function setMosaicYearPreset(year) {{
      var dateKey = resolveMosaicDate(year);
      var sel = document.getElementById('selectMosaicYear');
      if (sel) {{
        sel.value = dateKey;
      }}
      onMosaicYearChange(dateKey);
    }}

    // -------------------------------------------------------------
    // CHART 1: 24-HOUR DYNAMIC TIDAL CURVE
    // -------------------------------------------------------------
    var ctxDay = document.getElementById('dayTideChart').getContext('2d');
    var dayTideChart = new Chart(ctxDay, {{
      type: 'line',
      data: {{
        labels: currentDayCurve.map(function(d) {{ return d.time_str; }}),
        datasets: [
          {{
            label: 'Total Water Level (NAVD88)',
            data: currentDayCurve.map(function(d) {{ return d.total_tide; }}),
            borderColor: '#0284c7',
            backgroundColor: 'transparent',
            borderWidth: 2.2,
            yAxisID: 'yTide',
            tension: 0.25,
            pointRadius: function(ctx) {{ return ctx.dataIndex === activeScrubIndex ? 5 : 0; }},
            pointBackgroundColor: '#0f172a',
            pointBorderColor: '#ffffff',
            pointBorderWidth: 1.5,
            pointHoverRadius: 5
          }},
          {{
            label: 'Astronomical Base',
            data: currentDayCurve.map(function(d) {{ return d.astro_tide; }}),
            borderColor: '#94a3b8',
            borderWidth: 1.5,
            borderDash: [4, 4],
            yAxisID: 'yTide',
            fill: false,
            pointRadius: 0
          }},
          {{
            label: 'Exposed Mudflat (Acres)',
            data: currentDayCurve.map(function(d) {{ return d.mudflat_acres; }}),
            borderColor: '#d97706',
            backgroundColor: 'rgba(217, 119, 6, 0.12)',
            fill: true,
            borderWidth: 1.8,
            yAxisID: 'yAcres',
            tension: 0.25,
            pointRadius: 0
          }}
        ]
      }},
      options: {{
        responsive: true,
        maintainAspectRatio: false,
        interaction: {{ mode: 'index', intersect: false }},
        plugins: {{ legend: {{ display: false }} }},
        scales: {{
          x: {{
            ticks: {{ maxTicksLimit: 9, font: {{ size: 9 }} }},
            grid: {{ display: false }}
          }},
          yTide: {{
            type: 'linear', position: 'left',
            title: {{ display: true, text: 'Tide (ft NAVD88)', font: {{ size: 9 }} }},
            min: 0.5, max: 8.5,
            ticks: {{ font: {{ size: 8.5 }} }}
          }},
          yAcres: {{
            type: 'linear', position: 'right',
            title: {{ display: true, text: 'Mudflat (Acres)', font: {{ size: 9 }} }},
            min: 0, max: 1700,
            grid: {{ drawOnChartArea: false }},
            ticks: {{ font: {{ size: 8.5 }} }}
          }}
        }}
      }}
    }});

    // Chart Click to Scrub
    document.getElementById('dayTideChart').onclick = function(evt) {{
      var points = dayTideChart.getElementsAtEventForMode(evt, 'index', {{ intersect: false }}, true);
      if (points.length) {{
        var idx = points[0].index;
        document.getElementById('timeScrubSlider').value = idx;
        onTimeScrubChange(idx);
      }}
    }};

    // -------------------------------------------------------------
    // PANEL 3: SCENES TABLE, CALIBRATION CURVE & EPOCH AUDIT
    // -------------------------------------------------------------
    var curveByDate = {{}};
    curveData.forEach(function(c) {{
      curveByDate[c.acquisition_date] = c;
    }});

    var tbody = document.querySelector('#trainingScenesTable tbody');
    scenesData.forEach(function(s) {{
      var tr = document.createElement('tr');
      var dateStr = s.acquisition_time_utc.substring(0, 10);
      var napaWl = parseFloat(s.water_level_napa_interpolated_ft || s.water_level_richmond_navd88_ft);
      var lidarAcres = getMudflatAcresAtWaterLevel(napaWl);
      var curveRec = curveByDate[dateStr];
      var isOutlier = (dateStr === '2025-08-11');

      var opticalCell = '<span style="color:#94a3b8;">&mdash; (' + parseFloat(s.cloud_cover_percentage).toFixed(0) + '% cloud)</span>';
      if (curveRec) {{
        var optAcres = parseFloat(curveRec.exposed_mudflat_acres);
        if (isOutlier) {{
          opticalCell = '<strong style="color:#b91c1c;">' + optAcres.toFixed(1) + ' ac</strong> <span style="background:#fee2e2;color:#b91c1c;font-size:8px;font-weight:700;padding:1px 4px;border-radius:3px;">OUTLIER</span>';
          tr.style.background = '#fef2f2';
        }} else {{
          opticalCell = '<span style="color:#be185d; font-weight:600;">' + optAcres.toFixed(1) + ' ac</span>';
        }}
      }}

      tr.innerHTML = '<td><strong>#' + s.tide_rank + '</strong></td>' +
                     '<td>' + dateStr + (isOutlier ? ' <span style="color:#b91c1c;font-size:8.5px;font-weight:700;">(Turbidity)</span>' : '') + '</td>' +
                     '<td><strong style="color:#0284c7;">+' + napaWl.toFixed(2) + ' ft</strong></td>' +
                     '<td>' + opticalCell + '</td>' +
                     '<td><strong>' + lidarAcres.toFixed(1) + ' ac</strong></td>';
      tbody.appendChild(tr);
    }});

    // Compute actual R^2 on curveData (all scenes vs excluding Aug 11 turbidity outlier)
    function computeR2(pts) {{
      if (!pts || pts.length < 2) return 0;
      var mx = pts.reduce(function(a, p) {{ return a + p.x; }}, 0) / pts.length;
      var my = pts.reduce(function(a, p) {{ return a + p.y; }}, 0) / pts.length;
      var num = 0, dx2 = 0, dy2 = 0;
      pts.forEach(function(p) {{
        var dx = p.x - mx;
        var dy = p.y - my;
        num += dx * dy;
        dx2 += dx * dx;
        dy2 += dy * dy;
      }});
      if (dx2 === 0 || dy2 === 0) return 0;
      var r = num / Math.sqrt(dx2 * dy2);
      return r * r;
    }}

    var calibLidarPoints = [];
    for (var wl = 1.5; wl <= 6.51; wl += 0.1) {{
      var wlClean = Math.round(wl * 10) / 10;
      calibLidarPoints.push({{
        x: wlClean,
        y: Math.round(getMudflatAcresAtWaterLevel(wlClean) * 10) / 10
      }});
    }}

    var calibScatterValid = [];
    var calibScatterOutlier = [];
    var allOpticalPts = [];
    curveData.forEach(function(d) {{
      var pt = {{
        x: parseFloat(d.water_level_napa_interpolated_ft),
        y: parseFloat(d.exposed_mudflat_acres),
        date: d.acquisition_date
      }};
      allOpticalPts.push(pt);
      if (d.acquisition_date === '2025-08-11') {{
        calibScatterOutlier.push(pt);
      }} else {{
        calibScatterValid.push(pt);
      }}
    }});

    var r2All = computeR2(allOpticalPts);
    var r2Clean = computeR2(calibScatterValid);
    var calibSubEl = document.getElementById('calibChartSubtitle');
    if (calibSubEl && allOpticalPts.length > 2) {{
      calibSubEl.innerHTML =
        'Raw optical MNDWI/MSAVI vs. tidal stage: <strong>R&sup2; = ' + r2All.toFixed(2) +
        '</strong> all scenes (<strong>R&sup2; = ' + r2Clean.toFixed(2) +
        '</strong> excl. 2025-08-11 3,064.8 ac turbidity outlier) due to high-tide damp-edge spectral bias.';
    }}

    var ctxCalib = document.getElementById('calibrationChart').getContext('2d');
    var calibrationChart = new Chart(ctxCalib, {{
      type: 'line',
      data: {{
        datasets: [
          {{
            label: 'Physical 1-ft LiDAR DEM Model',
            data: calibLidarPoints,
            borderColor: '#0284c7',
            borderWidth: 2.2,
            pointRadius: 0,
            fill: false,
            tension: 0.15
          }},
          {{
            label: 'Raw Optical S2 (Valid, n=' + calibScatterValid.length + ')',
            data: calibScatterValid,
            type: 'scatter',
            backgroundColor: '#ec4899',
            borderColor: '#be185d',
            pointRadius: 4.5,
            pointHoverRadius: 6.5
          }},
          {{
            label: '2025-08-11 Turbidity Outlier (3,064.8 ac)',
            data: calibScatterOutlier,
            type: 'scatter',
            backgroundColor: '#ef4444',
            borderColor: '#991b1b',
            pointStyle: 'triangle',
            pointRadius: 7.5,
            pointHoverRadius: 9
          }}
        ]
      }},
      options: {{
        responsive: true,
        maintainAspectRatio: false,
        plugins: {{
          legend: {{ display: true, labels: {{ font: {{ size: 8.5 }}, boxWidth: 10 }} }},
          tooltip: {{
            callbacks: {{
              label: function(ctx) {{
                var raw = ctx.raw || {{}};
                var prefix = raw.date ? (raw.date + ': ') : (ctx.dataset.label + ': ');
                return prefix + ctx.parsed.y.toFixed(1) + ' ac @ +' + ctx.parsed.x.toFixed(2) + ' ft';
              }}
            }}
          }}
        }},
        scales: {{
          x: {{
            type: 'linear', position: 'bottom',
            title: {{ display: true, text: 'Tidal Water Level (ft NAVD88)', font: {{ size: 9 }} }},
            min: 1.5, max: 6.5,
            ticks: {{ font: {{ size: 8.5 }} }}
          }},
          y: {{
            title: {{ display: true, text: 'Exposed Mudflat (Acres)', font: {{ size: 9 }} }},
            min: 0, max: 3300,
            ticks: {{ stepSize: 500, font: {{ size: 8.5 }} }}
          }}
        }}
      }}
    }});

    // Populate 2016-2025 Topo-Spectral Fusion Validation Table
    var auditTbody = document.querySelector('#epochAuditTable tbody');
    if (auditTbody && epochAuditData) {{
      ['2025', '2022', '2019', '2016'].forEach(function(yr) {{
        var ep = epochAuditData[yr];
        if (!ep || !ep.stats) return;
        var s = ep.stats;
        var delta = s.Marsh - s.OpticalOnlyMarsh;
        var deltaStr = (delta >= 0 ? '+' : '') + delta.toFixed(1) + ' ac';
        var deltaColor = delta >= 0 ? '#15803d' : '#64748b';
        var tr = document.createElement('tr');
        if (yr === '2025' || yr === '2022') tr.style.background = '#f0fdf4';
        tr.innerHTML = '<td><strong>' + yr + '</strong></td>' +
                       '<td>+' + ep.tide_navd88_ft.toFixed(2) + ' ft</td>' +
                       '<td>' + s.Mudflat.toFixed(1) + '</td>' +
                       '<td><strong style="color:#15803d;">' + s.Marsh.toFixed(1) + '</strong></td>' +
                       '<td>' + s.OpticalOnlyMarsh.toFixed(1) + '</td>' +
                       '<td><strong style="color:' + deltaColor + ';">' + deltaStr + '</strong></td>';
        auditTbody.appendChild(tr);
      }});
      if (epochAuditData['2025'] && epochAuditData['2025'].stats) {{
        var s25 = epochAuditData['2025'].stats;
        var d25 = s25.Marsh - s25.OpticalOnlyMarsh;
        document.getElementById('auditDelta2025').textContent = (d25 >= 0 ? '+' : '') + d25.toFixed(1) + ' ac';
      }}
      if (epochAuditData['2022'] && epochAuditData['2022'].stats) {{
        var s22 = epochAuditData['2022'].stats;
        var d22 = s22.Marsh - s22.OpticalOnlyMarsh;
        document.getElementById('auditDelta2022').textContent = (d22 >= 0 ? '+' : '') + d22.toFixed(1) + ' ac';
      }}
    }}

    // MODAL HANDLERS
    function openMethodologyModal() {{
      document.getElementById('methodologyModal').classList.add('open');
    }}
    function closeMethodologyModal(evt) {{
      document.getElementById('methodologyModal').classList.remove('open');
    }}

    // Initial load
    recalculateDayCurve();
    onMosaicYearChange('2025-10-20');
    switchCuratedView('simulator');
  </script>
</body>
</html>"""

    with open(output_html_path, "w", encoding="utf-8") as f:
        f.write(html_content)

    print(f"\n[SUCCESS] Hydrodynamic Inundation Dashboard v2.0 written to: {output_html_path}")
    print(f"File Size: {output_html_path.stat().st_size / 1024:.1f} KB")
    print("Accessible locally at: http://localhost:8080/data/dashboard_v2.html")
    print("=" * 80)


if __name__ == "__main__":
    build_dashboard_v2()
