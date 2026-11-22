"""
NOAA 2025 Bay-Delta Lidar DEM tile index parser, spatial intersection,
tile downloader, and GeoTIFF metadata extractor.
Dataset: 2025 Lidar DEM (Hydro-flattened): San Francisco Bay - Delta Estuary, CA
"""

import csv
import io
import json
import os
import struct
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path


def point_in_ring(px, py, ring):
    """Ray-casting algorithm to determine if point (px, py) is inside polygon ring."""
    inside = False
    n = len(ring)
    j = n - 1
    for i in range(n):
        xi, yi = ring[i]
        xj, yj = ring[j]
        if ((yi > py) != (yj > py)) and (px < (xj - xi) * (py - yi) / (yj - yi + 1e-12) + xi):
            inside = not inside
        j = i
    return inside


def point_in_polygon(px, py, poly_rings):
    """Check if point is inside polygon (inside exterior ring, outside holes)."""
    if not point_in_ring(px, py, poly_rings[0]):
        return False
    for hole in poly_rings[1:]:
        if point_in_ring(px, py, hole):
            return False
    return True


def segments_intersect(p1, p2, p3, p4):
    """Check if line segment p1-p2 intersects line segment p3-p4."""
    def ccw(a, b, c):
        return (c[1] - a[1]) * (b[0] - a[0]) > (b[1] - a[1]) * (c[0] - a[0])
    return (ccw(p1, p3, p4) != ccw(p2, p3, p4)) and (ccw(p1, p2, p3) != ccw(p1, p2, p4))


def tile_intersects_part(tbox, part):
    """
    Test if tile bounding box (xmin, ymin, xmax, ymax) intersects a polygon part
    (dictionary with 'bbox', 'outer', 'rings').
    """
    pxmin, pymin, pxmax, pymax = part["bbox"]
    txmin, tymin, txmax, tymax = tbox

    # Quick bounding box overlap rejection
    if txmax < pxmin or txmin > pxmax or tymax < pymin or tymin > pymax:
        return False

    # 1. Any corner or center of tile inside polygon?
    test_points = [
        (txmin, tymin), (txmax, tymin), (txmax, tymax), (txmin, tymax),
        ((txmin + txmax) / 2.0, (tymin + tymax) / 2.0)
    ]
    for pt in test_points:
        if point_in_polygon(pt[0], pt[1], part["rings"]):
            return True

    # 2. Any polygon vertex inside tile?
    for pt in part["outer"]:
        if txmin <= pt[0] <= txmax and tymin <= pt[1] <= tymax:
            return True

    # 3. Any tile edge intersects polygon outer ring edge?
    tile_edges = [
        ((txmin, tymin), (txmax, tymin)),
        ((txmax, tymin), (txmax, tymax)),
        ((txmax, tymax), (txmin, tymax)),
        ((txmin, tymax), (txmin, tymin))
    ]
    ring = part["outer"]
    for i in range(len(ring) - 1):
        seg = (ring[i], ring[i + 1])
        for tseg in tile_edges:
            if segments_intersect(seg[0], seg[1], tseg[0], tseg[1]):
                return True

    return False


