"""
Configuration loader for the GIST 250 Napa-Sonoma Marshes Tidal Mudflat Exposure Project.
Loads parameters from config.json with safe fallbacks.
"""

import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
CONFIG_PATH = BASE_DIR / "config.json"


def load_config():
    """Load configuration dictionary from config.json."""
    if CONFIG_PATH.is_file():
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            cfg = json.load(f)
    else:
        cfg = {}

    # Ensure paths are resolved relative to project root
    storage = cfg.setdefault("storage", {})
    output_dir = BASE_DIR / storage.get("output_dir", "data")
    sample_tiles_dir = BASE_DIR / storage.get("sample_tiles_dir", "data/sample_tiles")
    output_dir.mkdir(parents=True, exist_ok=True)
    sample_tiles_dir.mkdir(parents=True, exist_ok=True)

    cfg["paths"] = {
        "base_dir": BASE_DIR,
        "output_dir": output_dir,
        "sample_tiles_dir": sample_tiles_dir,
        "boundary_geojson": BASE_DIR / storage.get("boundary_geojson", "data/napa_sonoma_marshes_boundary.geojson"),
        "noaa_tiles_csv": BASE_DIR / storage.get("noaa_tiles_csv", "data/noaa_lidar_intersecting_tiles.csv"),
        "noaa_tiles_geojson": BASE_DIR / storage.get("noaa_tiles_geojson", "data/noaa_lidar_intersecting_tiles.geojson"),
        "dem_metadata_json": BASE_DIR / storage.get("dem_metadata_json", "data/noaa_dem_sample_metadata.json"),
        "sentinel2_inventory_csv": BASE_DIR / storage.get("sentinel2_inventory_csv", "data/sentinel2_scenes_inventory.csv"),
        "coverage_map_html": BASE_DIR / storage.get("coverage_map_html", "data/coverage_map.html")
    }

    return cfg


if __name__ == "__main__":
    c = load_config()
    print("Configuration loaded successfully.")
    print("Project:", c.get("project_name"))
    print("Region:", c.get("region", {}).get("name"))
