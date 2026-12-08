# GIST 250 Final Project Deliverable: Final Prototype
## Automated Multi-Source Mapping of Intertidal Mudflat Exposure Across the Napa–Sonoma Marshes

**Course:** GIST 250 — Final Project Deliverable (Proof of Concept / Final Prototype)  
**Author(s):** [Student Name — GIST 250]  
**Date:** December 7, 2026  
**Live Interactive Dashboard (GitHub Pages):** [https://aeniemand.github.io/gist250-tidal-mudflats/data/dashboard_v2.html](https://aeniemand.github.io/gist250-tidal-mudflats/data/dashboard_v2.html)  
**GitHub Code Repository:** [https://github.com/aeniemand/gist250-tidal-mudflats](https://github.com/aeniemand/gist250-tidal-mudflats)  
**Final Technical Design Document (Google Docs):** [https://docs.google.com/document/d/1hBoZDsIYEbF8Bl42buT6ncYv55mzvdIi7L6XM6fEHwE/edit](https://docs.google.com/document/d/1hBoZDsIYEbF8Bl42buT6ncYv55mzvdIi7L6XM6fEHwE/edit)  
**Final Presentation Deck (Google Slides):** [https://docs.google.com/presentation/d/17Y6DkJHz4BM9cn-TwCcKxYZCf3ypUtCvP9Moqm_y8Ho/edit](https://docs.google.com/presentation/d/17Y6DkJHz4BM9cn-TwCcKxYZCf3ypUtCvP9Moqm_y8Ho/edit)

---

## 1. Executive Summary & Innovation Standard Compliance

This deliverable presents the completed **Final Prototype (`Dashboard v2.0`)** for automated, multi-source mapping of intertidal mudflat exposure across the **Napa–Sonoma Marshes Wildlife Area (CDFW `ds3077`, `100.02 km²` / `24,716 acres`)** in northern San Pablo Bay, California.

In direct fulfillment of the **GIST 250 Innovation Standard** (moving beyond traditional static, hand-coded GeoPandas or desktop QGIS scripts), this prototype integrates **agent-orchestrated Python development (Antigravity + Gemini)** with **Google Earth Engine (GEE)** cloud raster processing, **real-time NOAA CO-OPS 6-minute telemetry**, **1-foot NOAA 2025 bare-earth LiDAR hypsometry**, and **12 dates of 20-meter Sentinel-2 L2A imagery (2016–2025)** inside a portable, browser-based decision-support application (`dashboard_v2.py` → `data/dashboard_v2.html`, `2.22 MB`).

| GIST 250 Guideline Requirement | Final Prototype Implementation | Verified Evidence |
| :--- | :--- | :--- |
| **Course-Specific Tool Integration** | **Google Earth Engine (`earthengine-api`, project `fuelmode`) + Antigravity Agent Workspace** | Server-side `USGS/3DEP/1m` DEM, `315°/45°` hillshade, and 12-date `COPERNICUS/S2_SR_HARMONIZED` Topo-Spectral fusion tiles |
| **Agentic / AI-Orchestrated Execution** | Multi-step automated Python pipeline orchestrated & debugged via structured AI prompts + human validation guardrails | End-to-end build (`python dashboard_v2.py`), automated JS checks (`node --check`), headless browser DOM verification, and 4-check QA/QC (`validate_pipeline.py`) |
| **Scalable Regional Architecture** | Cloud-native GEE tile streaming + parameterized NOAA CO-OPS station APIs + zero-dependency Python stdlib spatial ingestion | Scales across 100 km² using 599 NOAA LiDAR tiles (`16,260` statewide index scanned) and streams XYZ tiles without client crashes |
| **Accessible Live Delivery** | Compiled standalone HTML/JS prototype deployed on **GitHub Pages** | Live `HTTP 200` browser dashboard at `aeniemand.github.io/gist250-tidal-mudflats/data/dashboard_v2.html` |

---

## 2. Final Prototype Architecture: Interactive Dashboard v2.0

Unlike early static prototypes (`coverage_map.html`), the completed **`data/dashboard_v2.html`** integrates three synchronized analytical control panels on the left with three interactive Leaflet geospatial views on the right:

### Left Analytical & Telemetry Controls (Panels 1–3)
1. **Panel 1 — Scenario Sandbox & Live Tide Predictor:**
   - Queries **NOAA CO-OPS 6-minute predictions and live observations (`NAVD88`)** for today + the next 48 hours (`fetch_noaa_telemetry_window()`), with a calibrated 7-constituent harmonic fallback (`predict_tide_at_datetime()`) for historical or custom dates.
   - Displays a synchronized dual-axis **Chart.js** curve plotting tidal water level (ft NAVD88) against instantaneous exposed mudflat acreage (`1,650.0` to `0.0 ac`), paired with a **Daily Low-Tide Mudflat Exposure Window (`<= +3.8 ft NAVD88`)** readout, a 6-minute time scrubber, and interactive **Storm Surge (`NTR`)** and **Sea-Level Rise (`SLR`)** sliders.
2. **Panel 2 — Dual NOAA CO-OPS Estuarine Telemetry:**
   - Displays real-time water levels from seaward **Richmond (`#9414863`)** and landward **Port Chicago (`#9415144`)**, localized Napa elevation (`WL_Napa = 0.55 * Richmond + 0.45 * Port Chicago`), live **Estuarine Head Offset** (`Port Chicago − Richmond`), **MLLW Equivalent** (`NAVD88 + 3.12 ft`), and **Non-Tidal Residual (`Observed − Predicted`)**.
3. **Panel 3 — Model Calibration & 2016–2025 Fusion Audit:**
   - Plots empirical **Raw Optical (`MNDWI`/`MSAVI`)** mudflat estimates (`11` clear 2025 scenes) against the monotonic **LiDAR Hypsometric Model**, explicitly reporting honest calibration statistics (`R² = 0.41` across all 11 scenes; `R² = 0.43` excluding the `2025-08-11` wind-turbidity outlier at `3,064.75 ac`) and summarizing 2016–2025 Topo-Spectral fusion totals.

### Right Interactive Map Views (Views 1–3)
1. **View 1 — Dynamic Inundation Simulator (Vector `20 m` MMU Tiers):**
   - Renders 6 bare-earth LiDAR mudflat elevation tiers (`Tier 1 < 3.2'` through `Tier 6 >= 5.6' NAVD88`) clipped to tidally connected basins at Sentinel-2 Band 11's native `20 m` scale (`1,600 m²` MMU), dynamically recoloring each tier (`Submerged` vs. `Exposed`) as the user scrubs the 6-minute tide slider or storm surge controls.
2. **View 2 — Wetland Habitat Mosaic (12 Cloud-Free Dates, 2016–2025):**
   - Lets users inspect **12 exact `< 0.05%` cloud dates** (`2016-06-24` to `2025-10-20`), each automatically paired with its real historical NOAA 6-minute overpass tide (`_lookup_historical_napa_tide()`) inside `#view2MosaicCard`, `#bannerTitle`, and `#dynamicLegend`.
   - Applies **DEM + MSAVI + MNDWI Topo-Spectral Fusion** (`Emergent Marsh & Vegetated Berms`, `Intertidal Mudflat & Pond Floors`, `Shallow Pannes`, `Subtidal Channels`, and `Bare Levee Crests / Roads` restricted to `DEM > 7.0' AND MSAVI < 0.08` so vegetated levees stay green).
   - Includes `#chkMosaicMudflatOverlay` (**"Overlay Dynamic Mudflat Exposure Tiers on Habitat"**) to superimpose View 1's semi-transparent inundation tiers directly over any mosaic date for instant visual comparison against spectral mudflat acreage.
3. **View 3 — LiDAR Geomorphology (`1 m` 3DEP + `315°/45°` Hillshade):**
   - Displays seamless bare-earth elevation and multidirectional hillshade over NOAA's 2025 `1.0 ftUS` (`EPSG:6418`) tile index (`599` candidate intersecting tiles; `272` exact polygon overlap), documented in `#view3LidarCard` (`28.89 cm VVA` 95th percentile, `NAVD88 GEOID18`, plus hydro-flattening notes on subtidal channel surfaces).

---

## 3. End-to-End Pipeline Execution & Reproducibility

```text
[1] boundary.py & noaa_lidar.py    --> CDFW ds3077 GeoJSON + 599 NOAA 1-ft LiDAR tiles (NAVD88)
[2] earth_engine_inventory.py      --> 24 Sentinel-2 L2A scenes (Aug-Oct 2025) + 12 mosaic epochs (2016-2025)
[3] tide_gauge_matcher.py          --> Dual-gauge 6-min interpolation (0.55*Richmond + 0.45*Port Chicago)
[4] mudflat_classification.py      --> 0.1-ft hypsometric curve + native 20m 6-tier GeoJSON
[5] validate_pipeline.py           --> 4 empirical validation checks -> data/validation_metrics.json
[6] dashboard_v2.py                --> Compiles live NOAA API + 12 GEE tile mosaics -> data/dashboard_v2.html
```

### Reproducible Execution Commands
```bash
# 1. Clone the repository
git clone https://github.com/aeniemand/gist250-tidal-mudflats.git
cd gist250-tidal-mudflats

# 2. Refresh validation metrics and rebuild Dashboard v2.0 (requires earthengine-api auth)
python validate_pipeline.py
python dashboard_v2.py

# 3. Serve locally or view directly via GitHub Pages
python -m http.server 8080
# Local URL: http://localhost:8080/data/dashboard_v2.html
# Live Web URL: https://aeniemand.github.io/gist250-tidal-mudflats/data/dashboard_v2.html
```

---

## 4. Prototype Validation & Key Empirical Results

Running `python validate_pipeline.py` independently verified four core components of the final prototype (`data/validation_metrics.json`):

| Validation Check / Operational Output | Key Verified Result | Ecological & Engineering Significance |
| :--- | :--- | :--- |
| **1. Leave-One-Gauge Validation (Martinez `#9415102`, `n = 24`)** | Dual-gauge `RMSE = 0.122 ft` (`R² = 0.994`, max err `0.223 ft`) vs. Richmond-only `0.978 ft` (**`87.5%` error reduction**) | Proves blending seaward (`Richmond`) and landward (`Port Chicago`) gauges accurately reconstructs estuarine slope across Carquinez Strait. |
| **2. Optical vs. LiDAR Hypsometric Calibration (`n = 11`)** | Raw optical `R² = 0.409` (`0.426` clean) vs. monotonic LiDAR (`Spearman r = -1.0`); `Aug 11` turbidity spike = `3,064.75 ac` | Demonstrates why wind-driven sediment plumes and wet high-tide edges (`704.82 ac` @ `+5.89 ft` vs. `18.21 ac` LiDAR) require LiDAR anchoring. |
| **3. Waterline Elevation Calibration (`n = 10` clean)** | Satellite water-edge elevation plateaus near **`+3.45 ft NAVD88`** above `+4 ft` bay tide (`R² = 0.253`, `RMSE = 1.513 ft`) | Reveals physical hydraulic choking/lag across breached pond sills (`1995–2017` breaches) rather than instant bathtub flooding. |
| **4. Marsh Cross-Validation (`n = 29` May–Oct 2025 stack)** | **`87.25%` agreement** (`κ = 0.649`), **`+10.97%` IoU** gain (`57.77%` vs. `46.80%`), `1,019.7 ac` biofilm excluded | `DEM + MSAVI` recovers `764.4–1,000.2 ac` of browned autumn pickleweed while rejecting low-elevation mudflat algae. |
| **5. Live Storm Surge Telemetry (Dec 4, 2026 Run)** | **`+0.94 ft` live NTR** (`+0.93 to +0.97 ft` above forecast); daily foraging window (`<= +3.8 ft`) = `10.1 hrs` | Quantifies **`265+ acres`** of mudflat submerged beneath storm setup despite predicted low-tide windows. |
| **6. Hypsometric Pond Geometry** | **`812.6 ac` (`55%`)** between `+3.3` and `+3.9 ft NAVD88`; **`455.9 ac`** shift across `0.2 ft` (`+3.3 → +3.5 ft`) | Confirms laser-leveled former salt pond beds behave as steep exposure thresholds, demanding continuous `0.1 ft` monitoring. |

---

## 5. Known Prototype Scope Limits & Deployment Note
- **Static Browser Hosting vs. GEE Token Refresh:** `data/dashboard_v2.html` (`2,276.6 KB`) requires zero local backend (`0` relative `fetch()` calls) and runs permanently on GitHub Pages for **View 1**, all validation charts, NOAA telemetry curves, and 12-date metadata. **View 2** and **View 3** raster imagery tiles rely on signed `earthengine.googleapis.com` tile tokens generated when `python dashboard_v2.py` executes, which expire after several days and can be refreshed anytime by re-running `dashboard_v2.py`.
- **Upcoming Field Validation:** Hydrologic pressure loggers, sediment cores (`2D WARMER`), RTK-GPS surveys, and separate managed-pond masking (`1, 1A, 2, 6, 7, 7A, 8`) define the next phase for calibrating interior pond attenuation (`+3.45 ft` plateau) and decadal accretion rates.

---

## 6. AI Disclosure

**How AI Was Used in This Prototype:**  
In compliance with GIST 250 guidelines, this Final Prototype (`dashboard_v2.py`, `validate_pipeline.py`, `data/dashboard_v2.html`), companion GitHub documentation (`README.md`), and written deliverable were constructed using the **Antigravity AI Agent Framework** powered by **Gemini** models. AI tools assisted with multi-step Python code scaffolding, NOAA CO-OPS and Google Earth Engine API integration, Leaflet/Chart.js interface debugging, headless browser verification, and technical editing.

**AI Limitations Identified & Corrected by the Student:**  
Using AI accelerated engineering iteration, **but did not replace domain verification**. Human-in-the-loop auditing caught and corrected several critical errors in earlier AI outputs before finalizing this prototype:
1. **Overstated Accuracy Claim:** An early AI-generated label reported `R² = 0.94` for optical calibration; inspecting `data/validation_metrics.json` exposed that raw optical mudflat correlation was actually `R² = 0.41–0.43`, forcing an honest rewrite of Panel 3 and validation figures.
2. **Coarse `60 m` Vector Shortcut:** Early AI Earth Engine scripts hard-coded `reduceToVectors(..., scale=60)` to avoid `.getInfo()` payload limits, silently blurring `9–36` native Sentinel-2 pixels per block until corrected to `20 m` MMU tiers plus server-side XYZ mosaic tiles.
3. **Incorrect Site Restoration History:** AI initially interpreted `2016` as an "initial levee breach" year until corrected against the student-compiled `1995–2017` pond breach chronology and seven unbreached managed ponds (`1, 1A, 2, 6, 7, 7A, 8`).
4. **Misclassified Vegetated Levees:** An unconditional `DEM > 7.0 ft` rule turned `1,761.6 ac` of vegetated berms/levees into grey bare dirt until constrained by `MSAVI < 0.08` (`34.7–117.6 ac` true bare crests).

All spatial datums (`NAVD88 GEOID18` / `EPSG:6360`), validation figures, and dashboard outputs reported here were verified directly against repository outputs and browser checks by the student.
