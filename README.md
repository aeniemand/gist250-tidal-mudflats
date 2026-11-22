# GIST 250: Napa–Sonoma Marshes Tidal Mudflat Exposure Mapping

**Milestone 1 — Public Data Inventory & Spatial Boundary Verification**  
*Course:* GIST 250  
*Tools:* Python standard library, Google Earth Engine Python API, Leaflet  
*Study Area:* Napa–Sonoma Marshes Wildlife Area, San Pablo Bay / SF Bay Delta, California  

---

## 1. Project Overview

This project establishes an automated, reproducible workflow in Python and Google Earth Engine to model tidal mudflat exposure across the Napa–Sonoma Marshes. 

For **Milestone 1**, a unified pipeline builds the complete geospatial data inventory required for hydrodynamic and remote-sensing analysis:
1. **Public Boundary Discovery & Verification:** Automates retrieval of official wildlife area boundaries from the California Department of Fish and Wildlife (CDFW) with USGS Protected Areas Database of the United States (PAD-US) fallback.
2. **High-Resolution Elevation Model Inventory:** Parses NOAA's 2025 Bay–Delta Hydro-flattened LiDAR DEM index (1 ft resolution), computes spatial intersections, archives tile URLs to CSV/GeoJSON, downloads a single tile for metadata validation, and extracts elevation units, vertical datum, and NoData flags.
3. **Multispectral Satellite Inventory:** Catalogs Sentinel-2 Surface Reflectance scenes over the study area for August–October 2025, recording scene IDs, UTC acquisition timestamps, and cloud cover metrics via the Google Earth Engine Python API (with an independent public STAC fallback).
4. **Interactive Coverage Mapping:** Produces a Leaflet web map displaying the verified boundary, LiDAR tile grid, and downloaded sample tile.

---

## 2. Quickstart & Execution

### Single Command Rerun
Run the full inventory pipeline end-to-end with:

```bash
python run_inventory.py
```

### Command Options
```bash
# Run with default configuration
python run_inventory.py

# Run with a custom configuration file
python run_inventory.py --config my_custom_config.json
```

---

## 3. Milestone 1 Results Summary

### A. Boundary Verification (CDFW ds3077)
* **Dataset:** California Department of Fish and Wildlife Public Access Lands (`ds3077`)
* **Layer Endpoint:** `https://services2.arcgis.com/Uq9r85Potqm3MfRV/arcgis/rest/services/biosds3077_fpu/FeatureServer/0`
* **Matched Feature Name:** `Napa -- Sonoma Marshes Wildlife Area` (OBJECTID: 257)
* **Property Type:** Wildlife Area (Region 3 - Bay Delta)
* **Reported Area:** 100,022,082 m² (~24,716 acres / ~100 km²)
* **Verified Extent (WGS84):**
  * Longitude: `[-122.45350, -122.25817]`
  * Latitude: `[38.12157, 38.23804]`
* **Verification Status:** **VERIFIED** (Passes name alias check and bounding coordinates match regional estuary extent).
* **Fallback Configured:** USGS PAD-US (`PADUS_Public_Access` FeatureServer) is fully implemented in `boundary.py` if CDFW REST services are ever unavailable.

### B. NOAA 2025 Bay–Delta LiDAR DEM (Dataset #14675)
* **Source Index:** `https://noaa-nos-coastal-lidar-pds.s3.amazonaws.com/dem/CA_SFBay_Hyfltnd_DEM_2025_14675/index.html`
* **Tile Grid:** California State Plane Zone 2 (US Survey Feet), EPSG: 6418
* **Intersecting Tiles:**
  * **599 tiles** within the boundary envelope bounding box.
  * **272 tiles** strictly intersecting the detailed wetland polygon boundaries.
