# GIST 250: Napa–Sonoma Marshes Intertidal Mudflat Exposure Mapping

**Final Capstone Project — Hydrodynamic Telemetry, 1-ft Bare-Earth LiDAR Hypsometry & Multi-Year Sentinel-2 Topo-Spectral Fusion**  
*Course:* GIST 250  
*Study Area:* Napa–Sonoma Marshes Wildlife Area (CDFW `ds3077`, `100.02 km²` / `24,716 acres`), San Pablo Bay, CA  
*Vertical Datum:* `NAVD88 (GEOID18)` (`EPSG:6360`) | *Coastal Reference:* `MLLW = NAVD88 + 3.12 ft`

---

## Live Interactive Links

- **Live Dashboard (GitHub Pages):** [Open Interactive Dashboard v2.0](https://aeniemand.github.io/gist250-tidal-mudflats/data/dashboard_v2.html) *(View 1 standalone simulation runs permanently in any browser; View 2 & View 3 Earth Engine tile layers require active GEE token refreshes via `python dashboard_v2.py`)*
- **Technical Design Document (Google Docs — Final Draft):** [GIST 250 Final Draft TDD](https://docs.google.com/document/d/1hBoZDsIYEbF8Bl42buT6ncYv55mzvdIi7L6XM6fEHwE/edit) (also archived locally as [`TDD_Final_Draft.md`](TDD_Final_Draft.md))
- **Final Presentation (Google Slides):** [GIST 250 Final Presentation (17 Slides)](https://docs.google.com/presentation/d/17Y6DkJHz4BM9cn-TwCcKxYZCf3ypUtCvP9Moqm_y8Ho/edit) (also archived as [`GIST250_Final_Presentation.pdf`](GIST250_Final_Presentation.pdf))

---

## 1. Project Overview & Completed Milestones

All project milestones are **complete**. This repository implements an automated Python + Google Earth Engine pipeline to quantify how mixed semidiurnal tides, storm-surge Non-Tidal Residuals (NTR), and 1995–2017 phased salt-pond levee breaches control intertidal mudflat exposure across the Napa–Sonoma Marshes:

1. **Public Boundary & Elevation Inventory (Milestone 1 — Complete):**
   - Verified `100.02 km²` (`24,716-acre`) CDFW `ds3077` boundary (`boundary.py`, with USGS PAD-US fallback).
   - Intersected `16,260` NOAA 2025 Bay–Delta Hydro-flattened `1.0 ftUS` LiDAR tiles (`EPSG:6418`, `28.89 cm VVA` 95th percentile) down to **`599` candidate tiles** (`272` exact polygon overlap) in `NAVD88 GEOID18`.
2. **Dual-Gauge Estuarine Interpolation & Storm Surge Tracking (Milestone 2 — Complete):**
   - Replaced single-station tides with dual-station 6-minute NOAA CO-OPS interpolation (`WL_Napa = 0.55 × Richmond #9414863 + 0.45 × Port Chicago #9415144`) + live 48-hour forecast & `NTR = Observed − Predicted` (`tide_gauge_matcher.py` & `dashboard_v2.py`).
   - Independently validated against hidden middle station **Martinez (`#9415102`, `n = 24`)**, cutting RMSE by **`87.5%`** from `0.978 ft` to **`0.122 ft`** (`R² = 0.994`).
3. **20 m Hypsometric Slicing & 2016–2025 Topo-Spectral Habitat Mosaic (Milestone 3 — Complete):**
   - Built continuous `0.1 ft` bare-earth inundation slicing across 6 elevation tiers (`mudflat_classification.py`, native `20 m` SWIR physical scale with `1,600 m²` MMU).
   - Built a 12-date (`2016-06-24` to `2025-10-20`, `< 0.05%` cloud) **DEM + MSAVI + MNDWI** habitat mosaic in Earth Engine (`dashboard_v2.py`), preserving vegetated levees/berms (`MSAVI >= 0.08` above `+5.0 ft`) and pairing each date with its exact acquisition tide + toggleable dynamic mudflat overlay (`#chkMosaicMudflatOverlay`).
4. **4-Check Independent Validation & Interactive Dashboard v2.0 (Final Capstone — Complete):**
   - Built `validate_pipeline.py` (`data/validation_metrics.json`) and compiled standalone **`data/dashboard_v2.html`** (`2.22 MB`) featuring View 1 (Dynamic Inundation Simulator), View 2 (12-Date Habitat Mosaic + Overlay), and View 3 (1 m USGS 3DEP + 315°/45° Hillshade & NOAA LiDAR Acquisition Card).

---

## 2. Key Quantitative Results & Validation

| Metric / Validation Check | Key Verified Result | Significance |
| :--- | :--- | :--- |
| **Hypsometric Concentration** | **`812.6 ac` (`55%`)** between `+3.3` and `+3.9 ft NAVD88`; **`455.9 ac`** shift across `+3.3 → +3.5 ft` (`2.4 in`) | Former salt pond beds act as flat tidal thresholds; static 5-day satellite snapshots miss low-tide exposure peaks. |
| **Live Storm Surge Impact (Dec 4, 2026)** | **`+0.94 ft` live NTR** above forecast (`+0.93 to +0.97 ft`); **`10.1 hr`** low-tide window (`<= +3.8 ft`) | Atmospheric River / Kelvin wave setup drowned **`265+ acres`** of mudflat relative to tide tables alone. |
| **Check 1 — Gauge Leave-One-Out (`#9415102`)** | Dual-gauge `RMSE = 0.122 ft` (`R² = 0.994`) vs. Richmond-only `0.978 ft` (**`87.5%` error reduction**) | Proves blending seaward (`Richmond`) and landward (`Port Chicago`) gauges accurately captures Carquinez head & lag. |
| **Check 2 — Optical vs. LiDAR Curve (`n = 11`)** | Raw optical `R² = 0.409` (`0.426` clean) vs. LiDAR monotonic `Spearman r = -1.0`; Aug 11 plume spike **`3,064.75 ac`** | Wind-driven turbidity and damp high-tide edges (`704.82 ac` @ `+5.89 ft`) fool optical MNDWI without LiDAR anchoring. |
| **Check 3 — Observed Waterline Plateau (`n = 10`)** | Satellite water-edge elevation stalls near **`+3.45 ft NAVD88`** above `+4 ft` bay tide (`R² = 0.253`) | Reveals hydraulic muting/choking across narrow pond levee breaches and steep marsh scarps. |
| **Check 4 — 29-Scene Marsh Cross-Validation** | **`87.25%` agreement** (`κ = 0.649`), **`+10.97%` IoU** gain, recovers `764–1,000 ac` brown pickleweed | DEM + MSAVI separates true rooted marsh from **`1,019.7 ac`** of temporary mudflat algal biofilms. |

---

## 3. Quickstart & Local Execution

### Regenerate the Standalone Dashboard (Live NOAA + GEE Tiles)
```bash
python dashboard_v2.py
python -m http.server 8080
# Open http://localhost:8080/data/dashboard_v2.html
```

### Run Full 4-Check Validation Suite
```bash
python validate_pipeline.py
# Writes audited statistics to data/validation_metrics.json
```

### Rebuild the 17-Slide Presentation Deck
```bash
python build_presentation.py
# Outputs GIST250_Final_Presentation.html and GIST250_Final_Presentation.pdf
```

---

## 4. Repository Architecture & Key Outputs

```text
.
├── index.html                        # GitHub Pages redirect -> data/dashboard_v2.html
├── dashboard_v2.py                   # Master Dashboard v2.0 compiler (NOAA CO-OPS + GEE + Leaflet)
├── validate_pipeline.py              # 4-check empirical validation suite (outputs validation_metrics.json)
├── build_presentation.py             # Generates 17-slide HTML & PDF presentation
├── boundary.py                       # CDFW ds3077 / USGS PAD-US boundary extraction
├── noaa_lidar.py                     # NOAA 2025 LiDAR tile intersection & GeoTIFF metadata audit
├── tide_gauge_matcher.py             # Historical Sentinel-2 <-> 6-min NOAA dual-gauge matching
├── mudflat_classification.py         # 0.1-ft hypsometric exposure curve & 20m tier GeoJSONs
├── earth_engine_inventory.py         # Sentinel-2 L2A scene cataloging (GEE + STAC fallback)
├── config.py / config.json           # Centralized paths, gauge IDs, and GEE project settings
├── TDD_Final_Draft.md                # Final Technical Design Document (sections 1–9 + AI Disclosure)
├── METHODOLOGY_JUSTIFICATIONS.md     # Detailed geospatial engineering ledger (Decisions 01–11)
└── data/
    ├── dashboard_v2.html             # Self-contained interactive dashboard (2.22 MB)
    ├── validation_metrics.json       # Audited validation results across all 4 checks
    ├── noaa_dem_sample_metadata.json # NOAA 2025 LiDAR vertical datum & accuracy metadata
    ├── tide_exposure_curve.csv       # 0.1-ft mudflat exposure curve (+1.5 to +6.5 ft NAVD88)
    ├── sentinel2_tide_matched_scenes.csv # 24 Sentinel-2 scenes paired with dual-gauge tides
    ├── classified_mudflat_hypsometric_tiers.geojson # 6-tier elevation polygons (20m MMU)
    └── napa_sonoma_marshes_boundary.geojson # CDFW ds3077 boundary polygon
```

---

## 5. Future Work (Thesis Roadmap)
- Collect pond sediment cores, feldspar markers, and RTK-GPS surveys across ponds spanning 1995–2017 breach ages to calibrate **USGS 2D WARMER** sediment accretion under sea-level rise.
- Deploy interior water-level pressure loggers to quantify breach sill attenuation driving the `+3.45 ft` hydraulic plateau.
- Mask diked **managed ponds (`1, 1A, 2, 6, 7, 7A, 8`)** separately from tidally breached basins in View 2 and couple daily exposure windows with the 2000–2025 monthly waterbird survey dataset.