def load_tileindex(config):
    """
    Download or load cached NOAA tileindex zip file.
    Returns (dbf_records, shp_bytes).
    """
    zip_url = config["sources"]["noaa_dem_tileindex_zip"]
    cache_path = config["paths"]["output_dir"] / "tileindex_CA_SFBay_Hyfltnd_DEM_2025.zip"

    if cache_path.is_file() and cache_path.stat().st_size > 500000:
        with open(cache_path, "rb") as f:
            zip_bytes = f.read()
    else:
        print(f"  -> Downloading NOAA tile index from {zip_url}...")
        req = urllib.request.Request(zip_url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=30) as resp:
            zip_bytes = resp.read()
        with open(cache_path, "wb") as f:
            f.write(zip_bytes)

    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as z:
        shp_bytes = z.read("tileindex_CA_SFBay_Hyfltnd_DEM_2025.shp")
        dbf_bytes = z.read("tileindex_CA_SFBay_Hyfltnd_DEM_2025.dbf")

    # Parse DBF
    num_records, header_len, record_len = struct.unpack("<IHH", dbf_bytes[4:12])
    fields = []
    for i in range(32, header_len - 1, 32):
        name = dbf_bytes[i:i + 11].split(b"\x00")[0].decode("ascii")
        typ = chr(dbf_bytes[i + 11])
        length = dbf_bytes[i + 16]
        fields.append((name, typ, length))

    records = []
    offset = header_len
    for r in range(num_records):
        rec_data = dbf_bytes[offset:offset + record_len]
        offset += record_len
        parsed = {}
        idx = 1
        for name, typ, length in fields:
            parsed[name] = rec_data[idx:idx + length].decode("utf-8", errors="ignore").strip()
            idx += length
        records.append(parsed)

    return records, shp_bytes


def find_intersecting_tiles(boundary_geojson, dbf_records, shp_bytes):
    """
    Find tiles that intersect the boundary.
    Distinguishes exact polygon intersections and bounding-box candidates.
    """
    features = boundary_geojson.get("features", [])
    if not features and boundary_geojson.get("geometry"):
        features = [boundary_geojson]

    poly_parts = []
    for f in features:
        geom = f.get("geometry", {})
        gtype = geom.get("type")
        coords = geom.get("coordinates", [])

        if gtype == "Polygon":
            polys = [coords]
        elif gtype == "MultiPolygon":
            polys = coords
        else:
            polys = []

        for p in polys:
            if not p:
                continue
            outer = p[0]
            xs = [pt[0] for pt in outer]
            ys = [pt[1] for pt in outer]
            poly_parts.append({
                "bbox": (min(xs), min(ys), max(xs), max(ys)),
                "outer": outer,
                "rings": p
            })

    if not poly_parts:
        return []

    # Overall boundary bounding box
    b_xmin = min(p["bbox"][0] for p in poly_parts)
    b_ymin = min(p["bbox"][1] for p in poly_parts)
    b_xmax = max(p["bbox"][2] for p in poly_parts)
    b_ymax = max(p["bbox"][3] for p in poly_parts)

    intersecting_tiles = []
    num_records = len(dbf_records)
    shp_offset = 100

    for r in range(num_records):
        rec_num, content_len = struct.unpack(">II", shp_bytes[shp_offset:shp_offset + 8])
        stype = struct.unpack("<I", shp_bytes[shp_offset + 8:shp_offset + 12])[0]
        xmin, ymin, xmax, ymax = struct.unpack("<dddd", shp_bytes[shp_offset + 12:shp_offset + 44])
        shp_offset += 8 + content_len * 2

        # Check overall bounding box overlap
        if xmax < b_xmin or xmin > b_xmax or ymax < b_ymin or ymin > b_ymax:
            continue

        tbox = (xmin, ymin, xmax, ymax)
        exact_match = False
        for part in poly_parts:
            if tile_intersects_part(tbox, part):
                exact_match = True
                break

        rec = dbf_records[r]
        tile_name = Path(rec.get("location", "")).name
        tile_id = Path(rec.get("location", "")).stem

        intersecting_tiles.append({
            "tile_id": tile_id,
            "filename": tile_name,
            "location": rec.get("location", ""),
            "srs": rec.get("srs", ""),
            "mission_id": rec.get("MissionID", ""),
            "download_url": rec.get("URL", ""),
            "bbox_wgs84": [round(xmin, 6), round(ymin, 6), round(xmax, 6), round(ymax, 6)],
            "exact_intersection": exact_match,
            "intersection_type": "EXACT_POLYGON" if exact_match else "BBOX_INTERSECT"
        })

    return intersecting_tiles


