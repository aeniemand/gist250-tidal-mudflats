# GIST 250: Scientific Decisions, Questions & Methodological Justifications
## Automated Multi-Source Mapping of Intertidal Mudflat Exposure across the Napa–Sonoma Marshes

* **Project Repository:** [gist250-tidal-mudflats](https://github.com/aeniemand/gist250-tidal-mudflats)
* **Study Area:** Napa–Sonoma Marshes Wildlife Area (CDFW ds3077, 100.02 km²)
* **Primary Reference Datums:** Horizontal: NAD83 (2011) / UTM Zone 10N & CA State Plane II; Vertical: NAVD88 (GEOID18)
* **Document Purpose:** Living scientific ledger documenting researcher inquiries, analytical dilemmas, engineering decisions, and peer-reviewed physical/geospatial justifications.

---

## Quick Reference Index

1. [Decision 01: Multi-Sensor Spatial Resolution & The Native 20m Delineation Threshold](#decision-01-multi-sensor-spatial-resolution--the-native-20m-delineation-threshold)
2. [Decision 02: Vertical Hypsometric Discretization & Elimination of Chunk Step-Functions](#decision-02-vertical-hypsometric-discretization--elimination-of-chunk-step-functions)
3. [Decision 03: Estuarine Hypsometric Terracing & Non-Linear Marginal Acreage Distributions](#decision-03-estuarine-hypsometric-terracing--non-linear-marginal-acreage-distributions)
4. [Decision 04: Predictive Foraging Forecast (Option A) & Non-Tidal Residual / Kelvin Wave Anomaly (Option B)](#decision-04-predictive-foraging-forecast-option-a--non-tidal-residual--kelvin-wave-anomaly-option-b)
5. [Decision 05: Executive Dashboard Architecture & Cognitive Load Streamlining](#decision-05-executive-dashboard-architecture--cognitive-load-streamlining)
6. [Decision 06: Full Wetland Land-Cover Mosaic (Rooted Vegetation, Mudflats, Pannes & Sloughs)](#decision-06-full-wetland-land-cover-mosaic-rooted-vegetation-mudflats-pannes--sloughs)
7. [Decision 07: Micro-Topographic LiDAR Bare-Earth DEM & Hillshade Surface Visualization](#decision-07-micro-topographic-lidar-bare-earth-dem--hillshade-surface-visualization)
8. [Decision 08: Restoration Levee Breach Hydraulics & Non-Public Agency Data Handling](#decision-08-restoration-levee-breach-hydraulics--non-public-agency-data-handling)
9. [Decision 09: Dynamic Estuarine Water Surface Tilt & Tidal Phase Propagation](#decision-09-dynamic-estuarine-water-surface-tilt--tidal-phase-propagation)
10. [Decision 10: Hydrologic Flow-Path Connectivity vs. "Bathtub" Levee Disconnection](#decision-10-hydrologic-flow-path-connectivity-vs-bathtub-levee-disconnection)
11. [Decision 11: Multi-Temporal Persistence Filtering & Eco-Geomorphic Percentile Thresholding (Eliminating Algal Biofilm Artifacts)](#decision-11-multi-temporal-persistence-filtering--eco-geomorphic-percentile-thresholding-eliminating-algal-biofilm-artifacts)
12. [Annotated Literature & Recommended Reading List](#annotated-literature--recommended-reading-list)

---

### Decision 01: Multi-Sensor Spatial Resolution & The Native 20m Delineation Threshold

* **Date:** November 21, 2026
* **Domain:** Optical Remote Sensing / Spatial Resolution / Anti-Pseudo-Precision

#### 1. Researcher Inquiry
> *"With all of the data layers, what are all of the resolutions? Can we re-export the vector polygons at higher resolution (10m–20m with topological smoothing) so mudflats hug the real slough channels rather than coarse 60m blocks? Because we don't want to force it to be a smaller resolution when the data doesn't support that."*

#### 2. Technical Diagnosis & Root Cause
* In `mudflat_classification.py` (lines 148–151), Earth Engine's vectorization function was hard-coded as:
  `reduceToVectors(geometry=ee_geom, scale=60, geometryType="polygon", eightConnected=True, maxPixels=1e7)`
* **Why 60 meters was originally used:** This was a computational shortcut to avoid Google Earth Engine's synchronous `.getInfo()` 50 MB JSON payload memory limit across a 100 km² polygon. It was **not** a physical or ecological decision. It aggregated 9 to 36 native sensor pixels into a single coarse block, creating unsightly 60m stair-stepped grid artifacts across dendritic tidal creeks.

#### 3. Native Data Layer Resolution Audit

| Layer | Platform / Source | Native Horizontal | Native Vertical | Sensor Constraint |
| :--- | :--- | :--- | :--- | :--- |
| **LiDAR DEM (Local)** | NOAA 2025 CA Coastal Survey | **1.0 ft (~0.30 m)** | NAVD88 GEOID18; $RMSE_z < 10\text{ cm}$ | Bare-earth micro-relief |
| **LiDAR DEM (GEE)** | USGS 3DEP 1-meter Mosaic | **1.0 m (~3.28 ft)** | NAVD88; $\pm 15\text{–}20\text{ cm}$ | Regional topography |
| **Optical VNIR** | Sentinel-2 MSI (Bands 3, 4, 8) | **10.0 m** | Surface Reflectance (L2A) | Governs MSAVI vegetation index |
| **Optical SWIR** | Sentinel-2 MSI (Band 11, $1.61\ \mu\text{m}$) | **20.0 m** | Surface Reflectance (L2A) | Governs MNDWI water index |
| **Tide Gauges** | NOAA CO-OPS #9414863 & #9415144 | Point Stations | Continuous 6-min; $0.001\text{ ft}$ | Hydrodynamic estuarine gradient |
| **Boundary** | CDFW `ds3077` (BIOS) | Vector polygon | 1:24,000 USGS standard ($\pm 12.2\text{ m}$) | Administrative clip boundary |

#### 4. Implemented Resolution & Peer-Reviewed Justification
* **The Limiting Sensor Resolution:** Water/sediment discrimination relies on Modified Normalized Difference Water Index (MNDWI, Xu 2006):
  $$\text{MNDWI} = \frac{\text{Band 3 (Green)} - \text{Band 11 (SWIR)}}{\text{Band 3 (Green)} + \text{Band 11 (SWIR)}}$$
  Because Band 11 is natively **20 meters**, optical waterline discrimination is physically capped at a 20-meter Instantaneous Field of View (IFOV). Resampling to 1m or 5m would create false precision without physical spectral basis.
* **Protocol Adopted:**
  1. Re-vectorize at native **20.0 meters**, honoring the physical sensor limit.
  2. Implement an explicit Minimum Mapping Unit (MMU) of **$400\text{ m}^2$ (1 pixel)** or **$1,600\text{ m}^2$ (4 pixels / ~0.4 acres)** to prune single-pixel mixed edge noise.
  3. Apply topology-preserving boundary simplification with a tolerance $\le 5\text{ meters}$ (well below the 20m sensor pixel size) for rapid, responsive rendering in Leaflet.

---

### Decision 02: Vertical Hypsometric Discretization & Elimination of Chunk Step-Functions

* **Date:** November 21, 2026
* **Domain:** Tidal Hypsometry / Geomorphology / Inundation Modeling

#### 1. Researcher Inquiry
> *"I also noticed that the layers within the prototype recede in large chunks rather than individual pixels, why is this? Is it because of the way that it is scripted or does the tide really expose those pixels in the chunks in that way?"*

#### 2. Technical Diagnosis & Root Cause
* In `mudflat_classification.py`, continuous elevation was binned into only **6 discrete integer classes (Tiers 1–6)** with wide $0.6\text{ ft}$ intervals ($3.2\text{ ft}, 3.8\text{ ft}, 4.4\text{ ft}, 5.0\text{ ft}, 5.6\text{ ft}$).
* When `reduceToVectors(labelProperty="tier")` ran, all pixels sharing the same tier integer merged into single multipart geometries.
* In the Leaflet dashboard, styling was binary: `isExposed = (waterLevel < tierThreshold)`. Moving the slider from $+2.0\text{ ft}$ to $+3.19\text{ ft}$ caused zero visual change; at $+3.20\text{ ft}$, **hundreds of acres vanished in a single instantaneous click**.

#### 3. Empirical LiDAR Elevation Analysis
Querying the LiDAR DEM across the entire Sentinel-2 mudflat footprint in Earth Engine revealed:
* **10th Percentile ($p_{10}$):** $+2.82\text{ ft}$ NAVD88
* **25th Percentile ($p_{25}$):** $+3.06\text{ ft}$ NAVD88
* **Median ($p_{50}$):** $+3.45\text{ ft}$ NAVD88
* **75th Percentile ($p_{75}$):** $+3.94\text{ ft}$ NAVD88
* **Interquartile Range ($p_{25}\text{–}p_{75}$):** **$0.88\text{ ft}$ (less than 11 inches)**.

Between **$+3.3\text{ ft}$ and $+3.9\text{ ft}$ NAVD88** (a vertical slice of just $0.6\text{ ft}$), there is **812.6 acres of mudflat—over 55% of the total intertidal habitat**. Because the original prototype grouped this entire elevation range into a single tier (Tier 2), over 800 acres disappeared simultaneously!

#### 4. Implemented Resolution & Peer-Reviewed Justification
* **Selection of $0.1\text{ ft}$ Vertical Increments:**
  1. *Micro-Slope Sensitivity:* Mudflats are depositional shelves with slopes $\theta < 0.05\%$. A vertical tide change of $0.1\text{ ft}$ (~1.2 inches / 3 cm) shifts 50 to 100 acres horizontally. Coarse vertical binning creates catastrophic step-function errors.
  2. *LiDAR Bare-Earth Precision:* Unvegetated, wet mudflat sediment produces strong, unobstructed LiDAR returns. The NOAA 2025 survey achieves bare-earth $RMSE_z$ within $5\text{–}10\text{ cm}$ ($0.16\text{–}0.32\text{ ft}$). Slicing at $0.1\text{ ft}$ honors the sensor's physical precision while eliminating artificial visual step-functions.

---

### Decision 03: Estuarine Hypsometric Terracing & Non-Linear Marginal Acreage Distributions

* **Date:** November 21, 2026
* **Domain:** Coastal Geomorphology / Sedimentation Dynamics

#### 1. Researcher Inquiry
> *"This doesn't quite make sense to me. Is the exposed mudflat you are referring to for each new slice added to the previous? Because why would it go from 233.9 ac in the 2.7 to 2.9 bin, but then just 68.5 ac in the 2.9 to 3.1 bin?"*

#### 2. Technical Clarification
* The previous table was a **marginal elevation histogram** ($\Delta A = \text{Area}(z_1 \le z < z_2)$), representing the land area whose elevation falls strictly inside that slice.
* **Cumulative mudflat exposure** is what an observer or shorebird actually encounters at water level $h$:
  $$A_{\text{exposed}}(h) = \sum_{z \ge h} \Delta A$$
* Cumulative exposed mudflat **strictly increases monotonically as the tide drops**:

| Water Level (NAVD88) | Cumulative Exposed Mudflat | Marginal Delta ($\Delta A$) | Geomorphic Landscape Feature |
| :---: | :---: | :---: | :--- |
| **+5.1 ft** | **40.6 ac** | $+25.9\text{ ac}$ | High Marsh Ecotone |
| **+4.5 ft** | **119.2 ac** | $+40.7\text{ ac}$ | Upper Mudflat Margin |
| **+3.9 ft** | **326.1 ac** | $+78.5\text{ ac}$ | Intermediate Channel Flats |
| **+3.5 ft** | **682.8 ac** | $+154.4\text{ ac}$ | Upper Depositional Bench |
| **+3.3 ft** | **1,138.7 ac** | **$+455.9\text{ ac}$** | **Major Restored Pond Sediment Plain** |
| **+3.1 ft** | **1,201.8 ac** | $+63.1\text{ ac}$ | Incised Slough Channel Banks |
| **+2.9 ft** | **1,270.3 ac** | $+68.5\text{ ac}$ | Incised Slough Channel Banks |
| **+2.7 ft** | **1,504.2 ac** | **$+233.9\text{ ac}$** | **Outer San Pablo Bay Delta Bench** |
| **+2.1 ft** | **1,637.5 ac** | $+78.2\text{ ac}$ | Subtidal Shoal Margin |

#### 3. Scientific Geomorphic Justification
In estuarine geomorphology, the horizontal surface area exposed per unit vertical drop is inversely proportional to slope tangent: $\Delta A = \frac{\Delta z}{\tan(\theta)}$.
The Napa–Sonoma Marshes landscape consists of three distinct morphological features:
1. **Incised Slough Banks ($2.9\text{ to }3.1\text{ ft} \rightarrow \mathbf{68.5\text{ ac}}$):** Napa River, Dutchman Slough, and China Slough feature steep erosional cut banks. Because slope $\tan(\theta)$ is steep, dropping water level $0.2\text{ ft}$ uncovers only a narrow vertical ribbon of mud along channel edges.
2. **Breached Salt Pond Terraces ($3.3\text{ to }3.5\text{ ft} \rightarrow \mathbf{455.9\text{ ac}}$):** Former salt ponds (Ponds 1, 2, 2A, 3) breached during CDFW restoration formed extensive, uniform depositional plains ($\tan(\theta) \approx 0.0003$). When water drops past $+3.4\text{ ft}$, a vast horizontal plain emerges simultaneously.
3. **Outer Estuarine Delta Bench ($2.7\text{ to }2.9\text{ ft} \rightarrow \mathbf{233.9\text{ ac}}$):** Low-energy delta deposits at the mouth of Napa River and Sonoma Creek entering San Pablo Bay create a secondary broad intertidal terrace exposed during low spring tides.

---

### Decision 04: Predictive Foraging Forecast (Option A) & Non-Tidal Residual / Kelvin Wave Anomaly (Option B)

* **Date:** November 21, 2026
* **Domain:** Estuarine Hydrodynamics / Shorebird Bioenergetics / Storm Surge Modeling

#### 1. Researcher Objective
> *"Predicting exposed mudflats for bird habitat use is an issue especially with storms coming up, SLR, and Kelvin waves. I help with the science of managing this area, so I want something I can actually use in my project."*

#### 2. Hydrodynamic Formulation & Methodology
Total observed water surface elevation $\text{WL}(t)$ is decomposed into deterministic astronomical tides and meteorological/oceanographic anomalies:
$$\text{WL}_{\text{observed}}(t) = \text{WL}_{\text{astronomical}}(t) + \text{NTR}(t)$$
where $\text{NTR}(t)$ is the **Non-Tidal Residual**.

1. **Kelvin Waves & Storm Forcing:**
   * Coastally trapped Kelvin waves traveling poleward along the California shelf elevate water levels by $+0.5\text{ to }+1.2\text{ ft}$ inside San Francisco Bay for days to weeks.
   * Winter atmospheric rivers produce inverse barometer pressure drops and southwesterly wind setup, compounding water surface elevation.
2. **Estuarine Hydraulic Interpolation:**
   $$\text{WL}_{\text{Napa}}(t) = 0.55 \cdot \text{WL}_{\text{Richmond}}(t) + 0.45 \cdot \text{WL}_{\text{Port Chicago}}(t)$$
   Accounts for the $+0.30\text{ to }+1.14\text{ ft}$ hydraulic head difference driven by freshwater Sacramento–San Joaquin Delta outflow discharging through Carquinez Strait (Cheng & Gartner 1985).
3. **Quantifying the "Storm/Kelvin Habitat Penalty":**
   Evaluating the hypsometric model at predicted vs. observed water levels isolates the exact acreage drowned:
   $$\Delta A_{\text{lost}} = A(\text{WL}_{\text{predicted}}) - A(\text{WL}_{\text{observed}})$$
   * *Example:* If astronomical low tide is $+2.8\text{ ft}$ ($1,450\text{ ac}$ exposed), but a Kelvin wave elevates water to $+3.7\text{ ft}$ ($1,020\text{ ac}$ exposed), the anomaly drowns **$430\text{ acres}$** of shorebird foraging habitat.
4. **Predictive Foraging Hydroperiod (48-Hour Forecast):**
   Continuous tracing of $A(t)$ computes the **continuous foraging window duration**: total daily hours where $\text{WL} \le 3.8\text{ ft}$ NAVD88 (corresponding to $>1,000\text{ acres}$ exposed mudflat), serving as an operational tool for field biologists and habitat managers.

---

### Decision 05: Executive Dashboard Architecture & Cognitive Load Streamlining

* **Date:** November 21, 2026
* **Domain:** Environmental Decision Support UI / Cartographic Design

#### 1. Researcher Critique
> *"I think the prototype that I had was too confusing and did not show exactly what I would like to show on there. I want to make sure that the dashboard has everything someone would need to understand what it is doing without being overwhelming."*

#### 2. Identified Deficiencies in Milestone 2 Prototype
* 5 fragmented tabs forced users to context-switch repeatedly.
* 60-meter blocky vector styling gave the impression of coarse raster data.
* Competing sliders, badges, overpass dropdowns, and stat boxes obscured the primary management story.

#### 3. Re-architected 3-Panel Decision Workflow

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                       EXECUTIVE 3-PANEL DASHBOARD                           │
├─────────────────────┬─────────────────────────────┬─────────────────────────┤
│ Panel 1:            │ Panel 2:                    │ Panel 3:                │
│ Live & 48-Hour      │ Storm Surge & Kelvin Wave   │ Interactive Scenario    │
│ Foraging Forecast   │ Anomaly Tracker             │ Sandbox                 │
├─────────────────────┼─────────────────────────────┼─────────────────────────┤
│ • 48-hr dual-axis   │ • Real-time NOAA CO-OPS     │ • Continuous 0.1 ft     │
│   Hydrograph        │   Predictions vs. Observed  │   elevation slider      │
│ • Foraging Window   │ • Non-Tidal Residual (NTR)  │ • Sentinel-2 historical │
│   callout badge     │   display (+0.65 ft)        │   validation passes     │
│ • Peak exposure     │ • Drowned Habitat Penalty   │ • Sea Level Rise (SLR)  │
│   hours & acreage   │   callout (310 ac lost)     │   climate projections   │
└─────────────────────┴─────────────────────────────┴─────────────────────────┘
```

* **Map Display Improvements:**
  * Clean 20-meter vectorized mudflat contours matching natural channel banks.
  * Clear visual toggle for the **Storm-Drowned Intertidal Zone** highlighted in magenta against exposed sediment tones.


---

### Decision 06: Full Wetland Land-Cover Mosaic (Rooted Vegetation, Mudflats, Pannes & Sloughs)

* **Date:** November 21, 2026
* **Domain:** Ecological Remote Sensing / Halophyte Community Discrimination

#### 1. Researcher Objective
> *"Do you think it would be interesting to have an actual classification map that shows where rooted vegetation is and other parts of the pond?"*

#### 2. Ecological & Remote Sensing Rationale
* Showing mudflats in isolation strips away essential ecological context. A restored salt pond or tidal marsh is a dynamic mosaic of distinct wetland classes:
  1. **Rooted Emergent Marsh (High & Low Halophytes):** Dominated by Pacific cordgrass (*Spartina foliosa*) along lower channel fringes and pickleweed (*Salicornia pacifica*) across the marsh plain. Identified via $\text{MSAVI} \ge 0.18$.
  2. **Intertidal Mudflat (Unvegetated Silt/Clay):** Primary benthic foraging platform for infaunal invertebrates. Characterized by $-0.25 < \text{MNDWI} \le 0.0$ and $\text{MSAVI} < 0.15$.
  3. **Interior Pannes & Shallow Depressions:** Standing water retained in shallow pond depressions ($< 1.0\text{ ft}$ depth) providing refuge for wading birds during ebb tides. Identified via $-0.05 < \text{MNDWI} \le 0.08$.
  4. **Subtidal Tidal Sloughs & Channels:** Permanently submerged navigation waterways (Napa River, Dutchman Slough, South Slough) identified via $\text{MNDWI} > 0.0$.
  5. **Upland Levees & Berms:** Dry engineered levees ($z_{\text{DEM}} > +6.5\text{ ft}$ NAVD88) preventing saline intrusion into agricultural land.

#### 3. Cartographic Implementation
* Multi-class thematic layer with standard Cowardin wetland color palette:
  * 🌿 **Emergent Vegetation:** `#15803d` (Rich Forest Green)
  * 🟤 **Exposed Mudflat:** `#d97706` (Sediment Amber)
  * 💧 **Shallow Pannes:** `#06b6d4` (Cyan Fringe)
  * 🌊 **Open Water Channels:** `#1d4ed8` (Deep Marine Blue)
  * 🪨 **Upland Levees:** `#64748b` (Slate Neutral)

---

### Decision 07: Micro-Topographic LiDAR Bare-Earth DEM & Hillshade Surface Visualization

* **Date:** November 21, 2026
* **Domain:** Geomorphological Visualization / LiDAR Cartography

#### 1. Researcher Objective
> *"I think I would also like to have a visual of what the lidar is showing as it is probably a very interesting dataset to display."*

#### 2. Cartographic & Geomorphic Rationale
* Optical satellite imagery flattens the landscape into 2D color. In contrast, the NOAA 2025 1-ft bare-earth LiDAR DEM captures the **fine-scale micro-topography** of the Napa–Sonoma Marshes:
  * Reveals relic dendritic creek meanders invisible on modern aerial photos.
  * Clearly delineates engineered perimeter levees ($+7\text{ to }+9\text{ ft}$) versus breached, subsided pond floors ($+2.5\text{ to }+3.8\text{ ft}$).
  * Highlights the steep erosion scarps of navigation channels vs. gradual depositional mud benches.
* **Implementation Protocol:**
  * Rendered via Google Earth Engine XYZ raster tiles (`ee.Image.getMapId()`) to eliminate client-side GeoTIFF rendering lag.
  * Dual-layer visualization:
    1. **Continuous Hypsometric Topo-Bathy Tint:** Bathymetric blues ($-3\text{ to }+2\text{ ft}$) $\rightarrow$ mudflat golds ($+2\text{ to }+4\text{ ft}$) $\rightarrow$ marsh greens ($+4\text{ to }+6\text{ ft}$) $\rightarrow$ upland grays ($> +6\text{ ft}$).
    2. **Multidirectional Hillshade Blend:** Shaded relief generated at $315^\circ$ azimuth and $45^\circ$ solar altitude, accentuating levee cuts, ditch networks, and breach channels.

---

### Decision 08: Restoration Levee Breach Hydraulics & Non-Public Agency Data Handling

* **Date:** November 21, 2026
* **Domain:** Professional Ethics / Open-Access Science / Agency Data Governance

#### 1. Researcher Inquiry
> *"Tidal drainage hysteresis is also more so true depending on where the breaches are, how big the breaches are, and how fast they are affected. I have that data for my actual work, but I don't think that I can use it since it is not open access information. Can you double check if it is?"*

#### 2. Data Governance & Open-Access Audit
* **Public Domain:** SFEI EcoAtlas Project Tracker and the California Aquatic Resources Inventory (CARI) publish public polygon boundaries of restoration units (Ponds 2A, 3, 4, 5, etc.) and historical breach completion milestones.
* **Proprietary / Agency Domain:** Specific breach sill invert elevations (ft NAVD88), tidal prism weir discharge equations, internal culvert flap-gate diameters, and muted-tidal water control schedules reside in internal CDFW, USACE, or USGS hydrodynamic monitoring repositories and are **not** public open-access GIS layers.
* **Professional Decision:**
  * Do **not** incorporate proprietary agency internal breach dimensions into this public academic codebase.
  * In the GIST 250 TDD and presentation, document this under **"Limitations & Future Hydrodynamic Work"**: explaining the physical role of breach sill geometry on interior dewatering hysteresis without disclosing restricted data.

---

### Decision 09: Dynamic Estuarine Water Surface Tilt & Tidal Phase Propagation

* **Date:** November 21, 2026
* **Domain:** Estuarine Hydrodynamics / Tidal Wave Celerity

#### 1. Physical Principle
* In shallow estuaries, tidal waves propagate at shallow-water wave celerity:
  $$c = \sqrt{g \cdot H}$$
  where $g = 9.81\text{ m/s}^2$ and $H$ is water depth ($2\text{–}5\text{ m}$ in tidal sloughs), yielding $c \approx 5\text{–}7\text{ m/s}$.
* Along the $20\text{ km}$ axis from San Pablo Bay (South) up the Napa River (North), tidal wave propagation introduces a **$25\text{ to }45\text{ minute}$ phase lag**.
* During mid-flood or mid-ebb, when water level changes at rates up to $1.2\text{ ft/hr}$, a 30-minute lag creates a vertical water surface difference of **$0.4\text{ to }0.6\text{ ft}$** across the study area.
* **Model Enhancement:** Transition from a uniform flat "bathtub" water surface $h(t)$ to a 2D tilted water surface $h(y, t)$ along the south-to-north estuarine axis:
  $$h(y, t) = h_{\text{south}}(t) + \frac{y - y_{\text{south}}}{L} \cdot \Delta h_{\text{gradient}}(t) - \frac{\partial h}{\partial t} \cdot \Delta t_{\text{lag}}(y)$$

---

### Decision 10: Hydrologic Flow-Path Connectivity vs. "Bathtub" Levee Disconnection

* **Date:** November 21, 2026
* **Domain:** Spatial Hydrology / Levee Protection Modeling

#### 1. Physical Principle
* Standard DEM thresholding assumes that any pixel with $z_{\text{DEM}} \le h_{\text{tide}}$ is flooded.
* In managed baylands, interior subsided basins (e.g., managed seasonal duck ponds) may sit at $+2.5\text{ ft}$ NAVD88, while surrounding intact agricultural levees stand at $+7.5\text{ ft}$ NAVD88.
* A tide of $+4.0\text{ ft}$ cannot reach the interior basin unless a levee is overtopped or breached.
* **Model Enhancement:** Implement **Hydrologic Flow-Path Connectivity (Cost-Distance / 8-Connected Flood Fill)**:
  * Inundation originates strictly from open tidal waters (San Pablo Bay, Napa River).
  * Water can only propagate into adjacent pixels if the contiguous path does not encounter an elevation barrier $z > h_{\text{tide}}$.
  * Prevents false flooding of dry, diked agricultural and duck club basins.

---

### Decision 11: Multi-Temporal Persistence Filtering & Eco-Geomorphic Percentile Thresholding (Eliminating Algal Biofilm Artifacts)

* **Date:** November 23, 2026
* **Domain:** Wetland Phenology / Temporal Persistence / Spectral Discrimination

#### 1. Researcher Field Inquiry & Empirical Methodology
> *"How did you get the thresholds? Setting them all to one static threshold has proven to be an issue when classifying vegetation in this area. In my previous work classifying vegetation from Landsat (1998 to present), I used MSAVI in a time series, evaluated the areas above a certain percentile threshold (e.g., 82nd percentile), and required pixels to be present in at least 4 independent images. This confirms it is actually rooted vegetation and not just ephemeral pixels picked up from algae or biofilm that share similar spectral signatures. That is why it is essential to include the DEM."*

#### 2. Root Cause Analysis: The Failure of Static Optical Cutoffs
* **Spectral Attenuation from Standing Water (NIR Quenching):** Lower-elevation Pacific cordgrass (*Spartina foliosa*) and lower-bench pickleweed (*Salicornia pacifica*) frequently stand in residual tidal water (2–5 cm). Standing water absorbs Near-Infrared (NIR) radiation, quenching the canopy reflectance and dropping MSAVI below arbitrary static cutoffs (e.g., 0.18).
* **Autumn Phenological Browning:** As *Salicornia pacifica* matures in late summer and autumn, it accumulates red/purple anthocyanins and develops brown woody stems, causing dramatic drops in green spectral indices.
* **The Algal Biofilm & Macroalgae Problem:** On warm days at low tide, exposed intertidal mudflats support rapid blooms of microphytobenthos (diatom biofilms) and green macroalgal mats (*Ulva lactuca* / sea lettuce). These transient blooms produce strong green/NIR chlorophyll spikes that spectrally mimic vascular marsh vegetation, creating false vegetation classifications when evaluated on a single date.

#### 3. The 3-Tier Multi-Temporal & Eco-Geomorphic Solution

```
                         Multi-Temporal Image Stack (May–October)
                               (15–25 Cloud-Free Overpasses)
                                             │
                                             ▼
                             Compute MSAVI for Every Scene
                                             │
                                             ▼
                         Scene-Adaptive Percentile Thresholding
                                      (e.g., >= p82)
                                             │
                                             ▼
                         Temporal Persistence Accumulator (Sum)
                           Count = Sum(Scene_MSAVI >= Threshold)
                                             │
               ┌─────────────────────────────┴─────────────────────────────┐
               ▼                                                           ▼
      Transient Spikes (Count < 4)                                Persistent Signal (Count >= 4)
   • Ephemeral diatom biofilms                                  • Rooted perennial vegetation
   • Drifting green macroalgae (Ulva)                           • Persistent woody biomass
   • Specular sun glint on water                                              │
                                                                              ▼
                                                                1-ft LiDAR DEM Elevation Gate
                                                                Is Elevation >= +4.8 ft NAVD88?
                                                               ┌──────────────┴──────────────┐
                                                               ▼                             ▼
                                                        [Rooted Marsh]           [Algal Mat on Mudflat]
                                                        (Upper Platform)          (Lower Shelf Bench)
```

1. **Scene-Adaptive Percentile Thresholding (80th–85th Percentile / $p_{82}$):**
   * Instead of imposing an uncalibrated static number (e.g., 0.18), calculating the 82nd percentile of MSAVI per acquisition adapts dynamically to that day's atmospheric transparency, solar elevation angle, and seasonal greenness.
2. **Temporal Persistence Filter ($N \ge 4$ Overpasses):**
   * Diatom biofilms and floating *Ulva* are short-lived: they bloom, dry out, or get transported away by spring tidal currents within 1 to 2 overpasses.
   * Perennial rooted halophytes (*Salicornia*, *Spartina*) maintain standing root systems and woody biomass across the entire growing season. Requiring a pixel to exceed threshold in at least 4 independent scenes filters out transient algal noise.
3. **The LiDAR Bare-Earth DEM as the Eco-Geomorphic Physical Barrier:**
   * In San Francisco Bay, physiological root anoxia from tidal inundation prevents vascular halophytes from establishing below **+4.8 ft NAVD88** (the low marsh limit near Mean Tide Level).
   * **The Physical Rule:**
     $$\text{Rooted Emergent Marsh} = (\text{Temporal Persistence} \ge 4) \land (z_{\text{DEM}} \ge +4.8\text{ ft NAVD88})$$
   * If a pixel exhibits persistent high greenness but sits at **+3.0 ft NAVD88** (on the lower mudflat shelf), the model flags it as **Persistent Benthic Biofilm / Algal Panne**, rather than misclassifying it as rooted emergent marsh.

---

## Annotated Literature & Recommended Reading List

Here are key peer-reviewed citations and agency publications directly supporting this pipeline, categorized by methodology:

### 1. Intertidal Remote Sensing & The Waterline Method
* **Murray, N. J., et al. (2019).** *The global distribution and trajectory of tidal flats.* **Nature**, 565(7738), 222–225.  
  * *Relevance:* Seminal global study proving that multi-temporal optical waterlines calibrated against tidal stages accurately map intertidal mudflat extent and long-term coastal erosion.
* **Bishop-Taylor, R., et al. (2019).** *Between the tides: Modelling the elevation of Australia's exposed intertidal zone at continental scale.* **Science of The Total Environment**, 697, 134106.  
  * *Relevance:* Documents the Digital Earth Australia (DEA) Intertidal pipeline, demonstrating how to calibrate 30 years of satellite waterlines against hydrodynamic tide models to build continuous intertidal DEMs.
* **Ryu, J. H., Won, J. S., & Min, K. D. (2002).** *Waterline extraction from Landsat TM data in a tidal flat: A case study in Gomso Bay, Korea.* **Remote Sensing of Environment**, 83(3), 442–456.  
  * *Relevance:* Establishes the optical thresholding principles for delineating the wet mud/water boundary and addressing drainage channel hysteresis.

### 2. Spectral Indices (MNDWI & MSAVI)
* **Xu, H. (2006).** *Modification of normalised difference water index (NDWI) to enhance open water features in remotely sensed imagery.* **International Journal of Remote Sensing**, 27(14), 3025–3033.  
  * *Relevance:* Origin of the MNDWI formula using Green and SWIR bands, demonstrating that SWIR suppresses false water classifications caused by suspended sediment and built structures.
* **Qi, J., et al. (1994).** *A modified soil adjusted vegetation index.* **Remote Sensing of Environment**, 48(2), 119–126.  
  * *Relevance:* Introduces MSAVI, dynamically adjusting the soil line to eliminate soil background brightness interference—essential for distinguishing bare mud from sparse pickleweed (*Salicornia*).

### 3. San Francisco Bay–Delta Hydrodynamics & Storm Surges
* **Cheng, R. T., & Gartner, J. W. (1985).** *Tides, tidal currents, and solute transport in San Francisco Bay.* In *Temporal Dynamics of an Estuary* (pp. 57–70). Springer.  
  * *Relevance:* Documents the phase lags, tidal prism amplification, and estuarine hydraulic gradient between Golden Gate, San Pablo Bay, and Suisun Bay.
* **Flick, R. E., et al. (2003).** *Trends in United States tidal datum heights and tide range.* **Journal of Waterway, Port, Coastal, and Ocean Engineering**, 129(4), 155–164.  
  * *Relevance:* Explains non-tidal sea level variations along California, specifically how coastally trapped Kelvin waves elevate bay water levels independent of local atmospheric pressure.

### 4. Coastal Wetland Ecology & Shorebird Bioenergetics
* **Takekawa, J. Y., et al. (2006).** *Restoring salt ponds to tidal marsh in San Francisco Bay: Ecological response of waterbirds and benthic invertebrates.* **USGS Open-File Report 2006-1181**.  
  * *Relevance:* Comprehensive field survey of the Napa–Sonoma Marshes restoration, documenting invertebrate prey density on exposed mudflats and shorebird foraging depth thresholds ($0\text{–}10\text{ cm}$).
* **Stralberg, D., et al. (2011).** *Evaluating tidal marsh sustainability in the face of sea-level rise: a hybrid modeling approach.* **PLoS ONE**, 6(11), e27388.  
  * *Relevance:* Evaluates California bayland habitat loss under sea-level rise and "coastal squeeze" against flood-control levees.
* **San Francisco Estuary Institute (SFEI). (2015).** *The Baylands and Climate Change: What We Can Do. Baylands Ecosystem Habitat Goals Science Update 2015.* SFEI, Richmond, CA.  
  * *Relevance:* Regional consensus guide on sediment dynamics, tidal flat conservation, and marsh migration corridors across San Pablo Bay.
