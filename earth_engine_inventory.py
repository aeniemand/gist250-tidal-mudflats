"""
Sentinel-2 Surface Reflectance inventory module.
Implements Google Earth Engine Python API querying for August-October 2025
over the Napa-Sonoma Marshes Wildlife Area boundary.
Includes automatic detection of Earth Engine authorization, exact step guidance,
and public STAC catalog execution so public data processing can continue independently.
"""

import csv
import json
import urllib.request
from datetime import datetime, timezone
from pathlib import Path


def inventory_via_earth_engine(boundary_geojson, config):
    """
    Query Earth Engine Python API for Sentinel-2 Surface Reflectance scenes.
    Returns (scenes_list, None) if successful, or (None, error_dict) if authorization is required.
    """
    try:
        import ee
    except ImportError:
        return None, {
            "status": "EE_NOT_INSTALLED",
            "message": "The earthengine-api Python package is not installed."
        }

    # Attempt initialization
    ee_cfg = config.get("earth_engine", {})
    project_id = ee_cfg.get("project")
    try:
        if project_id:
            ee.Initialize(project=project_id)
        else:
            ee.Initialize()
    except Exception as e:
        err_msg = str(e)
        return None, {
            "status": "AUTH_REQUIRED",
            "error_type": type(e).__name__,
            "message": err_msg,
            "auth_instructions": (
                "Earth Engine requires an associated Google Cloud project ID.\n"
                "If you have an Earth Engine Cloud project (e.g., 'ee-myusername' or 'gist250-project'):\n"
                "    1. Set \"project\": \"your-project-id\" in config.json\n"
                "    2. Or run: \"%APPDATA%\\Python\\Python314\\Scripts\\earthengine.exe\" set_project <your-project-id>\n"
                "If you haven't registered a free noncommercial project yet, visit:\n"
                "    https://developers.google.com/earth-engine/guides/access"
            )
        }

    # If authorized, run Earth Engine query
    collection_name = config.get("earth_engine", {}).get("collection", "COPERNICUS/S2_SR_HARMONIZED")
    start_date = config.get("temporal", {}).get("start_date", "2025-08-01")
    end_date = config.get("temporal", {}).get("end_date", "2025-10-31")

    # Build ee.Geometry from boundary
    features = boundary_geojson.get("features", [])
    if not features and boundary_geojson.get("geometry"):
        features = [boundary_geojson]

    geom_coords = features[0].get("geometry", {}).get("coordinates", [])
    geom_type = features[0].get("geometry", {}).get("type", "MultiPolygon")

    if geom_type == "MultiPolygon":
        ee_geom = ee.Geometry.MultiPolygon(geom_coords)
    else:
        ee_geom = ee.Geometry.Polygon(geom_coords)

    # Filter collection
    s2_col = (
        ee.ImageCollection(collection_name)
        .filterDate(start_date, end_date)
        .filterBounds(ee_geom)
        .sort("system:time_start")
    )

    size = s2_col.size().getInfo()
    print(f"  -> Earth Engine found {size} Sentinel-2 scenes for {start_date} to {end_date}.")

    def extract_props(img):
        return ee.Feature(None, {
            "scene_id": img.get("system:index"),
            "system_id": img.get("system:id"),
            "time_start": img.get("system:time_start"),
            "cloud_cover": img.get("CLOUDY_PIXEL_PERCENTAGE"),
            "mgrs_tile": img.get("MGRS_TILE"),
            "spacecraft": img.get("SPACECRAFT_NAME")
        })

    features_info = s2_col.map(extract_props).getInfo().get("features", [])
    scenes = []
    for f in features_info:
        p = f.get("properties", {})
        ts_ms = p.get("time_start")
        dt_utc = datetime.fromtimestamp(ts_ms / 1000.0, tz=timezone.utc).isoformat() if ts_ms else ""
        scenes.append({
            "scene_id": p.get("scene_id", ""),
            "acquisition_time_utc": dt_utc,
            "cloud_cover_percentage": p.get("cloud_cover", ""),
            "mgrs_tile": p.get("mgrs_tile", ""),
            "platform": p.get("spacecraft", "Sentinel-2"),
            "source_catalog": f"Google Earth Engine ({collection_name})",
            "status": "AVAILABLE"
        })

    return scenes, None