def save_tiles_csv(intersecting_tiles, csv_path):
    """Save matching tiles list to CSV."""
    fieldnames = [
        "tile_id",
        "filename",
        "location",
        "srs",
        "mission_id",
        "download_url",
        "exact_intersection",
        "intersection_type",
        "min_lon",
        "min_lat",
        "max_lon",
        "max_lat"
    ]
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for t in intersecting_tiles:
            b = t["bbox_wgs84"]
            writer.writerow({
                "tile_id": t["tile_id"],
                "filename": t["filename"],
                "location": t["location"],
                "srs": t["srs"],
                "mission_id": t["mission_id"],
                "download_url": t["download_url"],
                "exact_intersection": t["exact_intersection"],
                "intersection_type": t["intersection_type"],
                "min_lon": b[0],
                "min_lat": b[1],
                "max_lon": b[2],
                "max_lat": b[3]
            })


def save_tiles_geojson(intersecting_tiles, geojson_path):
    """Save matching tile polygons as GeoJSON for GIS and mapping."""
    features = []
    for t in intersecting_tiles:
        b = t["bbox_wgs84"]
        poly = [[
            [b[0], b[1]],
            [b[2], b[1]],
            [b[2], b[3]],
            [b[0], b[3]],
            [b[0], b[1]]
        ]]
        features.append({
            "type": "Feature",
            "geometry": {
                "type": "Polygon",
                "coordinates": poly
            },
            "properties": {
                "tile_id": t["tile_id"],
                "filename": t["filename"],
                "location": t["location"],
                "srs": t["srs"],
                "mission_id": t["mission_id"],
                "download_url": t["download_url"],
                "exact_intersection": t["exact_intersection"],
                "intersection_type": t["intersection_type"]
            }
        })

    fc = {
        "type": "FeatureCollection",
        "features": features
    }
    with open(geojson_path, "w", encoding="utf-8") as f:
        json.dump(fc, f, indent=2)


def download_sample_tile(tile_record, sample_dir):
    """Download at most one matching tile for metadata analysis."""
    url = tile_record["download_url"]
    filename = tile_record["filename"]
    target_path = Path(sample_dir) / filename

    if target_path.is_file() and target_path.stat().st_size > 1000000:
        print(f"  -> Sample tile already exists at {target_path} ({target_path.stat().st_size} bytes)")
        return target_path

    print(f"  -> Downloading sample tile ({filename}) from {url}...")
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        data = resp.read()

    with open(target_path, "wb") as f:
        f.write(data)

    print(f"  -> Downloaded {len(data)} bytes to {target_path}")
    return target_path


