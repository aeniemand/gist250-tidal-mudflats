#!/usr/bin/env python3
"""
GIST 250 - Milestone 1: Data Inventory Pipeline
Region: Napa-Sonoma Marshes Wildlife Area
Project: Mapping Tidal Mudflat Exposure Using Python & Google Earth Engine

Single executable entry point to build the data inventory:
1. Public boundary discovery, verification, and GeoJSON export (CDFW with PAD-US fallback).
2. NOAA 2025 Bay-Delta lidar DEM index intersection, CSV export, sample tile download, and metadata extraction.
3. Sentinel-2 surface reflectance inventory (Earth Engine API with STAC fallback and auth guidance).
4. Interactive Leaflet coverage map generation.
"""

import argparse
import json
import sys
import time
from pathlib import Path

from config import load_config
from boundary import get_verified_boundary
from noaa_lidar import (
    load_tileindex,
    find_intersecting_tiles,
    save_tiles_csv,
    save_tiles_geojson,
    download_sample_tile,
    parse_geotiff_metadata,
    fetch_source_metadata,
)
from earth_engine_inventory import run_sentinel2_inventory
from coverage_map import generate_coverage_map


def run_pipeline(config_path=None):
    start_time = time.time()
    config = load_config()

    print("=" * 80)
    print(f" {config.get('project_name', 'GIST 250 Project')}")
    print(f" {config.get('milestone', 'Milestone 1 - Data Inventory')}")
    print("=" * 80)

    created_files = []
    blocked_steps = []

    # ---------------------------------------------------------
    # Step 1: Napa-Sonoma Marshes Wildlife Area Boundary
    # ---------------------------------------------------------
    print("\n[STEP 1/4] Public Boundary Discovery & Verification")
    print("-" * 55)
    boundary_geojson, b_report = get_verified_boundary(config)
    if not boundary_geojson:
        print("[FATAL] Could not obtain boundary geometry. Aborting.")
        sys.exit(1)

    boundary_file = config["paths"]["boundary_geojson"]
    created_files.append({
        "path": boundary_file,
        "description": "Verified boundary GeoJSON for Napa-Sonoma Marshes Wildlife Area",
        "size_bytes": boundary_file.stat().st_size
    })

    # ---------------------------------------------------------
    # Step 2: NOAA 2025 Bay-Delta Lidar DEM Tile Index
    # ---------------------------------------------------------
    print("\n[STEP 2/4] NOAA 2025 Bay-Delta Lidar DEM Indexing & Metadata Check")
    print("-" * 55)
    dbf_records, shp_bytes = load_tileindex(config)
    intersecting_tiles = find_intersecting_tiles(boundary_geojson, dbf_records, shp_bytes)

    csv_path = config["paths"]["noaa_tiles_csv"]
    geojson_path = config["paths"]["noaa_tiles_geojson"]
    save_tiles_csv(intersecting_tiles, csv_path)
    save_tiles_geojson(intersecting_tiles, geojson_path)

    created_files.append({
        "path": csv_path,
        "description": f"CSV of {len(intersecting_tiles)} matching NOAA lidar DEM tile URLs & attributes",
        "size_bytes": csv_path.stat().st_size
    })
    created_files.append({
        "path": geojson_path,
        "description": "GeoJSON footprints of matching NOAA lidar DEM tiles",
        "size_bytes": geojson_path.stat().st_size
    })

    # Download at most one matching tile for metadata check
    sample_candidate = next((t for t in intersecting_tiles if t["exact_intersection"]), intersecting_tiles[0] if intersecting_tiles else None)
    sample_tile_path = None
    if sample_candidate:
        sample_dir = config["paths"]["sample_tiles_dir"]
        sample_tile_path = download_sample_tile(sample_candidate, sample_dir)
        created_files.append({
            "path": sample_tile_path,
            "description": f"Downloaded sample DEM tile ({sample_candidate['filename']}) for metadata verification",
            "size_bytes": sample_tile_path.stat().st_size
        })

    # Extract metadata
    geotiff_meta = parse_geotiff_metadata(sample_tile_path) if sample_tile_path else {}
    source_meta = fetch_source_metadata(config)
    dem_metadata = {
        "dataset_name": "2025 Lidar DEM (Hydro-flattened): San Francisco Bay - Delta Estuary, CA",
        "sample_tile": {
            "tile_id": sample_candidate["tile_id"] if sample_candidate else "",
            "filename": sample_candidate["filename"] if sample_candidate else "",
            "download_url": sample_candidate["download_url"] if sample_candidate else "",
            "local_path": str(sample_tile_path) if sample_tile_path else "",
            "file_size_bytes": sample_tile_path.stat().st_size if sample_tile_path else 0
        },
        "elevation_units": source_meta.get("elevation_units", "US Survey Foot (ftUS)"),
        "vertical_datum": source_meta.get("vertical_datum", "NAVD88 (GEOID18)"),
        "vertical_datum_epsg": source_meta.get("vertical_datum_epsg", 6360),
        "nodata_value": float(geotiff_meta.get("nodata_tag_42113", -999999.0)) if geotiff_meta.get("nodata_tag_42113") else -999999.0,
        "horizontal_crs": source_meta.get("horizontal_crs", "NAD83(2011) / California zone 2 (ftUS), EPSG:6418"),
        "grid_resolution": source_meta.get("grid_resolution", "1 foot"),
        "vertical_accuracy": source_meta.get("vertical_accuracy", "Tested 28.89 cm VVA at 95th percentile"),
        "geotiff_file_inspection": geotiff_meta,
        "source_metadata_summary": source_meta,
        "tile_inventory_summary": {
            "total_tiles_in_index": len(dbf_records),
            "intersecting_tiles_total": len(intersecting_tiles),
            "exact_polygon_tiles": sum(1 for t in intersecting_tiles if t["exact_intersection"])
        }
    }

    dem_meta_path = config["paths"]["dem_metadata_json"]
    with open(dem_meta_path, "w", encoding="utf-8") as f:
        json.dump(dem_metadata, f, indent=2)

    created_files.append({
        "path": dem_meta_path,
        "description": "Extracted DEM metadata (elevation units, vertical datum, NoData value)",
        "size_bytes": dem_meta_path.stat().st_size
    })

    # ---------------------------------------------------------
    # Step 3: Sentinel-2 Surface Reflectance Scene Inventory
    # ---------------------------------------------------------
    print("\n[STEP 3/4] Sentinel-2 Surface Reflectance Inventory (Aug-Oct 2025)")
    print("-" * 55)
    s2_result = run_sentinel2_inventory(boundary_geojson, config)
    s2_csv_path = config["paths"]["sentinel2_inventory_csv"]

    created_files.append({
        "path": s2_csv_path,
        "description": f"CSV of {s2_result['scenes_count']} Sentinel-2 surface reflectance scenes with timestamps & cloud cover",
        "size_bytes": s2_csv_path.stat().st_size
    })

    if s2_result.get("ee_status", {}).get("status") == "BLOCKED (AUTHORIZATION_REQUIRED)":
        blocked_steps.append({
            "step": "Google Earth Engine Authentication",
            "impact": "Earth Engine API query paused; public Sentinel-2 inventory completed via AWS Earth Search open STAC catalog.",
            "unblock_action": "Run 'earthengine authenticate' (or python -c \"import ee; ee.Authenticate()\") in your shell."
        })

    # ---------------------------------------------------------
    # Step 4: Interactive Coverage Map Generation
    # ---------------------------------------------------------
    print("\n[STEP 4/4] Interactive Coverage Map Generation")
    print("-" * 55)
    map_html_path = config["paths"]["coverage_map_html"]
    generate_coverage_map(boundary_geojson, intersecting_tiles, dem_metadata, map_html_path)

    created_files.append({
        "path": map_html_path,
        "description": "Interactive Leaflet HTML map displaying verified boundary, NOAA DEM tiles, and sample tile",
        "size_bytes": map_html_path.stat().st_size
    })

    # ---------------------------------------------------------
    # Execution Summary Manifest
    # ---------------------------------------------------------
    elapsed = time.time() - start_time
    print("\n" + "=" * 80)
    print(" EXECUTION SUMMARY")
    print("=" * 80)
    print(f"Elapsed Time: {elapsed:.2f} seconds\n")

    print("[FILES CREATED]")
    for item in created_files:
        p = item["path"]
        kb = item["size_bytes"] / 1024.0
        size_str = f"{kb/1024.0:.2f} MB" if kb >= 1024 else f"{kb:.1f} KB"
        print(f"  * {p.name:<38} ({size_str:>8}) -> {item['description']}")

    print("\n[METADATA SUMMARY]")
    print(f"  * Boundary Name:      {b_report.get('matched_features', [''])[0]}")
    print(f"  * Verification:       {b_report.get('status')} (Extent: {b_report.get('actual_extent_wgs84')})")
    print(f"  * NOAA Intersecting:  {len(intersecting_tiles)} tiles ({sum(1 for t in intersecting_tiles if t['exact_intersection'])} exact polygon)")
    print(f"  * Elevation Units:    {dem_metadata['elevation_units']}")
    print(f"  * Vertical Datum:     {dem_metadata['vertical_datum']} (EPSG: {dem_metadata['vertical_datum_epsg']})")
    print(f"  * NoData Value:       {dem_metadata['nodata_value']}")
    print(f"  * S2 Scenes (Aug-Oct):{s2_result['scenes_count']} scenes")

    print("\n[BLOCKED STEPS]")
    if blocked_steps:
        for b in blocked_steps:
            print(f"  ! {b['step']}:")
            print(f"    Impact:         {b['impact']}")
            print(f"    Unblock Action: {b['unblock_action']}")
    else:
        print("  None. All steps completed.")

    print("\n[EXACT RERUN COMMAND]")
    print("  python run_inventory.py")
    print("=" * 80)

    return {
        "created_files": created_files,
        "blocked_steps": blocked_steps,
        "boundary_report": b_report,
        "dem_metadata": dem_metadata,
        "s2_result": s2_result
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run GIST 250 Milestone 1 Data Inventory")
    parser.add_argument("--config", help="Path to custom config.json", default=None)
    args = parser.parse_args()

    run_pipeline(config_path=args.config)