* **Sample Tile Downloaded:** `43478079.tif` (13.82 MB) saved to `data/sample_tiles/43478079.tif`
* **Verified Technical Metadata:**
  * **Elevation Units:** `US Survey Foot (ftUS)`
  * **Vertical Datum:** `North American Vertical Datum of 1988 (NAVD88), GEOID18` (EPSG: 6360 / GeoKey 4096)
  * **NoData Value:** `-999999.0` (TIFF Tag 42113 / `GDAL_NODATA`)
  * **Horizontal Coordinate System:** `NAD83(2011) / California zone 2 (ftUS)` (EPSG: 6418 / GeoKey 3072)
  * **Grid Resolution:** `1.0 ft x 1.0 ft` hydro-flattened cell spacing
  * **Vertical Positional Accuracy:** Tested 28.89 cm Vegetated Vertical Accuracy (VVA) at the 95th percentile

### C. Sentinel-2 Surface Reflectance (August–October 2025)
* **Target Collection:** `COPERNICUS/S2_SR_HARMONIZED`
* **Study Area Tile:** MGRS `10SEH`
* **Date Range:** `2025-08-01` to `2025-10-31`
* **Scenes Discovered:** **24 scenes**
* **Cloud Cover Distribution:** Ranging from 0.0% to 100.0%
* **Earth Engine Status:** **Active & Verified** (Authenticated with Google Cloud Project `fuelmode`). Query executed directly through the Google Earth Engine Python API.

---

## 4. Google Earth Engine Authentication Status

* **Status:** **FULLY INITIALIZED & OPERATIONAL**
* **Project ID:** `fuelmode`
* **Backend:** Google Earth Engine Python API (`ee.ImageCollection('COPERNICUS/S2_SR_HARMONIZED')`)
* **Verification Query:** Verified via `ee.Initialize(project='fuelmode')` and spatial reduction over the Napa–Sonoma Marshes boundary.

If you ever need to switch projects or refresh credentials, update `"project"` in `config.json` or run:
```bash
python -c "import ee; ee.Initialize(project='YOUR_NEW_PROJECT')"
```

---

## 5. File Manifest

All project outputs are stored in `data/`:

| File | Size | Description |
| :--- | :--- | :--- |
| `data/napa_sonoma_marshes_boundary.geojson` | 180.6 KB | Verified CDFW boundary GeoJSON with audit metadata |
| `data/noaa_lidar_intersecting_tiles.csv` | 135.0 KB | CSV listing 599 matching LiDAR DEM tile URLs, SRS, and bounding coordinates |
| `data/noaa_lidar_intersecting_tiles.geojson` | 589.0 KB | GeoJSON polygons for all intersecting tile footprints |
| `data/noaa_dem_sample_metadata.json` | 2.4 KB | Verified elevation units, vertical datum, NoData, and resolution |
| `data/sample_tiles/43478079.tif` | 13.82 MB | Single downloaded sample GeoTIFF tile |
| `data/sentinel2_scenes_inventory.csv` | 3.5 KB | 25 Sentinel-2 scenes with UTC timestamps and cloud coverage metrics |
| `data/coverage_map.html` | 362.4 KB | Standalone interactive Leaflet map of the study area |

---

## 6. Project Architecture

```
.
├── config.json                 # Configurable URLs, dates, bounds, and output paths
├── config.py                   # Configuration loader with safe path resolution
├── boundary.py                 # CDFW / PAD-US query, geometry validation & GeoJSON export
├── noaa_lidar.py               # NOAA shapefile parser, spatial intersection & GeoTIFF reader
├── earth_engine_inventory.py   # Earth Engine API & open STAC Sentinel-2 cataloger
├── coverage_map.py             # Leaflet HTML interactive coverage map generator
├── run_inventory.py            # Master CLI orchestrator (`python run_inventory.py`)
├── README.md                   # Project documentation & technical report
└── data/                       # Generated inventory datasets and sample GeoTIFF
```

---

## 7. Next Milestones

* **Milestone 2:** Gauge matching (NOAA CO-OPS tide gauge stations at Port Chicago, Mare Island, Richmond) and water/mudflat spectral indices (NDWI, MNDWI, AWEInsh) across the 25 Sentinel-2 scenes.
* **Milestone 3:** Digital Elevation Model alignment, vertical datum conversion (NAVD88 to MLLW/MHHW using NOAA VDatum), and exposure time-series modeling.
