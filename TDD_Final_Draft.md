# GIST 250: Technical Design Document (TDD)
## Automated Multi-Source Mapping of Intertidal Mudflat Exposure Across the Napa–Sonoma Marshes

**Project Title:** Automated Multi-Source Mapping of Intertidal Mudflat Exposure Across the Napa–Sonoma Marshes Using NOAA CO-OPS Telemetry, 1-ft Bare-Earth LiDAR, and Multi-Temporal Sentinel-2 Fusion  
**Author(s):** [Student Name — GIST 250]  
**Date:** December 7, 2026  
**Repository / Code Link:** [https://github.com/aeniemand/gist250-tidal-mudflats](https://github.com/aeniemand/gist250-tidal-mudflats)  
**Interactive Prototype:** `dashboard_v2.py` → `data/dashboard_v2.html` (served locally via `http://localhost:8080/data/dashboard_v2.html`)

Note on Template Alignment: This final-draft TDD follows the GIST 250 Technical Design Document template and reflects the completed Dashboard v2.0 architecture, 4-check validation suite, and multi-year (2016–2025) Topo-Spectral habitat mosaic. Sections 1–9 and the concluding AI Disclosure are structured for direct review and editing in Google Docs.

---

## 1. Executive Summary & Problem Definition

### 1.1 Project Rationale
Intertidal mudflats in San Francisco Bay's northern estuary provide primary foraging habitat for migratory Pacific Flyway shorebirds, dissipate wave energy against perimeter flood levees, and regulate sediment accretion across former commercial salt evaporation ponds. Within the **100.02 km² (24,716-acre) Napa–Sonoma Marshes Wildlife Area (CDFW Region 3, `ds3077`)**, over 80% of historic tidal marsh was previously diked and laser-leveled for salt production before phased levee breaches began restoring tidal exchange between **1995 and 2017** (while seven managed ponds remain actively diked for diving and dabbling ducks).

Because restored salt pond beds are extraordinarily flat, water-level shifts of just a few inches expose or drown hundreds of acres of mudflat. Monitoring this zone with static GIS maps or isolated optical satellite snapshots fails for three reasons:
1. **Steep Hypsometric Sensitivity:** LiDAR elevation slicing reveals that **55% of connected mudflat habitat (812.6 acres)** sits inside a narrow **11-inch vertical band (+3.3 to +3.9 ft NAVD88)**.
2. **Estuarine Slope & Storm Surge:** Napa–Sonoma Marshes sits between San Pablo Bay and Carquinez Strait without an interior NOAA tide gauge; water levels diverge by up to **1.04 ft** from the seaward Richmond gauge, and winter Atmospheric Rivers / coastally trapped Kelvin waves add **+0.5 to +1.2 ft** of Non-Tidal Residual (NTR) storm setup above predicted tide tables.
3. **Optical Ambiguity in Turbid Water:** Sentinel-2 captures scenes only every 5 days near ~11:00 AM local time and regularly misclassifies wind-suspended sediment plumes and wet shoreline mud as dry exposed flat (`R² = 0.41–0.43` vs. water level).

### 1.2 Primary Spatial Research Question
**"How does the spatial extent and elevation distribution of exposed intertidal mudflats across the Napa–Sonoma Marshes vary across real mixed semidiurnal tides and storm-surge anomalies (+1.5 to +6.5 ft NAVD88), and how accurately can 20-meter Sentinel-2 spectral indices be fused with 1-foot bare-earth LiDAR and dual-gauge NOAA telemetry to track both short-term tidal exposure windows and 2016–2025 marsh-mudflat restoration trends?"**

### 1.3 Target Study Area
- **Macro Geographic Extent:** Northern San Pablo Bay, Napa River estuary, and Carquinez Strait corridor, California, USA.
- **Localized Prototype Boundary:** **Napa–Sonoma Marshes Wildlife Area (CDFW `ds3077`)**, spanning approximately `[-122.45350°W, 38.12157°N]` to `[-122.25817°W, 38.23804°N]` (**100.02 km²**).
- **Temporal Boundary:**
  - **2016–2025 Decadal Habitat Mosaic:** 12 cloud-free (`< 0.05%` cloud cover) Sentinel-2 L2A acquisitions spanning June 2016 through October 2025, matched to real historical 6-minute NOAA water levels.
  - **2025 Intensive Validation Window:** 24 Sentinel-2 overpasses (August–October 2025) and 29 growing-season scenes (May–October 2025) for gauge, optical, waterline, and vegetation validation.
  - **Live Operational Telemetry Window:** Real-time 6-minute NOAA CO-OPS observations plus 48-hour astronomical predictions (demonstrated on December 4, 2026).

### 1.4 Scope & System Boundaries

#### In-Scope
- **Geographic Extent:** Complete 100.02 km² CDFW `ds3077` boundary plus three regional NOAA tide gauge stations: Richmond (`#9414863`), Port Chicago (`#9415144`), and independent holdout validation gauge Martinez (`#9415102`).
- **Core Spatial Operations:**
  - Automated ArcGIS REST API boundary extraction and statewide NOAA LiDAR tile footprint intersection (599 intersecting tiles from 16,260; 272 exact wetland overlap).
  - Dual-gauge estuarine interpolation (`WL_Napa = 0.55 * Richmond + 0.45 * Port Chicago`) and live 6-minute Non-Tidal Residual (`NTR = Observed - Predicted`) calculation.
  - Continuous `0.1 ft` LiDAR hypsometric inundation slicing across 6 vertical tiers (`Tier 1 < 3.2 ft` through `Tier 6 >= 5.6 ft NAVD88`) at native `20 m` mapping resolution.
  - Multi-year (2016–2025) Earth Engine Topo-Spectral habitat fusion (`DEM + MSAVI + MNDWI`) across 5 classes with vegetated-levee preservation and dynamic mudflat tier overlay.
  - Four quantitative validation checks (`validate_pipeline.py`).
- **Target Outputs:** Reproducible Python scripts (`dashboard_v2.py`, `validate_pipeline.py`, `tide_gauge_matcher.py`, `mudflat_classification.py`, `noaa_lidar.py`, `boundary.py`), standalone portable HTML/JS dashboard (`data/dashboard_v2.html`, `2.22 MB`), structured CSV/JSON datasets, 17-slide presentation decks, and this TDD.
- **Data Pipeline Scale:** Regional 100 km² wetland complex combining local GeoJSON/CSV summaries (`~3.4 MB` total data footprint) with on-demand Google Earth Engine XYZ map tiles.

#### Out-of-Scope (Explicit Non-Goals)
- **Excluded Capabilities:** Native mobile app deployment, multi-user cloud authentication/databases, and automated agency alert dispatch.
- **Unsupported Data Extents:** Multi-decadal pre-Sentinel-2 Landsat archives (prior to 2015), continuous statewide California coastal execution in the local prototype, and direct subtidal bathymetry beneath hydro-flattened water surfaces.
- **Future Enhancements:** 2D/3D hydrodynamic finite-element modeling (Delft3D/EFDC), sediment core accretion modeling (USGS 2D WARMER), and managed-vs-breached pond hydraulic separation (detailed in Section 8.3).

---

## 2. Spatial Data Architecture & Catalog

| Dataset Name | Source / Provider | Format | Spatial / Temporal Resolution | Access Method |
| :--- | :--- | :--- | :--- | :--- |
| **CDFW Public Access Lands (`ds3077`)** | California Dept. of Fish & Wildlife (BIOS) | GeoJSON (WGS84) | 1:24,000 vector polygon / Current | ArcGIS REST API (`biosds3077_fpu`), cached locally |
| **NOAA 2025 Bay–Delta Hydro-Flattened LiDAR DEM** | NOAA Office for Coastal Management (OCM) | Cloud Optimized GeoTIFF (COG) + Tile Index | 1.0 ftUS horizontal; 28.89 cm VVA (95th pct) / 2025 | NOAA AWS S3 PDS (`CA_SFBay_Hyfltnd_DEM_2025_14675`) & GeoPackage/GeoJSON tile index |
| **USGS 3DEP 1-Meter Seamless DEM** | U.S. Geological Survey / GEE | Cloud ImageCollection (`USGS/3DEP/1m`) | 1.0 m (~3.28 ft) bare-earth / Seamless mosaic | Google Earth Engine Python API (XYZ tile IDs) |
| **NOAA CO-OPS 6-Minute Tide Telemetry** | NOAA Center for Operational Oceanographic Products | JSON / CSV (`NAVD` datum, English ft, GMT) | Point stations (`#9414863`, `#9415144`, `#9415102`) / 6-min live + 48-hr forecast | NOAA CO-OPS Data Retrieval REST API (`predictions` & `water_level`) |
| **Sentinel-2 L2A Surface Reflectance** | ESA / Copernicus Program | Harmonized Multi-band Raster (`COPERNICUS/S2_SR_HARMONIZED`) | 10 m VNIR (`B3, B4, B8`), 20 m SWIR (`B11`) / 12 dates (2016–2025) & 29-scene stack | Google Earth Engine Python API (cloud XYZ tiles & zonal reductions) |
| **Site Restoration & Breach Chronology** | CDFW / USGS / Student-curated Pond Map | Static Reference Map (`1995–2017` breaches & managed ponds) | Pond-level breach attribution (`2A, 3, 4, 5, 910, WASH, CRYS, CULL, 6A`) | Local metadata attribution integrated in View 2 |

### 2.1 Data Storage & Formats
- **Lightweight Web Vectors (`GeoJSON`):** Study boundary (`data/napa_sonoma_marshes_boundary.geojson`, `180.6 KB`), intersecting LiDAR tile footprints (`data/noaa_lidar_intersecting_tiles.geojson`, `589.0 KB`), and 6-tier hypsometric inundation vectors (`data/classified_mudflat_hypsometric_tiers.geojson`, `375.3 KB`) are stored in WGS84 GeoJSON rather than multi-file Esri Shapefiles so they embed directly into the single-file Leaflet dashboard (`data/dashboard_v2.html`, `2.22 MB`) without needing a GIS server.
- **Auditable Tabular & Metadata Ledgers (`CSV` & `JSON`):** Scene-tide pairings (`data/sentinel2_tide_matched_scenes.csv`), continuous hypsometric curve tables (`data/tide_exposure_curve.csv`), NOAA sample GeoTIFF tags (`data/noaa_dem_sample_metadata.json`), and all four validation metrics (`data/validation_metrics.json`) use UTF-8 CSV/JSON for transparent verification using Python's standard library.
- **Cloud-Native Elevation & Classification Tiles (`COG` + `GEE XYZ Tiles`):** Full-resolution 1 m 3DEP elevation, 315°/45° hillshade, and 12-date `20 m` Topo-Spectral habitat mosaics are computed server-side in Google Earth Engine and streamed via XYZ map tiles rather than bloating client-side vector payloads.

### 2.2 Data Preprocessing & Cleaning Requirements
- **Vertical Datum Alignment:** Every elevation and water-level dataset is standardized to **NAVD88 (GEOID18)** in US Survey Feet (`EPSG:6360`). 3DEP elevation rasters (`meters`) are multiplied by `3.28084` to match NOAA CO-OPS `datum=NAVD` telemetry. Coastal MLLW reference values are computed dynamically as `MLLW = NAVD88 + 3.12 ft`.
- **Horizontal CRS Alignment:** NOAA 2025 LiDAR tiles arrive in **California State Plane Zone 2 (US Survey Feet, `EPSG:6418`)** while web mapping layers (`Leaflet`, Sentinel-2 GeoJSON) use **WGS84 (`EPSG:4326`)**. Tile bounds and wetland intersections were reprojected and verified cleanly across all 599 candidate tiles.
- **NoData & Hydro-Flattening Handling:** GeoTIFF Tag 42113 (`GDAL_NODATA = -999999.0`) is masked out prior to vertical statistics. NOAA hydro-flattening holds permanent open water flat at the flight-epoch tide (`+3.0–3.5 ft`), so channels below `+1.5 ft` are explicitly flagged as masked/subtidal rather than misread as true bottom bathymetry.
- **Optical & Tide Quality Control:** Habitat mosaic scenes were screened to `< 0.05%` cloud contamination across the `100 km²` polygon; Sentinel-2 surface reflectance bands (`B4`, `B8`) are scaled by `0.0001` prior to calculating `MSAVI`; and the August 11, 2025 wind-turbidity spike (`3,064.75 ac` optical vs. `1,235.37 ac` LiDAR) is explicitly flagged as an outlier in calibration charts and tables rather than deleted.

---

## 3. Tooling & Innovation Justification (Course Tooling Integration)

### 3.1 Course Tool & Framework Selection
To avoid brittle manual desktop workflows, this project combines four core technologies:
1. **Google Earth Engine (GEE) Python API:** Executes distributed cloud raster math (`MSAVI`, `MNDWI`, `USGS/3DEP/1m` fusion, `315°/45°` hillshade, and multi-date area reductions) and generates pre-styled XYZ tile endpoints for the browser dashboard.
2. **Antigravity AI Agent Workspace:** Used during development to scaffold modular Python scripts (`dashboard_v2.py`, `validate_pipeline.py`), automate NOAA CO-OPS HTTP harvesting, run headless browser DOM/console verification checks, and generate companion presentation artifacts.
3. **Zero-Dependency Python Standard Library Core:** Uses `urllib.request`, `json`, `csv`, `math`, and `struct` for NOAA telemetry ingestion, harmonic constituent modeling (`M2, S2, N2, K1, O1, P1, M4`), and GeoTIFF tag parsing—avoiding heavy `GDAL`/`conda` environment lock-in.
4. **Browser-Native Interactive Visualization (`Leaflet.js` + `Chart.js`):** Compiles everything into a self-contained HTML application (`data/dashboard_v2.html`) supporting instant `0.1 ft` inundation scrubbing, 48-hour NOAA storm-surge simulation, 12-date mosaic switching, and interactive overlays.

### 3.2 Comparative Advantage & Innovation
In traditional desktop GIS (ArcGIS Pro / QGIS), intersecting 599 high-density coastal LiDAR tiles, downloading 29 multi-band Sentinel-2 scenes (`> 20 GB`), matching 6-minute gauge timestamps manually, and re-exporting separate mudflat rasters for every `0.1 ft` tidal increment (`+1.5` to `+6.5 ft` = 51 tide steps) would take days of manual effort and yield static snapshots. By pushing raster math and multi-date reductions to Google Earth Engine while embedding empirical LiDAR hypsometry + live NOAA CO-OPS feeds into a single interactive HTML compiler (`dashboard_v2.py`), a stakeholder can scrub through any 6-minute tidal step, inject custom NTR storm surge or SLR offsets, and toggle mudflat exposure tiers directly over any 2016–2025 satellite classification in seconds.

### 3.3 Agentic Pipeline Architecture
During GIST 250 development, Antigravity operated as a **human-in-the-loop coding and verification assistant**:
- **Automated Tasks:** Querying NOAA REST endpoints (`#9414863`, `#9415144`, `#9415102`), generating GEE raster classification expressions, verifying JS syntax with `node --check`, running headless Edge browser verification for zero console/layout errors, and compiling validation figures.
- **Human-in-the-Loop Guardrails:** Domain truth was enforced manually by the researcher—catching an initial AI-invented `R² = 0.94` claim, rejecting coarse `60 m` vector shortcuts, supplying the authentic `1995–2017` pond breach history map, diagnosing why vegetated high levees (`> 7 ft`) were turning grey, and requiring independent holdout gauge testing (`#9415102`).

---

## 4. System Architecture & Processing Pipeline

```text
[ External Cloud & REST APIs ]
  ├── CDFW ArcGIS REST (ds3077 boundary)
  ├── NOAA CO-OPS 6-Min API (#9414863 Richmond, #9415144 Port Chicago, #9415102 Martinez)
  ├── NOAA OCM AWS S3 2025 LiDAR Index & GeoTIFF Metadata
  └── Google Earth Engine (USGS/3DEP/1m + COPERNICUS/S2_SR_HARMONIZED)
           │
           ▼
┌──────────────────────────────────────────────────────────┐
│ 1. Spatial Ingestion & Datum Standardization (Python)    │
│   • boundary.py & noaa_lidar.py -> 599 tiles, NAVD88     │
│   • Dual-gauge 6-min fetch & 48-hr forecast + NTR        │
│   • _lookup_historical_napa_tide() at 19:06 UTC scenes   │
└──────────┬───────────────────────────────────────────────┘
           │
           ▼
┌──────────────────────────────────────────────────────────┐
│ 2. Cloud Raster Fusion & Validation (GEE + Python)       │
│   • 0.1 ft hypsometric slicing & 20m MMU tier vectors    │
│   • 12-date DEM + MSAVI + MNDWI fusion & zonal areas     │
│   • validate_pipeline.py -> 4 empirical QA/QC checks     │
└──────────┬───────────────────────────────────────────────┘
           │
           ▼
┌──────────────────────────────────────────────────────────┐
│ 3. Dashboard Compiler & Web Prototype (dashboard_v2.py)  │
│   • Embeds GeoJSONs, live NOAA curves, 12 GEE tile URLs  │
│   • Outputs standalone data/dashboard_v2.html (2.22 MB)  │
│   • Renders View 1 (Simulator), View 2 (Mosaic), View 3  │
└──────────────────────────────────────────────────────────┘
```

### 4.1 Technical Stack & Computational Platforms
- **Orchestration & Data Processing:** Python 3.14 standard library (`urllib.request`, `json`, `csv`, `math`, `datetime`, `pathlib`) + `earthengine-api` (`ee`).
- **Cloud Raster Compute:** Google Earth Engine (`project="fuelmode"`).
- **Frontend Mapping & Telemetry UI:** HTML5/CSS3, vanilla JavaScript (ES6), Leaflet.js (interactive layers, opacity/tint overlays, legends), and Chart.js (synchronized 6-minute dual-axis hydrographs and optical vs. LiDAR `{x, y}` scatter/calibration plots).
- **Validation & Reporting:** `validate_pipeline.py` (metrics JSON + SVG plots), `build_presentation.py` (17-slide HTML/PDF deck + Google Slides via `gslides`), and `gdocs` for this TDD.

### 4.2 Data Flow & System Architecture
1. **Boundary & Elevation Conditioning:** `boundary.py` retrieves CDFW `ds3077` geometry (`data/napa_sonoma_marshes_boundary.geojson`), and `noaa_lidar.py` intersects 16,260 statewide NOAA LiDAR tile footprints to 599 intersecting tiles (`272` exact wetland overlap), inspecting GeoTIFF metadata tags into `data/noaa_dem_sample_metadata.json`.
2. **Real-Time & Historical Tidal Telemetry:** Inside `dashboard_v2.py`, `fetch_noaa_telemetry_window()` pulls 6-minute `predictions` and `water_level` from NOAA CO-OPS (`datum=NAVD`, UTC) for today + 48 hours across Richmond (`9414863`) and Port Chicago (`9415144`), computing localized Napa levels (`0.55 * Richmond + 0.45 * Port Chicago`), live NTR (`Observed - Predicted`), and a harmonic fallback (`predict_tide_at_datetime()`) for custom dates outside the live NOAA window.
3. **Cloud Topo-Spectral Processing:** `generate_earth_engine_tiles()` builds 3DEP `1m` DEM elevation (`dem_ft`) + `315°/45°` hillshade tiles for View 3, and processes 12 cloud-free Sentinel-2 scenes (`2016-06-24` through `2025-10-20`) for View 2—pairing each overpass with its true historical NOAA tide via `_lookup_historical_napa_tide()`, computing class acreages in Earth Engine (`pixelArea()`), and returning pre-rendered XYZ tile URLs.
4. **Standalone Compilation:** `dashboard_v2.py` serializes all JSON geometries, NOAA 6-minute telemetry arrays, validation charts, and Earth Engine tile URLs directly into `data/dashboard_v2.html`.

### 4.3 Automation & Agentic Execution Flow
Running `python dashboard_v2.py` regenerates the complete end-to-end dashboard automatically: refreshing live NOAA CO-OPS observations and 48-hour predictions, resolving historical overpass tides, querying updated Earth Engine Map IDs/XYZ tokens across all 12 dates + LiDAR overlays, rebuilding Panel 1–3 telemetry/calibration views, and writing `data/dashboard_v2.html`. Downstream validation (`python validate_pipeline.py`) refreshes `data/validation_metrics.json` independently from saved gauge, curve, and Sentinel-2 datasets.

---

## 5. Analytical Methodology & Spatial Algorithms

### 5.1 Core Analytical Workflow

1. **Estuarine Dual-Gauge Interpolation & Storm Surge Extraction:**  
   Because Napa–Sonoma Marshes lies hydrodynamically between San Pablo Bay and Carquinez Strait (with no interior NOAA tide station), local water surface elevation at timestamp `t` (NAVD88 ft) is interpolated as:
   `WL_Napa(t) = 0.55 * WL_Richmond(t) + 0.45 * WL_PortChicago(t)`  
   Non-Tidal Residual (storm surge + coastally trapped Kelvin wave setup) is derived at every 6-minute interval as:
   `NTR(t) = WL_Observed(t) - WL_Predicted(t)`  
   The daily low-tide foraging exposure window is computed across all 240 six-minute steps (`24 hrs`) as total hours where `WL_Total <= +3.8 ft NAVD88`.

2. **Continuous `0.1 ft` Hypsometric Inundation Slicing (View 1):**  
   Empirical LiDAR bare-earth elevation anchors (`+1.5 ft` → `1,650.0 ac` down to `+6.5 ft` → `0.0 ac`) drive monotonic piecewise-linear interpolation (`interpolate_mudflat_acres(wl_navd88)`), allowing sliders and 6-minute playback to evaluate inundation at `0.1 ft` increments across 6 geomorphic elevation tiers (`Tier 1 < 3.2'`, `Tier 2: 3.2–3.8'`, `Tier 3: 3.8–4.4'`, `Tier 4: 4.4–5.0'`, `Tier 5: 5.0–5.6'`, `Tier 6 >= 5.6'`).

3. **20 m Topo-Spectral Habitat Fusion Across 12 Dates (View 2):**  
   To prevent brownish autumn pickleweed (*Salicornia pacifica*) and vegetated high berms from collapsing into bare mud or upland levee classes, Sentinel-2 `MSAVI` (10 m VNIR `B4, B8`) and `MNDWI` (20 m SWIR `B3, B11`) are fused with `dem_ft` inside GEE:
   - **Class 4 — Emergent Marsh & Vegetated Berms:** `MSAVI >= 0.18 OR (DEM >= 5.0' AND MNDWI < 0.05 AND MSAVI >= 0.08)`
   - **Class 1 — Subtidal & Flooded Channels:** `(MNDWI > 0.0 AND DEM < 4.5' AND NOT Marsh) OR (DEM < 1.5' AND MNDWI > -0.15 AND NOT Marsh)`
   - **Class 2 — Shallow Pannes & Wet Pond Beds:** `-0.04 < MNDWI <= 0.05 AND DEM < 5.0' AND NOT (Subtidal OR Marsh)`
   - **Class 3 — Intertidal Mudflat & Exposed Pond Floors:** `2.0 <= DEM < 5.0' AND -0.25 < MNDWI <= 0.0 AND NOT (Subtidal OR Pannes OR Marsh)`
   - **Class 5 — Bare Levee Crests & Roads:** `DEM > 7.0' AND NOT Marsh` (`MSAVI < 0.08`)  
   In View 2, users can also check `#chkMosaicMudflatOverlay` ("Overlay Dynamic Mudflat Exposure Tiers on Habitat") to superimpose View 1's semi-transparent LiDAR inundation tiers directly over any historical mosaic date and compare live tidal exposure vs. spectral classification.

4. **Micro-Topographic LiDAR & Hillshade Inspection (View 3):**  
   Displays the seamless 1-meter USGS 3DEP DEM (`-3 to +10 ft NAVD88`) blended with `315°` azimuth / `45°` altitude hillshade beneath NOAA's 2025 `1.0 ftUS` (`EPSG:6418`) tile index (`599` candidate tiles, `272` exact overlap), paired with an explicit `#view3LidarCard` summarizing vertical accuracy (`28.89 cm VVA`) and hydro-flattening behavior.

5. **Four-Check Independent Validation Suite (`validate_pipeline.py`):**  
   Verifies hydrodynamic gauge weighting against hidden middle station Martinez (`#9415102`), quantifies raw optical bias against the LiDAR hypsometric curve (`R²`), compares Sentinel-2 extracted waterlines to LiDAR elevation percentiles, and cross-validates single-date `DEM + MSAVI` vegetation against a 29-scene May–October 2025 persistence reference stack.

### 5.2 Scalability Plan
Because heavy pixel-level operations run inside Earth Engine's distributed tile engine (`USGS/3DEP/1m` and `COPERNICUS/S2_SR_HARMONIZED` streamed as XYZ tiles) and tidal telemetry queries parameterized NOAA CO-OPS station IDs (`datum=NAVD`), expanding the workflow to adjacent Bayland complexes (e.g., Petaluma Marsh, Sears Point, or South San Francisco Bay salt ponds) only requires swapping the boundary GeoJSON (`ee_geom`), updating the bracketing NOAA gauge station IDs and distance weights, and regenerating the JSON/HTML payload without modifying core visualization logic.

### 5.3 Edge Cases & Assumptions
- **Linear Estuarine Surface Assumption:** `0.55 * Richmond + 0.45 * Port Chicago` assumes approximately linear tidal amplitude and phase transition between San Pablo Bay and Suisun Bay; during extreme Sacramento–San Joaquin Delta flood discharge events, Napa River freshwater outflow can slightly alter local slope.
- **Static 2025 DEM Assumption Across 2016–2025:** The same 2025/3DEP bare-earth DEM guides elevation rules for 2016–2024 mosaics, meaning newly breached ponds (e.g., Pond 6A breached in 2017) that accreted sediment between 2016 and 2025 rely on optical spectral dominance (`MNDWI` / `MSAVI`) where bed elevations shifted.
- **Unmasked Managed Ponds in View 2 Mosaic:** While View 1's LiDAR tiers are masked to tidally connected mudflats exposed at low tide (`0–1,650 ac`), View 2's spectral mosaic covers the entire `100.02 km²` wildlife boundary—so drawn-down or damp interior managed ponds (`1, 1A, 2, 6, 7, 7A, 8`) contribute bare-bed acreage even on high-tide acquisitions.
- **Hydro-Flattened Channels:** NOAA's 2025 LiDAR holds permanent open water flat near flight-epoch water level, masking subtidal channel bed depths below `+1.5 ft`.

---

## 6. Iterative Development & Unsuccessful Methodologies

### 6.1 Failed Spatial Operations & Rejected Methodologies

| Attempted Approach / Tool | Intended Purpose | Reason for Failure / Rejection | Architectural Pivot / Solution |
| :--- | :--- | :--- | :--- |
| **`reduceToVectors(..., scale=60).getInfo()` in GEE** | Export mudflat polygons cleanly across 100 km² without GEE memory crash | Lumped 9 (`20 m` SWIR) to 36 (`10 m` VNIR) native pixels into coarse `60 m` stair-step blocks across narrow creeks | Respected Sentinel-2 Band 11's `20 m` physical resolution (`1,600 m²` MMU, `<= 5 m` simplify) for tiers and streamed high-res GEE XYZ raster tiles for View 2/3 |
| **Single-Station Tide (`Richmond #9414863` Only) + Harmonic Curves** | Assign water levels to satellite overpasses and live 24-hr slider | Missed Carquinez Strait phase lag and Delta head by up to `1.99 ft` (`RMSE = 0.978 ft` at Martinez) and omitted live storm surge (`NTR`) | Upgraded to live NOAA 6-min dual-gauge blend (`0.55*R + 0.45*PC`, cutting RMSE `87.5%` to `0.122 ft`) + 48-hr API predictions (`harmonic` only as offline fallback) |
| **Pure Optical Mudflat Regression (`R² = 0.94` draft claim)** | Estimate mudflat area directly from optical satellite `MNDWI` / `MSAVI` counts | Verification proved actual optical vs. tide `R² = 0.41` (`0.43` clean); wind turbidity (`Aug 11: 3,064.75 ac`) and high-tide wet edges (`Oct 20: 704.82 ac`) severely inflated optical mudflat | Flagged `2025-08-11` as turbidity outlier, re-framed Panel 3 honestly (`R² = 0.41 / 0.43` linear calibration fit), and anchored mudflat area forecasting to 1-ft LiDAR hypsometry |
| **Optical-Only Marsh Threshold (`MSAVI >= 0.18`)** | Separate emergent marsh vegetation from mudflats across autumn scenes | Missed `764.4 ac` (Oct 2025) to `1,000.2 ac` (Sep 2022) of browned autumn pickleweed while falsely classifying `1,019.7 ac` of low-shelf mudflat algal biofilms as marsh | Adopted Topo-Spectral Fusion (`MSAVI >= 0.18` OR `DEM >= 5.0' & MNDWI < 0.05 & MSAVI >= 0.08`) calibrated against 29-scene growing-season persistence |
| **Unconditional `DEM > 7.0 ft` Levee Rule** | Map engineered flood-control levees and gravel access roads (`Class 5`) | Overwrote heavily vegetated high berms/levees above `+7.0 ft` as grey bare dirt (`1,761.6 ac` in early epoch audits) | Restricted `Class 5` strictly to `DEM > 7.0' AND NOT rooted_marsh` (`MSAVI < 0.08`), restoring vegetated berms to green (`34.7–117.6 ac` true bare crests) |
| **Hardcoded `"2016 Initial Breach"` Interpretation** | Frame 2016–2025 mosaic comparison as pre-breach vs. post-breach | User-supplied CDFW/site restoration map proved breaches spanned `1995–2017` (`2A` 1995, `3` 2002, `4/5` 2006, `910/WASH/CRYS` 2008–10, `CULL` 2015, `6A` 2017) plus 7 managed ponds | Rebuilt View 2 around 12 cloud-free dates (`2016–2025`) with accurate breach-age context and acquisition-tide badges |

### 6.2 Failure Analysis & Root Cause
- **Technical / Spatial Mechanisms:** Early misclassifications stemmed from treating optical indices (`MNDWI`, `MSAVI`), single-gauge tide tables, and simplified elevation thresholds as independent ground truth inside a hydrologically complex estuary. Suspended clay/silt particles in shallow wave-agitated ponds mimic damp mud reflectance in `SWIR`/`Green` bands (`Aug 11` optical spike), while uncalibrated GEE `reduceToVectors(..., scale=60)` silently traded away dendritic slough geometry to squeeze payloads under `.getInfo()`'s memory ceiling.
- **Data & Performance Trade-offs:** Retaining `20 m` native pixel scale (`Band 11` IFOV limit) rather than `1 m` pseudo-resampling preserves physical honesty, while shifting 12-date habitat mosaics and 1 m elevation hillshades to Earth Engine XYZ map tiles keeps `dashboard_v2.html` compact (`2.22 MB`) and responsive at the cost of requiring live internet/GEE tile tokens for View 2/3 raster backdrops (with Vector View 1 operating 100% offline).

---

## 7. Prototype Execution, Validation & Results

### 7.1 Proof of Concept Prototype Execution
The completed **Executive Dashboard v2.0** (`dashboard_v2.py` → `data/dashboard_v2.html`, served via local Python HTTP server) delivers three synchronized map views driven by three interactive control/analytics panels:
- **Left Control Column (Panels 1–3):**
  - **Panel 1 (Scenario Sandbox & Live Tide Predictor):** Date selector (defaults to live NOAA window with `+48h Forecast` and `2025-08-01` lowest benchmark presets), live dual-axis Chart.js tide & mudflat hydrograph, Low-Tide Exposure Window (`<= +3.8 ft NAVD88`) callout, 6-minute time scrubber, and interactive `Storm NTR` + `Sea-Level Rise` sliders.
  - **Panel 2 (Dual NOAA CO-OPS Estuarine Telemetry):** Real-time station cards (`Richmond #9414863` and `Port Chicago #9415144`), live interpolated Napa level (`0.55*R + 0.45*PC`), `Estuarine Head Offset`, `MLLW Equivalent`, and `Non-Tidal Residual` readout.
  - **Panel 3 (Model Training, Calibration & 2016–2025 Fusion Audit):** Honest linear calibration chart (`R² = 0.41` all 11 / `R² = 0.43` excluding `2025-08-11`), `Raw Optical` vs. `LiDAR Model` residual table with `OUTLIER` badge, and multi-year fusion summary.
- **Interactive Leaflet Views (`View 1`, `View 2`, `View 3`):**
  - **View 1 (Dynamic Inundation Simulator):** Colors the 6 elevation tiers (`Submerged` vs. `Exposed`) dynamically in real time as the user scrubs the 6-minute tide curve or storm surge sliders.
  - **View 2 (Wetland Habitat Mosaic):** 12-date (`2016–2025`) date-picker with exact `Tide at Acquisition` badge (`NAVD88`), phased breach history notes, `DEM + MSAVI + MNDWI` class breakdown, and toggleable `#chkMosaicMudflatOverlay` to overlay View 1's dynamic mudflat tiers directly on the habitat mosaic.
  - **View 3 (LiDAR Geomorphology):** Renders 1 m 3DEP elevation + 315°/45° multidirectional hillshade over NOAA's 1-ft tile grid (`599` candidate tiles) alongside `#view3LidarCard` summarizing CRS (`EPSG:6418`), datum (`EPSG:6360`), `28.89 cm VVA`, and hydro-flattening notes.

### 7.2 Validation & Quality Control
Four independent validation checks executed in `validate_pipeline.py` (`data/validation_metrics.json`):
1. **Check 1 — Hydrodynamic Leave-One-Gauge Validation (NOAA Martinez `#9415102`, `n = 24` overpasses):**  
   Blending Richmond (`#9414863`) and Port Chicago (`#9415144`) reduced predicted water-level error at hidden middle station Martinez by **87.5%** compared to Richmond alone: **RMSE dropped from `0.978 ft` (`R² = 0.318`, max error `1.985 ft`) down to `0.122 ft` (`R² = 0.994`, max error `0.223 ft`)**.
2. **Check 2 — Optical vs. LiDAR Hypsometric Model Calibration (`n = 11` clear 2025 scenes):**  
   LiDAR hypsometry is strictly monotonic with water level (`Spearman r = -1.0`), whereas raw optical mudflat area correlates weakly (`R² = 0.409` all 11; `R² = 0.426` clean 10; `Spearman r = -0.564` / `-0.430`), exhibiting `913.4 ac` RMSE (`763.6 ac` clean) driven by turbidity (`2025-08-11`: `3,064.75 ac` optical vs. `1,235.37 ac` LiDAR) and high-tide shoreline wetness (`2025-10-20`: `704.82 ac` optical vs. `18.21 ac` LiDAR at `+5.887 ft`).
3. **Check 3 — Observed Satellite Waterline Elevation Calibration (`n = 10` clean scenes):**  
   Median LiDAR elevation along Sentinel-2's extracted water-edge matched bay tide near low water (`+2.96 to +3.36 ft`), then plateaued flat near **`+3.45 ft NAVD88`** even as bay tides climbed to `+5.89 ft` (`R² = 0.253`, `RMSE = 1.513 ft`), revealing physical tidal muting and lag inside breached pond sills and steep marsh scarps.
4. **Check 4 — Multi-Temporal Marsh Persistence Agreement (`n = 29` May–October 2025 scenes):**  
   Single-date Topo-Spectral `DEM + MSAVI` marsh (`3,789.1 ac`) achieved **87.25% overall agreement** (`Cohen's kappa = 0.649`) against the 29-scene growing-season persistence benchmark (`3,474.3 ac`), improving Intersection-over-Union (**IoU**) by **+10.97 percentage points** (`57.77%` vs. `46.80%` optical-only) while recovering `764.4–1,000.2 ac` of senescent pickleweed and excluding **`1,019.7 ac`** of lower-shelf mudflat algal biofilms.

### 7.3 Key Findings Summary
- **Extreme Hypsometric Sensitivity:** **812.6 acres (55%)** of connected mudflat lies between `+3.3` and `+3.9 ft NAVD88`; a `0.2 ft` (`2.4 in`) rise across `+3.3 to +3.5 ft` floods **455.9 acres**. At the lowest 2025 satellite benchmark (`2025-08-01`, `+2.96 ft`), **1,250.1 acres** (`LiDAR`) / **1,452.0 acres** (`optical`) are exposed, collapsing to **18.2 acres** (`98.5%` submerged) at high tide (`2025-10-20`, `+5.89 ft`).
- **Storm Surge Drowning:** Live NOAA observations on December 4, 2026 recorded **`+0.94 ft` of storm NTR** above astronomical predictions, compressing the daily foraging window (`<= +3.8 ft`) to **10.1 hours** and submerging **265+ acres** of mudflat during midday tides.
- **2016–2025 Habitat & Levee Corrections:** Topo-spectral fusion across the 12-date mosaic maps **4,411.6–5,903.2 ac** of emergent marsh and vegetated berms (`34.7–104.6 ac` bare levee crests) and highlights how both tidal stage (`+1.24 ft` in `2016-06-24` vs. `+2.96 ft` in `2025-08-01` vs. `+5.89 ft` in `2025-10-20`) and breach timing (`Pond 6A` breached 2017) govern apparent mudflat change.

---

## 8. Performance Evaluation & Technical Limitations

### 8.1 System Benchmarks
- **Standalone Dashboard Footprint:** `data/dashboard_v2.html` compiles to **`2,276.6 KB` (`2.22 MB`)**, embedding CDFW boundary (`180.6 KB`), NOAA LiDAR tile footprints (`589.0 KB`), and 20 m hypsometric tier vectors (`375.3 KB`) with zero external backend server requirements beyond standard static HTTP hosting (`python -m http.server 8080`).
- **API & Raster Execution Profile:** NOAA CO-OPS 3-day 6-minute telemetry pulls (4 endpoints covering `#9414863` and `#9415144` predictions + water levels) complete within standard `< 15 s` HTTP timeouts; Earth Engine Map ID generation across 12 mosaic dates + 3DEP/hillshade runs server-side during build time (`dashboard_v2.py`), eliminating client-side raster memory spikes (`< 0.5 s` view/date switching in Leaflet).
- **Browser Runtime Verification:** Headless verification on `http://localhost:8080/data/dashboard_v2.html` and the 17-slide presentation deck (`GIST250_Final_Presentation.html`) confirmed zero JavaScript runtime/console errors and zero layout overflow.

### 8.2 Technical Limitations
1. **Static 2025 DEM Surface:** Applying the 2025 DEM across 2016–2024 historical mosaics assumes zero vertical accretion over time, whereas early-breached ponds (e.g., Pond 2A, 1995) actively trap sediment (`~1.0–2.5 cm/yr`).
2. **Hydro-Flattened Subtidal Masking:** NOAA's 2025 hydro-flattened LiDAR holds open tidal channels flat at flight-epoch tide, masking channel depths below `+1.5 ft NAVD88`.
3. **Muted Pond Hydraulics (`+3.45 ft` Plateau):** Empirical waterline validation showed that breached levees choke and lag high-tide water entry; a pure bay-level bathtub slice over-predicts interior submergence on rising flood tides.
4. **Optical Turbidity & Unmasked Managed Ponds:** Wind-driven sediment plumes (`2025-08-11`) still contaminate optical `MNDWI`, and View 2's `100 km²` mosaic includes bare drawn-down beds inside diked managed ponds (`1, 1A, 2, 6, 7, 7A, 8`).

### 8.3 Future Work
1. **Field Calibration & USGS 2D WARMER Accretion Modeling:** Collect sediment cores, feldspar marker horizons, and RTK-GPS elevation transects across ponds spanning 1995–2017 breach ages to parameterize **USGS 2D WARMER** marsh accretion trajectories under sea-level rise.
2. **Interior Water-Level Loggers & Breach Sill Surveys:** Deploy pressure transducers inside breached ponds and survey sill geometry to quantify hydraulic head attenuation explaining the `+3.45 ft` plateau.
3. **Separate Managed vs. Tidally Connected Masks in View 2:** Partition diked managed ponds (`1, 1A, 2, 6, 7, 7A, 8`) from tidally breached basins and enforce tidal-stage masking (`DEM >= tide_ft`) so spectral mudflat totals reconcile cleanly with View 1.
4. **Waterbird & Highway 37 Corridor Coupling:** Link hourly mudflat exposure windows and pond depth distributions directly with the 25-year (`2000–2025`) monthly Napa–Sonoma waterbird survey dataset and Highway 37 flood-adaptation planning.

---

## 9. References & Code Appendix

### 9.1 Academic & Technical References
1. **Bishop-Taylor, R., Sagar, S., Lymburner, L., & Beaman, R. J. (2019).** Between the tides: Modelling the elevation of Australia's exposed intertidal zone at continental scale. *Science of The Total Environment*, 697, 134106.
2. **Cheng, R. T., & Gartner, J. W. (1985).** Tides, tidal currents, and solute transport in San Francisco Bay. In *Temporal Dynamics of an Estuary* (pp. 57–70). Springer.
3. **Flick, R. E., Murray, J. F., & Ewing, L. C. (2003).** Trends in United States tidal datum heights and tide range. *Journal of Waterway, Port, Coastal, and Ocean Engineering*, 129(4), 155–164.
4. **Murray, N. J., et al. (2019).** The global distribution and trajectory of tidal flats. *Nature*, 565(7738), 222–225.
5. **Qi, J., Chehbouni, A., Huete, A. R., Kerr, Y. H., & Sorooshian, S. (1994).** A modified soil adjusted vegetation index. *Remote Sensing of Environment*, 48(2), 119–126.
6. **Ryu, J. H., Won, J. S., & Min, K. D. (2002).** Waterline extraction from Landsat TM data in a tidal flat: A case study in Gomso Bay, Korea. *Remote Sensing of Environment*, 83(3), 442–456.
7. **San Francisco Estuary Institute (SFEI). (2015).** *The Baylands and Climate Change: What We Can Do. Baylands Ecosystem Habitat Goals Science Update 2015.* SFEI, Richmond, CA.
8. **Stralberg, D., et al. (2011).** Evaluating tidal marsh sustainability in the face of sea-level rise: a hybrid modeling approach. *PLoS ONE*, 6(11), e27388.
9. **Takekawa, J. Y., Miles, A. K., Schoellhamer, D. H., Athearn, N. D., Saiki, M. K., Duffy, W. D., Kleinschmidt, S., Shellenbarger, G. G., & Jannusch, C. A. (2006).** Trophic structure and avian communities across a salinity gradient in evaporation ponds of the San Francisco Bay estuary / *Restoring salt ponds to tidal marsh in San Francisco Bay: Ecological response of waterbirds and benthic invertebrates*. USGS Open-File Report 2006-1181.
10. **Xu, H. (2006).** Modification of normalised difference water index (NDWI) to enhance open water features in remotely sensed imagery. *International Journal of Remote Sensing*, 27(14), 3025–3033.
11. **NOAA Office for Coastal Management (2025).** *2025 Lidar DEM (Hydro-flattened): San Francisco Bay - Delta Estuary, CA* (`EPSG:6418` / `NAVD88 GEOID18 EPSG:6360`).

### 9.2 Reproducible Code Appendix
- `dashboard_v2.py` — Master generator compiling `data/dashboard_v2.html` (live NOAA 6-min + 48-hr API telemetry, View 1 slicing, View 2 12-date GEE fusion + overlay, View 3 LiDAR card).
- `validate_pipeline.py` — Runs all 4 independent validation checks and exports `data/validation_metrics.json`.
- `tide_gauge_matcher.py` — Matches Sentinel-2 overpass timestamps to 6-minute NOAA water levels (`0.55*Richmond + 0.45*Port Chicago`).
- `boundary.py` & `noaa_lidar.py` — Extracts CDFW `ds3077` polygon and intersects 16,260 NOAA LiDAR tiles.
- `mudflat_classification.py` — Generates `0.1 ft` hypsometric curve (`data/tide_exposure_curve.csv`) and 6-tier GeoJSON vectors.
- `build_presentation.py` — Generates the 17-slide HTML/PDF presentation (`GIST250_Final_Presentation.html` / `.pdf`).

---

## AI Disclosure

**AI Tool Usage & Role:** Portions of the software engineering, Earth Engine API boilerplate, Leaflet/Chart.js frontend scaffolding, visual presentation formatting, and drafting/editing of this Technical Design Document were developed with assistance from Google Antigravity / Gemini AI coding agents under human direction.

**Specific AI Limitations Identified & Corrected During Human Review:**
1. **Unverified Accuracy Claims Caught:** An early AI-generated summary reported an optical calibration fit of `R² = 0.94`; auditing `data/validation_metrics.json` revealed actual raw optical mudflat correlation was `R² = 0.4087` (`0.4264` excluding the `2025-08-11` wind-turbidity spike), prompting a full rewrite of Panel 3 calibration charts and validation slides.
2. **Spatial Scale Shortcut (`scale=60`):** Early AI-authored Earth Engine scripts used `reduceToVectors(..., scale=60)` to avoid `.getInfo()` payload limits, silently blurring `20 m` SWIR and `10 m` VNIR pixels (`9–36` native pixels per block); this was caught and corrected to native `20 m` tiers (`1,600 m²` MMU) plus GEE raster tile streaming.
3. **Historical Site Misinterpretation:** AI initially labeled `2016` as an "initial levee breach baseline," which contradicted site history; cross-checking against the student-compiled phased breach map established the true `1995–2017` breach sequence and seven diked managed ponds (`1, 1A, 2, 6, 7, 7A, 8`).
4. **Levee Classification Rule Error:** An unconditional `DEM > 7.0 ft` rule misclassified `1,761.6 ac` of vegetated berms/levees as bare dirt until constrained by `AND MSAVI < 0.08` (`34.7–117.6 ac` true bare crests).

**Independent Human Verification Commitment:** All tidal datums (`NAVD88` vs. `MLLW`), NOAA gauge station pairings, validation statistics (`validate_pipeline.py`), and spatial rules in this final draft were audited directly against repository outputs (`data/validation_metrics.json`, `data/noaa_dem_sample_metadata.json`, and `dashboard_v2.py`). Remaining empirical assumptions—particularly interior pond hydraulic attenuation (`+3.45 ft` plateau) and decadal sediment accretion rates—require physical validation through upcoming thesis fieldwork (water-level pressure loggers, sediment cores, and RTK-GPS elevation surveys) rather than reliance on automated remote-sensing or AI-assisted outputs alone.
