"""
Boundary fetcher and validator for the Napa-Sonoma Marshes Wildlife Area.
Queries CDFW Public Access Lands as the primary source and USGS PAD-US as a fallback.
Verifies matched feature names, geographic coordinates, and map extent.
"""

import json
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path


def extract_coordinates(coords):
    """Recursively extract flat [lon, lat] pairs from GeoJSON geometry coordinates."""
    if not coords:
        return []
    if isinstance(coords[0], (int, float)):
        return [coords]
    pts = []
    for sub in coords:
        pts.extend(extract_coordinates(sub))
    return pts


def compute_extent(geojson_data):
    """Compute [min_lon, min_lat, max_lon, max_lat] bounding box for a GeoJSON object."""
    all_pts = []
    features = geojson_data.get("features", [])
    if not features and geojson_data.get("geometry"):
        features = [geojson_data]

    for feat in features:
        geom = feat.get("geometry", {})
        coords = geom.get("coordinates", [])
        all_pts.extend(extract_coordinates(coords))

    if not all_pts:
        return None

    xs = [p[0] for p in all_pts]
    ys = [p[1] for p in all_pts]
    return [round(min(xs), 6), round(min(ys), 6), round(round(max(xs), 6)), round(max(ys), 6)]


def query_arcgis_geojson(base_url, where_clause, out_fields="*"):
    """Query an ArcGIS REST FeatureServer layer and return GeoJSON in WGS84 (EPSG:4326)."""
    params = {
        "where": where_clause,
        "outFields": out_fields,
        "outSR": "4326",
        "f": "geojson"
    }
    url = f"{base_url}/query?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
    with urllib.request.urlopen(req, timeout=15) as resp:
        content = resp.read().decode("utf-8")
        return json.loads(content)


def fetch_cdfw_boundary(config):
    """
    Attempt to fetch the Napa-Sonoma Marshes Wildlife Area from CDFW Public Access Lands.
    Returns (geojson_dict, report_info) or (None, error_str).
    """
    endpoint = config["sources"]["cdfw_feature_service"]
    queries_to_try = [
        "UPPER(PROP_NAME) LIKE '%NAPA%SONOMA%'",
        "PROP_NAME LIKE '%Napa%Sonoma%Marshes%'",
        "OBJECTID = 257"
    ]

    for q in queries_to_try:
        try:
            data = query_arcgis_geojson(endpoint, q)
            features = data.get("features", [])
            if features:
                return data, {
                    "source": "California Department of Fish and Wildlife (CDFW) Public Access Lands [ds3077]",
                    "endpoint": endpoint,
                    "query_used": q,
                    "feature_count": len(features)
                }
        except Exception as e:
            continue

    return None, "CDFW query failed for all attempted where clauses."


def fetch_padus_boundary(config):
    """
    Fallback: Attempt to fetch Napa-Sonoma Marshes from USGS PAD-US.
    Returns (geojson_dict, report_info) or (None, error_str).
    """
    endpoint = config["sources"]["padus_feature_service"]
    queries_to_try = [
        "UPPER(Unit_Nm) LIKE '%NAPA%SONOMA%'",
        "Unit_Nm LIKE '%Napa-Sonoma Marshes%'"
    ]

    for q in queries_to_try:
        try:
            data = query_arcgis_geojson(endpoint, q)
            features = data.get("features", [])
            if features:
                return data, {
                    "source": "USGS Protected Areas Database of the United States (PAD-US)",
                    "endpoint": endpoint,
                    "query_used": q,
                    "feature_count": len(features)
                }
        except Exception as e:
            continue

    return None, "USGS PAD-US query failed for all attempted where clauses."