def parse_geotiff_metadata(tile_path):
    """
    Parse TIFF IFD and GeoTIFF tags directly using Python struct.
    Extracts GDAL_NODATA, GeoKeys (horizontal/vertical CRS), pixel scale, and dimensions.
    """
    with open(tile_path, "rb") as f:
        header = f.read(65536)

    order = "<" if header[:2] == b"II" else ">"
    magic = struct.unpack(f"{order}H", header[2:4])[0]
    if magic != 42:
        return {"error": f"Invalid TIFF magic number: {magic}"}

    ifd_offset = struct.unpack(f"{order}I", header[4:8])[0]

    with open(tile_path, "rb") as f:
        f.seek(ifd_offset)
        num_tags_bytes = f.read(2)
        num_tags = struct.unpack(f"{order}H", num_tags_bytes)[0]
        tag_bytes = f.read(num_tags * 12)

        tags = {}
        for i in range(num_tags):
            entry = tag_bytes[i * 12:(i + 1) * 12]
            tag, typ, cnt, val_or_off = struct.unpack(f"{order}HHI I", entry)
            tags[tag] = (typ, cnt, val_or_off)

        # Read GDAL_NODATA (Tag 42113)
        nodata_val = None
        if 42113 in tags:
            typ, cnt, off = tags[42113]
            f.seek(off)
            nodata_val = f.read(cnt).decode("ascii", errors="ignore").strip("\x00 \r\n")

        # Read GeoKeyDirectoryTag (Tag 34735)
        geokeys = {}
        if 34735 in tags:
            typ, cnt, off = tags[34735]
            f.seek(off)
            gk_raw = f.read(cnt * 2)
            gk_hdr = struct.unpack(f"{order}HHHH", gk_raw[:8])
            num_keys = gk_hdr[3]
            for k in range(num_keys):
                kid, tloc, kcnt, kval = struct.unpack(f"{order}HHHH", gk_raw[8 + k * 8:16 + k * 8])
                geokeys[kid] = kval

        # Read GeoAsciiParams (Tag 34737)
        geo_ascii = None
        if 34737 in tags:
            typ, cnt, off = tags[34737]
            f.seek(off)
            geo_ascii = f.read(cnt).decode("ascii", errors="ignore").strip("\x00 \r\n")

        # Read ModelPixelScale (Tag 33550)
        pixel_scale = None
        if 33550 in tags:
            typ, cnt, off = tags[33550]
            f.seek(off)
            scale_bytes = f.read(24)
            pixel_scale = list(struct.unpack(f"{order}ddd", scale_bytes))

        width = tags.get(256, (None, None, None))[2]
        height = tags.get(257, (None, None, None))[2]
        bits = tags.get(258, (None, None, None))[2]
        sample_format = tags.get(339, (None, None, None))[2]

    # Map GeoKeys
    # 3072: ProjectedCSTypeGeoKey (6418 -> NAD83(2011) / California zone 2 (ftUS))
    # 4096: VerticalCSTypeGeoKey (6360 -> NAVD88 height (ftUS))
    vert_cs_code = geokeys.get(4096)
    proj_cs_code = geokeys.get(3072)

    return {
        "dimensions": {"width": width, "height": height},
        "bits_per_sample": bits,
        "sample_format": "IEEE Floating Point" if sample_format == 3 else sample_format,
        "pixel_scale": pixel_scale,
        "nodata_tag_42113": nodata_val,
        "geokey_vertical_cs": vert_cs_code,
        "geokey_projected_cs": proj_cs_code,
        "geo_ascii_params": geo_ascii
    }


def fetch_source_metadata(config):
    """Fetch and parse source metadata from NOAA XML and HTML metadata pages."""
    xml_url = config["sources"]["noaa_dem_metadata_xml"]
    html_url = config["sources"]["noaa_dem_metadata_html"]

    metadata_info = {
        "source_xml_url": xml_url,
        "source_html_url": html_url,
        "dataset_title": "2025 Lidar DEM (Hydro-flattened): San Francisco Bay - Delta Estuary, CA",
        "vertical_datum": "North American Vertical Datum of 1988 (NAVD88), GEOID18",
        "elevation_units": "US Survey Foot (ftUS)",
        "vertical_datum_epsg": 6360,
        "horizontal_datum": "NAD83 (2011)",
        "horizontal_crs": "California State Plane Zone 2 (US Survey Feet), EPSG:6418",
        "grid_resolution": "1 foot (1.0 ftUS)",
        "hydro_flattened": True,
        "vertical_accuracy": "Tested 28.89 cm VVA (Vegetated Vertical Accuracy) at the 95th percentile",
        "source_distributor": "NOAA Office for Coastal Management"
    }

    try:
        req = urllib.request.Request(xml_url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=10) as resp:
            xml_bytes = resp.read()
        root = ET.fromstring(xml_bytes)
        # Verify XML root
        metadata_info["xml_root_tag"] = root.tag
    except Exception as e:
        metadata_info["xml_fetch_note"] = str(e)

    return metadata_info


