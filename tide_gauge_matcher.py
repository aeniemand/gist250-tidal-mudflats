"""
Dual NOAA CO-OPS Tide Gauge Matcher for Sentinel-2 Overpasses.
Integrates:
1. Station 9414863: Richmond (San Pablo Bay Entrance / Seaward Boundary)
2. Station 9415144: Port Chicago (Suisun Bay / Delta Landward Boundary)

Calculates the estuarine hydraulic slope and localized interpolated water level
at the Napa-Sonoma Marshes for all 24 Sentinel-2 overpasses.
"""

import csv
import json
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from config import load_config


def fetch_noaa_water_levels_for_date(station_id, yyyymmdd, datum="NAVD"):
    """
    Fetch 6-minute verified water levels for a specific date from NOAA CO-OPS.
    """
    url = (
        f"https://api.tidesandcurrents.noaa.gov/api/prod/datagetter?"
        f"begin_date={yyyymmdd}&end_date={yyyymmdd}&station={station_id}&"
        f"product=water_level&datum={datum}&time_zone=gmt&units=english&"
        f"application=GIST250_MudflatExposure&format=json"
    )
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.urlopen(req, timeout=12) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return data.get("data", [])
    except Exception as e:
        print(f"  [WARN] Failed to fetch NOAA station {station_id} for {yyyymmdd}: {e}")
        return []


def match_scenes_to_dual_tides(scenes_csv_path, output_csv_path):
    """
    Match each Sentinel-2 overpass to both Richmond and Port Chicago water levels,
    computing the localized hydraulic gradient.
    """
    with open(scenes_csv_path, "r", encoding="utf-8") as f:
        scenes = list(csv.DictReader(f))

    print(f"\nMatching {len(scenes)} Sentinel-2 scenes to Dual NOAA Tide Stations:")
    print("  * Seaward: Station 9414863 (Richmond / San Pablo Bay)")
    print("  * Landward/Delta: Station 9415144 (Port Chicago / Suisun Bay)")

    cache_richmond = {}
    cache_port_chicago = {}
    matched_results = []

    for s in scenes:
        dt_str = s["acquisition_time_utc"]
        dt = datetime.fromisoformat(dt_str)
        yyyymmdd = dt.strftime("%Y%m%d")

        if yyyymmdd not in cache_richmond:
            cache_richmond[yyyymmdd] = fetch_noaa_water_levels_for_date("9414863", yyyymmdd, datum="NAVD")
        if yyyymmdd not in cache_port_chicago:
            cache_port_chicago[yyyymmdd] = fetch_noaa_water_levels_for_date("9415144", yyyymmdd, datum="NAVD")

        rec_r = cache_richmond[yyyymmdd]
        rec_pc = cache_port_chicago[yyyymmdd]

        if not rec_r or not rec_pc:
            continue

        def get_closest(records):
            return min(records, key=lambda r: abs((datetime.strptime(r["t"], "%Y-%m-%d %H:%M").replace(tzinfo=timezone.utc) - dt).total_seconds()))

        closest_r = get_closest(rec_r)
        closest_pc = get_closest(rec_pc)

        wl_richmond = float(closest_r["v"])
        wl_port_chicago = float(closest_pc["v"])

        # Spatial Interpolation: Napa-Sonoma Marshes center is geographically between
        # Richmond (weight ~0.55) and Port Chicago (weight ~0.45) along the Carquinez hydrodynamic axis
        wl_napa_interpolated = round((wl_richmond * 0.55) + (wl_port_chicago * 0.45), 3)
        delta_head_ft = round(wl_port_chicago - wl_richmond, 3)

        # Tide stage
        idx_r = rec_r.index(closest_r)
        stage = "Steady"
        if idx_r > 0:
            diff = wl_richmond - float(rec_r[idx_r - 1]["v"])
            if diff > 0.02:
                stage = "Flood (Rising)"
            elif diff < -0.02:
                stage = "Ebb (Falling)"

        matched_results.append({
            "scene_id": s["scene_id"],
            "acquisition_time_utc": dt_str,
            "cloud_cover_percentage": float(s["cloud_cover_percentage"]) if s["cloud_cover_percentage"] else 0.0,
            "water_level_napa_interpolated_ft": wl_napa_interpolated,
            "water_level_richmond_navd88_ft": wl_richmond,
            "water_level_port_chicago_navd88_ft": wl_port_chicago,
            "delta_head_ft": delta_head_ft,
            "water_level_mllw_ft": round(wl_napa_interpolated + 3.12, 3),
            "tide_stage": stage,
            "tide_observation_time_utc": closest_r["t"],
            "richmond_qc": closest_r.get("q", "v"),
            "port_chicago_qc": closest_pc.get("q", "v")
        })

    # Rank by interpolated local Napa water level
    matched_results.sort(key=lambda x: x["water_level_napa_interpolated_ft"])
    for rank, item in enumerate(matched_results, start=1):
        item["tide_rank"] = rank

    fieldnames = [
        "tide_rank",
        "scene_id",
        "acquisition_time_utc",
        "cloud_cover_percentage",
        "water_level_napa_interpolated_ft",
        "water_level_richmond_navd88_ft",
        "water_level_port_chicago_navd88_ft",
        "delta_head_ft",
        "water_level_mllw_ft",
        "tide_stage",
        "tide_observation_time_utc",
        "richmond_qc",
        "port_chicago_qc"
    ]
    with open(output_csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(matched_results)

    print(f"  -> Successfully matched {len(matched_results)} scenes across dual tide gauges.")
    print(f"  -> Saved matched dual-gauge records to: {output_csv_path}")
    print(f"  -> Lowest Local Tide:  {matched_results[0]['water_level_napa_interpolated_ft']} ft NAVD88 ({matched_results[0]['acquisition_time_utc'][:10]})")
    print(f"  -> Highest Local Tide: {matched_results[-1]['water_level_napa_interpolated_ft']} ft NAVD88 ({matched_results[-1]['acquisition_time_utc'][:10]})")

    return matched_results


if __name__ == "__main__":
    cfg = load_config()
    in_csv = cfg["paths"]["sentinel2_inventory_csv"]
    out_csv = cfg["paths"]["output_dir"] / "sentinel2_tide_matched_scenes.csv"
    match_scenes_to_dual_tides(in_csv, out_csv)