def inventory_via_public_stac(boundary_geojson, config):
    """
    Fallback / Independent public query using the AWS Earth Search STAC API
    for Sentinel-2 L2A surface reflectance scenes.
    """
    stac_url = config.get("sources", {}).get("sentinel2_stac_api", "https://earth-search.aws.element84.com/v1/search")
    start_date = config.get("temporal", {}).get("start_date", "2025-08-01")
    end_date = config.get("temporal", {}).get("end_date", "2025-10-31")

    # Compute bounding box
    features = boundary_geojson.get("features", [])
    if not features and boundary_geojson.get("geometry"):
        features = [boundary_geojson]

    def extract_pts(coords):
        if not coords:
            return []
        if isinstance(coords[0], (int, float)):
            return [coords]
        pts = []
        for sub in coords:
            pts.extend(extract_pts(sub))
        return pts

    pts = extract_pts(features[0].get("geometry", {}).get("coordinates", []))
    b_xmin = min(p[0] for p in pts)
    b_ymin = min(p[1] for p in pts)
    b_xmax = max(p[0] for p in pts)
    b_ymax = max(p[1] for p in pts)

    payload = {
        "collections": ["sentinel-2-l2a"],
        "bbox": [b_xmin, b_ymin, b_xmax, b_ymax],
        "datetime": f"{start_date}T00:00:00Z/{end_date}T23:59:59Z",
        "limit": 100
    }

    req = urllib.request.Request(
        stac_url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "User-Agent": "Mozilla/5.0"}
    )

    with urllib.request.urlopen(req, timeout=15) as resp:
        res = json.loads(resp.read().decode("utf-8"))

    stac_features = res.get("features", [])
    # Sort by datetime ascending
    stac_features.sort(key=lambda x: x.get("properties", {}).get("datetime", ""))

    scenes = []
    for f in stac_features:
        props = f.get("properties", {})
        scenes.append({
            "scene_id": f.get("id"),
            "acquisition_time_utc": props.get("datetime", ""),
            "cloud_cover_percentage": round(props.get("eo:cloud_cover", 0.0), 2) if "eo:cloud_cover" in props else "",
            "mgrs_tile": props.get("grid:code", "").replace("MGRS-", "") if "grid:code" in props else "10SEH",
            "platform": props.get("platform", "Sentinel-2"),
            "source_catalog": "AWS Earth Search STAC (Sentinel-2 L2A Public Catalog)",
            "status": "AVAILABLE"
        })

    return scenes


def save_scenes_csv(scenes, csv_path):
    """Save scene inventory list to CSV."""
    fieldnames = [
        "scene_id",
        "acquisition_time_utc",
        "cloud_cover_percentage",
        "mgrs_tile",
        "platform",
        "source_catalog",
        "status"
    ]
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for s in scenes:
            writer.writerow(s)


def run_sentinel2_inventory(boundary_geojson, config):
    """
    Main runner:
    1. Attempts Earth Engine Python API.
    2. If auth is required, displays exact instructions and continues via STAC public catalog.
    3. Saves data/sentinel2_scenes_inventory.csv.
    """
    csv_path = config["paths"]["sentinel2_inventory_csv"]
    print("\nInventorying Sentinel-2 Surface Reflectance (August-October 2025)...")

    scenes, ee_error = inventory_via_earth_engine(boundary_geojson, config)

    ee_step_info = {}
    if ee_error:
        print("  -> Google Earth Engine status: Authorization Required.")
        print("  " + "=" * 65)
        print("  [STEP REQUIRED TO AUTHORIZE GOOGLE EARTH ENGINE]")
        print("  Run one of the following commands in your shell:")
        print("      earthengine authenticate")
        print("  Or run:")
        print("      python -c \"import ee; ee.Authenticate()\"")
        print("  Then re-run: python run_inventory.py")
        print("  " + "=" * 65)
        print("  -> Continuing public-data inventory via Open Sentinel-2 STAC catalog...")

        ee_step_info = {
            "status": "BLOCKED (AUTHORIZATION_REQUIRED)",
            "rerun_step": "Run 'earthengine authenticate' then 'python run_inventory.py'",
            "details": ee_error
        }

        # Query public STAC API so that the public-data task continues independently
        try:
            scenes = inventory_via_public_stac(boundary_geojson, config)
            print(f"  -> Successfully retrieved {len(scenes)} Sentinel-2 scenes from open public STAC catalog.")
        except Exception as stac_err:
            print(f"  [ERROR] Public STAC query also failed: {stac_err}")
            scenes = []
    else:
        ee_step_info = {
            "status": "SUCCESS",
            "details": f"Earth Engine queried successfully ({len(scenes)} scenes found)."
        }

    save_scenes_csv(scenes, csv_path)
    print(f"  -> Saved Sentinel-2 inventory ({len(scenes)} scenes) to: {csv_path}")

    return {
        "ee_status": ee_step_info,
        "scenes_count": len(scenes),
        "scenes": scenes
    }


if __name__ == "__main__":
    from config import load_config
    cfg = load_config()
    with open(cfg["paths"]["boundary_geojson"], "r", encoding="utf-8") as f:
        boundary = json.load(f)
    res = run_sentinel2_inventory(boundary, cfg)