def verify_boundary(geojson_data, report_info, config):
    """
    Verify matched feature names and map extent against region configuration.
    Returns verified_geojson, verification_report.
    """
    region_cfg = config.get("region", {})
    expected_name = region_cfg.get("name", "Napa -- Sonoma Marshes Wildlife Area")
    aliases = [a.lower() for a in region_cfg.get("aliases", [])] + [expected_name.lower()]
    exp_bounds = region_cfg.get("expected_bounds_wgs84", {
        "min_lon": -122.50,
        "min_lat": 38.10,
        "max_lon": -122.20,
        "max_lat": 38.30
    })

    features = geojson_data.get("features", [])
    if not features:
        return None, {"verified": False, "reason": "No features returned in GeoJSON."}

    # Extract names from properties
    matched_names = []
    total_area_reported = 0
    for f in features:
        props = f.get("properties", {})
        # Check standard name fields
        name = props.get("PROP_NAME") or props.get("Unit_Nm") or props.get("Name") or props.get("name") or "Unknown"
        matched_names.append(name)
        if "Shape__Area" in props and props["Shape__Area"]:
            total_area_reported += float(props["Shape__Area"])
        elif "GIS_Acres" in props and props["GIS_Acres"]:
            total_area_reported += float(props["GIS_Acres"]) * 4046.86

    # Extent calculation
    all_pts = []
    for f in features:
        geom = f.get("geometry", {})
        all_pts.extend(extract_coordinates(geom.get("coordinates", [])))

    if not all_pts:
        return None, {"verified": False, "reason": "Features contain no coordinates."}

    min_lon = min(p[0] for p in all_pts)
    min_lat = min(p[1] for p in all_pts)
    max_lon = max(p[0] for p in all_pts)
    max_lat = max(p[1] for p in all_pts)
    actual_extent = [round(min_lon, 5), round(min_lat, 5), round(max_lon, 5), round(max_lat, 5)]

    # Name verification check
    name_matched = any(
        any(alias.replace("-", "").replace(" ", "") in n.lower().replace("-", "").replace(" ", "") for alias in aliases)
        for n in matched_names
    )

    # Extent verification check (allowing reasonable tolerance for tidal wetlands)
    extent_valid = (
        min_lon >= (exp_bounds["min_lon"] - 0.10) and
        max_lon <= (exp_bounds["max_lon"] + 0.10) and
        min_lat >= (exp_bounds["min_lat"] - 0.10) and
        max_lat <= (exp_bounds["max_lat"] + 0.10) and
        min_lon < max_lon and min_lat < max_lat
    )

    is_verified = name_matched and extent_valid

    verification_status = "VERIFIED" if is_verified else "PROVISIONAL"
    verification_report = {
        "status": verification_status,
        "is_verified": is_verified,
        "matched_features": matched_names,
        "feature_count": len(features),
        "point_count": len(all_pts),
        "actual_extent_wgs84": {
            "min_lon": actual_extent[0],
            "min_lat": actual_extent[1],
            "max_lon": actual_extent[2],
            "max_lat": actual_extent[3]
        },
        "expected_bounds_wgs84": exp_bounds,
        "name_check_passed": name_matched,
        "extent_check_passed": extent_valid,
        "source": report_info.get("source"),
        "endpoint": report_info.get("endpoint"),
        "query_used": report_info.get("query_used"),
        "verified_at_utc": datetime.now(timezone.utc).isoformat()
    }

    # Annotate geojson with verification metadata
    geojson_data["properties"] = {
        "title": "Napa-Sonoma Marshes Wildlife Area Boundary",
        "verification_status": verification_status,
        "is_verified": is_verified,
        "verification_report": verification_report
    }

    return geojson_data, verification_report


def get_verified_boundary(config):
    """
    Main entry point: Fetches boundary from CDFW (or PAD-US fallback),
    verifies name and extent, and writes data/napa_sonoma_marshes_boundary.geojson.
    """
    boundary_path = config["paths"]["boundary_geojson"]

    print("Fetching Napa-Sonoma Marshes Wildlife Area boundary...")
    print("  -> Querying CDFW Public Access Lands [ds3077]...")
    data, info = fetch_cdfw_boundary(config)

    used_fallback = False
    if not data:
        print("  -> CDFW query did not return data. Attempting USGS PAD-US fallback...")
        data, info = fetch_padus_boundary(config)
        used_fallback = True

    if not data:
        print("  [ERROR] Both CDFW and USGS PAD-US queries failed.")
        return None, {"verified": False, "reason": "Both CDFW and USGS PAD-US failed to return features."}

    source_label = info.get("source", "Unknown")
    print(f"  -> Features retrieved from: {source_label}")

    verified_geojson, report = verify_boundary(data, info, config)
    report["used_fallback"] = used_fallback

    # Save to disk
    with open(boundary_path, "w", encoding="utf-8") as f:
        json.dump(verified_geojson, f, indent=2)

    print(f"  -> Boundary saved to: {boundary_path}")
    print(f"  -> Verification Status: {report['status']}")
    print(f"  -> Matched Names: {report['matched_features']}")
    print(f"  -> Extent (WGS84): {report['actual_extent_wgs84']}")

    return verified_geojson, report


if __name__ == "__main__":
    from config import load_config
    cfg = load_config()
    gj, rep = get_verified_boundary(cfg)