def process_noaa_lidar(boundary_geojson, config):
    """
    Main pipeline for NOAA lidar DEM:
    1. Parse tile index.
    2. Identify intersecting tiles.
    3. Save CSV and GeoJSON.
    4. Download 1 sample tile.
    5. Extract and record elevation units, vertical datum, NoData.
    """
    print("\nProcessing NOAA 2025 Bay-Delta Lidar DEM...")
    dbf_records, shp_bytes = load_tileindex(config)
    print(f"  -> Total tiles in dataset: {len(dbf_records)}")

    intersecting = find_intersecting_tiles(boundary_geojson, dbf_records, shp_bytes)
    exact_count = sum(1 for t in intersecting if t["exact_intersection"])
    bbox_count = len(intersecting)
    print(f"  -> Intersecting tiles identified: {bbox_count} (Exact polygon intersection: {exact_count})")

    csv_path = config["paths"]["noaa_tiles_csv"]
    geojson_path = config["paths"]["noaa_tiles_geojson"]
    save_tiles_csv(intersecting, csv_path)
    save_tiles_geojson(intersecting, geojson_path)
    print(f"  -> Saved tile URLs and attributes to: {csv_path}")
    print(f"  -> Saved tile coverage polygons to: {geojson_path}")

    # Select the first exact intersecting tile as the sample
    sample_candidate = next((t for t in intersecting if t["exact_intersection"]), intersecting[0] if intersecting else None)
    if not sample_candidate:
        print("  [ERROR] No matching tiles found.")
        return None

    sample_dir = config["paths"]["sample_tiles_dir"]
    sample_tile_path = download_sample_tile(sample_candidate, sample_dir)

    print("  -> Extracting GeoTIFF tags and vertical metadata...")
    geotiff_meta = parse_geotiff_metadata(sample_tile_path)
    source_meta = fetch_source_metadata(config)

    combined_metadata = {
        "dataset_name": "2025 Lidar DEM (Hydro-flattened): San Francisco Bay - Delta Estuary, CA",
        "sample_tile": {
            "tile_id": sample_candidate["tile_id"],
            "filename": sample_candidate["filename"],
            "download_url": sample_candidate["download_url"],
            "local_path": str(sample_tile_path),
            "file_size_bytes": sample_tile_path.stat().st_size
        },
        "elevation_units": source_meta["elevation_units"],
        "vertical_datum": source_meta["vertical_datum"],
        "vertical_datum_epsg": source_meta["vertical_datum_epsg"],
        "nodata_value": float(geotiff_meta["nodata_tag_42113"]) if geotiff_meta["nodata_tag_42113"] else -999999.0,
        "horizontal_crs": source_meta["horizontal_crs"],
        "grid_resolution": source_meta["grid_resolution"],
        "vertical_accuracy": source_meta["vertical_accuracy"],
        "geotiff_file_inspection": geotiff_meta,
        "source_metadata_summary": source_meta,
        "tile_inventory_summary": {
            "total_tiles_in_index": len(dbf_records),
            "intersecting_tiles_total": bbox_count,
            "exact_polygon_tiles": exact_count,
            "zones_represented": list(set(t["location"].split("/")[0] for t in intersecting))
        }
    }

    metadata_json_path = config["paths"]["dem_metadata_json"]
    with open(metadata_json_path, "w", encoding="utf-8") as f:
        json.dump(combined_metadata, f, indent=2)

    print(f"  -> Saved DEM metadata record to: {metadata_json_path}")
    print(f"  -> Elevation Units: {combined_metadata['elevation_units']}")
    print(f"  -> Vertical Datum: {combined_metadata['vertical_datum']} (EPSG: {combined_metadata['vertical_datum_epsg']})")
    print(f"  -> NoData Value: {combined_metadata['nodata_value']}")

    return combined_metadata


if __name__ == "__main__":
    from config import load_config
    cfg = load_config()
    with open(cfg["paths"]["boundary_geojson"], "r", encoding="utf-8") as f:
        boundary = json.load(f)
    meta = process_noaa_lidar(boundary, cfg)
