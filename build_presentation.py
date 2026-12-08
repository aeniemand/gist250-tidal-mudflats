"""
Builds a clean, graduate-student-style 14-slide 16:9 presentation deck
(HTML + PDF) for the GIST 250 Napa-Sonoma Marshes mudflat exposure project.

Features:
- Quiet, readable editorial layout (#FDFCFA canvas, #1B2430 ink, >14:1 contrast)
- Colorblind-safe Okabe-Ito data accents (Blue #005A8D, Pine-Teal #007256,
  Ochre #B45309, Berry #9E1957) paired with labels/shapes
- Real project photographs (Napa-Sonoma aerial, SF Bay salt ponds, USFWS levee
  restoration), user's pond breach map, and live dashboard screenshots
- Dedicated plain-English explanation slides for each of the 4 validation charts
- Accessible keyboard navigation (Arrow keys, Space, N for speaker notes,
  P for 16:9 Present Mode) and clean @media print PDF export
"""

import base64
import subprocess
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
HTML_PATH = BASE_DIR / "GIST250_Final_Presentation.html"
PDF_PATH = BASE_DIR / "GIST250_Final_Presentation.pdf"


def load_svg(name: str) -> str:
    p = DATA_DIR / name
    if p.exists():
        txt = p.read_text(encoding="utf-8")
        return (
            txt.replace('width="760"', 'width="100%"')
            .replace('height="400"', "")
            .replace('height="390"', "")
            .replace('height="380"', "")
        )
    return f'<div role="img" aria-label="Missing figure {name}">Missing {name}</div>'


def load_image_data_uri(name: str) -> str:
    p = DATA_DIR / name
    if not p.exists():
        return ""
    ext = p.suffix.lower().lstrip(".")
    mime = "image/jpeg" if ext in ("jpg", "jpeg") else f"image/{ext}"
    b64 = base64.b64encode(p.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{b64}"


def build_presentation():
    svg_hydro = load_svg("validation_hydrodynamics.svg")
    svg_opt = load_svg("validation_optical_vs_lidar.svg")
    svg_wl = load_svg("validation_waterline_dem.svg")
    svg_veg = load_svg("validation_vegetation_agreement.svg")

    img_napa_aerial = load_image_data_uri("napa_sonoma_aerial.jpg")
    img_salt_ponds = load_image_data_uri("sf_bay_salt_ponds.jpg")
    img_restoration = load_image_data_uri("sf_bay_restoration.jpg")
    img_breach_map = load_image_data_uri("pond_breach_history_map.jpg")
    img_gauge_map = load_image_data_uri("gauge_location_map.png")
    img_dash_v1 = load_image_data_uri("dash_view1.png")
    img_dash_v2 = load_image_data_uri("dash_view2.png")

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1.0"/>
<title>Mapping Intertidal Mudflat Exposure — Napa–Sonoma Marshes (GIST 250)</title>
<style>
  @page {{
    size: 13.333in 7.5in;
    margin: 0;
  }}

  :root {{
    --bg: #FDFCFA;
    --surface: #F4F1EA;
    --ink: #1B2430;
    --muted: #4A5768;
    --rule: #D8D3C8;

    /* Colorblind-safe Okabe-Ito accents */
    --blue: #005A8D;
    --teal: #006D5B;
    --ochre: #A85200;
    --berry: #9E1957;
    --iris: #533B82;
  }}

  * {{ box-sizing: border-box; }}

  body {{
    margin: 0;
    padding: 0 0 64px 0;
    font-family: "Segoe UI", -apple-system, BlinkMacSystemFont, Roboto, Helvetica, Arial, sans-serif;
    background: #2B333D;
    color: var(--ink);
    line-height: 1.48;
  }}

  .skip-link {{
    position: absolute; left: -9999px; top: 8px;
    background: var(--ink); color: #fff; padding: 8px 14px; border-radius: 4px;
    font-weight: 700; z-index: 9999;
  }}
  .skip-link:focus {{ left: 12px; }}

  .slide {{
    width: 13.333in;
    height: 7.5in;
    background: var(--bg);
    position: relative;
    overflow: hidden;
    padding: 0.45in 0.58in 0.50in 0.58in;
    display: flex;
    flex-direction: column;
    page-break-after: always;
    margin: 22px auto;
    box-shadow: 0 14px 36px rgba(0, 0, 0, 0.28);
  }}

  /* Slide Title Header */
  .slide-head {{
    border-bottom: 1.5px solid var(--rule);
    padding-bottom: 9px;
    margin-bottom: 16px;
    display: flex;
    justify-content: space-between;
    align-items: baseline;
    gap: 16px;
  }}
  .section-label {{
    font-size: 9.5pt;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.9px;
    color: var(--blue);
    margin-bottom: 3px;
  }}
  h1.slide-title {{
    font-size: 21pt;
    font-weight: 700;
    color: var(--ink);
    margin: 0;
    line-height: 1.18;
    letter-spacing: -0.3px;
  }}
  .slide-index {{
    font-size: 10pt;
    font-weight: 600;
    color: var(--muted);
    white-space: nowrap;
  }}

  .slide-body {{
    flex: 1;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    min-height: 0;
  }}

  /* Clean Layout Grids */
  .split-50 {{ display: grid; grid-template-columns: 1fr 1fr; gap: 26px; flex: 1; align-items: stretch; min-height: 0; }}
  .split-55-45 {{ display: grid; grid-template-columns: 1.22fr 0.78fr; gap: 26px; flex: 1; align-items: stretch; min-height: 0; }}
  .split-60-40 {{ display: grid; grid-template-columns: 1.38fr 0.62fr; gap: 24px; flex: 1; align-items: stretch; min-height: 0; }}
  .cols-3 {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 20px; }}

  /* Minimalist Photo / Figure Containers */
  .photo-wrap {{
    display: flex;
    flex-direction: column;
    justify-content: center;
    min-height: 0;
  }}
  .photo-wrap img {{
    width: 100%;
    max-height: 5.05in;
    object-fit: cover;
    border-radius: 4px;
    border: 1px solid var(--rule);
  }}
  .photo-wrap.contain img {{
    object-fit: contain;
    background: #FFFFFF;
  }}
  .caption {{
    font-size: 9.2pt;
    color: var(--muted);
    margin-top: 6px;
    line-height: 1.35;
  }}

  .svg-wrap {{
    background: #FFFFFF;
    border: 1px solid var(--rule);
    border-radius: 4px;
    padding: 10px 12px;
    display: flex;
    flex-direction: column;
    justify-content: center;
    align-items: center;
    min-height: 0;
  }}
  .svg-wrap svg {{
    max-height: 4.95in;
    width: 100%;
    height: auto;
  }}

  /* Clean Editorial Text Blocks (no noisy boxed rainbow borders) */
  .prose-block {{
    display: flex;
    flex-direction: column;
    justify-content: center;
    gap: 13px;
  }}
  .prose-block h2 {{
    font-size: 13.5pt;
    font-weight: 700;
    color: var(--ink);
    margin: 0 0 4px 0;
  }}
  .prose-block p, .prose-block li {{
    font-size: 11.8pt;
    line-height: 1.48;
    color: var(--ink);
    margin: 0;
  }}
  .prose-block ul {{
    margin: 2px 0 0 0;
    padding-left: 19px;
    display: flex;
    flex-direction: column;
    gap: 7px;
  }}

  /* Quiet Left-Rule Callout */
  .callout {{
    background: var(--surface);
    border-left: 4px solid var(--blue);
    padding: 11px 14px;
    border-radius: 0 4px 4px 0;
  }}
  .callout.ochre {{ border-left-color: var(--ochre); }}
  .callout.teal {{ border-left-color: var(--teal); }}
  .callout.berry {{ border-left-color: var(--berry); }}
  .callout.iris {{ border-left-color: var(--iris); }}
  .callout-title {{
    font-size: 10.5pt;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.4px;
    color: var(--blue);
    margin-bottom: 4px;
  }}
  .callout.ochre .callout-title {{ color: var(--ochre); }}
  .callout.teal .callout-title {{ color: var(--teal); }}
  .callout.berry .callout-title {{ color: var(--berry); }}
  .callout.iris .callout-title {{ color: var(--iris); }}
  .callout p {{
    font-size: 11pt;
    margin: 0;
    line-height: 1.44;
  }}

  /* Clean Metric Strip */
  .metric-row {{
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 16px;
    border-top: 1.5px solid var(--rule);
    border-bottom: 1.5px solid var(--rule);
    padding: 11px 0;
  }}
  .metric-num {{
    font-size: 21pt;
    font-weight: 700;
    line-height: 1.1;
  }}
  .metric-lbl {{
    font-size: 9.8pt;
    color: var(--muted);
    margin-top: 2px;
  }}

  /* Clean Simple Table */
  table.clean-table {{
    width: 100%;
    border-collapse: collapse;
    font-size: 10.8pt;
  }}
  table.clean-table th {{
    text-align: left;
    border-bottom: 2px solid var(--ink);
    padding: 7px 8px;
    font-weight: 700;
    color: var(--ink);
  }}
  table.clean-table td {{
    padding: 7px 8px;
    border-bottom: 1px solid var(--rule);
    vertical-align: top;
  }}

  /* Timeline list */
  .breach-row {{
    display: grid;
    grid-template-columns: 74px 1fr;
    gap: 10px;
    padding: 5px 0;
    border-bottom: 1px solid var(--rule);
    font-size: 11pt;
  }}
  .breach-yr {{
    font-weight: 700;
    color: var(--ochre);
  }}

  code {{
    font-family: Consolas, "Cascadia Mono", monospace;
    background: var(--surface);
    padding: 1px 5px;
    border-radius: 3px;
    font-size: 0.91em;
  }}

  .slide-foot {{
    position: absolute;
    bottom: 0.18in;
    left: 0.58in;
    right: 0.58in;
    display: flex;
    justify-content: space-between;
    font-size: 8.8pt;
    color: var(--muted);
  }}

  /* Presenter Controls (hidden on PDF print) */
  .presenter-bar {{
    position: fixed;
    bottom: 12px;
    left: 50%;
    transform: translateX(-50%);
    background: rgba(27, 36, 48, 0.94);
    color: #FFFFFF;
    padding: 7px 14px;
    border-radius: 999px;
    display: flex;
    align-items: center;
    gap: 10px;
    z-index: 5000;
    box-shadow: 0 8px 24px rgba(0,0,0,0.35);
    font-size: 10pt;
  }}
  .presenter-btn {{
    background: #334155;
    color: #FFFFFF;
    border: 1px solid #64748B;
    border-radius: 999px;
    padding: 4px 11px;
    font-size: 9.8pt;
    font-weight: 600;
    cursor: pointer;
  }}
  .presenter-btn:hover {{ background: #475569; }}
  .presenter-btn:focus-visible, select:focus-visible {{
    outline: 3px solid #F5C26B;
    outline-offset: 2px;
  }}

  .notes-drawer {{
    position: fixed;
    bottom: 60px;
    left: 50%;
    transform: translateX(-50%);
    width: min(900px, 92vw);
    background: #1B2430;
    color: #F8FAFC;
    border: 1.5px solid #94A3B8;
    border-radius: 8px;
    padding: 13px 17px;
    z-index: 4999;
    display: none;
    box-shadow: 0 12px 30px rgba(0,0,0,0.45);
    font-size: 10.8pt;
    line-height: 1.5;
  }}
  .notes-drawer.open {{ display: block; }}

  body.present-mode {{
    overflow: hidden;
    padding: 0;
    height: 100vh;
    width: 100vw;
    display: flex;
    align-items: center;
    justify-content: center;
  }}
  body.present-mode .slide {{
    display: none;
    margin: 0;
    flex-shrink: 0;
    transform-origin: center center;
  }}
  body.present-mode .slide.active-slide {{
    display: flex;
  }}

  @media print {{
    body, body.present-mode {{
      background: #FFFFFF;
      padding: 0;
      display: block;
      overflow: visible;
    }}
    .slide, body.present-mode .slide {{
      display: flex !important;
      margin: 0;
      box-shadow: none;
      transform: none !important;
    }}
    .slide:last-of-type {{ page-break-after: auto; }}
    .presenter-bar, .notes-drawer, .skip-link {{ display: none !important; }}
  }}
</style>
</head>
<body>
<a href="#slide-1" class="skip-link">Skip to slides</a>

<!-- ======================================================================= -->
<!-- SLIDE 1: TITLE SLIDE (FULL LEFT PHOTO + CLEAN ACADEMIC TITLE)           -->
<!-- ======================================================================= -->
<section class="slide" id="slide-1" aria-label="Slide 1: Title" style="padding:0;"
  data-notes="Hi everyone! Today I'm presenting my GIST 250 project on mapping intertidal mudflat exposure across the Napa–Sonoma Marshes Wildlife Area. I'll walk through the background of these former salt ponds, why mudflats matter for local birds and resilience, how we combined NOAA tide gauges, 1-ft LiDAR, and Sentinel-2 imagery, how we checked whether the model actually works, a look at the interactive dashboard, and next steps for my thesis.">
  <div style="display:grid; grid-template-columns: 1.05fr 0.95fr; height:100%; width:100%;">
    <div style="position:relative; height:100%; overflow:hidden;">
      <img src="{img_napa_aerial}" alt="Aerial view of the Napa River, Highway 37 bridge, and Napa-Sonoma Marshes salt ponds"
           style="width:100%; height:100%; object-fit:cover;"/>
      <div style="position:absolute; bottom:10px; left:12px; right:12px; background:rgba(27,36,48,0.82); color:#fff; padding:6px 10px; font-size:8.8pt; border-radius:4px;">
        Napa River, Highway 37 &amp; Napa–Sonoma Marshes salt ponds (U.S. Army Corps of Engineers, Public Domain)
      </div>
    </div>

    <div style="padding:0.55in 0.55in 0.55in 0.48in; display:flex; flex-direction:column; justify-content:space-between;">
      <div style="font-size:10pt; font-weight:700; text-transform:uppercase; letter-spacing:1px; color:var(--blue);">
        GIST 250 Term Project &bull; Coastal GIS &amp; Remote Sensing
      </div>

      <div>
        <h1 style="font-size:28pt; font-weight:800; line-height:1.14; margin:0 0 14px 0; color:var(--ink);">
          Mapping Intertidal Mudflat Exposure in the Napa–Sonoma Marshes
        </h1>
        <p style="font-size:13pt; color:var(--muted); margin:0 0 22px 0; line-height:1.45;">
          Integrating 6-minute NOAA tide gauges, 1-foot bare-earth LiDAR, and 20-meter Sentinel-2 imagery across 100 km&sup2; of restored San Pablo Bay wetlands.
        </p>

        <div style="border-top:1.5px solid var(--rule); padding-top:14px; font-size:11pt; color:var(--ink); display:flex; flex-direction:column; gap:5px;">
          <div><strong>1. Context &amp; Importance:</strong> Salt pond history, phased breaches &amp; waterbird stakes</div>
          <div><strong>2. Methodology:</strong> Dual-gauge tides, LiDAR elevation slicing &amp; habitat fusion</div>
          <div><strong>3. Results:</strong> Exposed mudflat acres, storm surge impact &amp; 2016–2025 habitat trends</div>
          <div><strong>4. Validation:</strong> Four checks testing what satellites see vs. ground truth</div>
          <div><strong>5. Dashboard, Next Steps &amp; Reflection:</strong> Live tool, 2D WARMER plan &amp; limits of AI</div>
        </div>
      </div>

      <div style="font-size:9.5pt; color:var(--muted); display:flex; justify-content:space-between; border-top:1px solid var(--rule); padding-top:10px;">
        <span>Study Area: CDFW Wildlife Area (ds3077)</span>
        <span>Slide 1 / 17</span>
      </div>
    </div>
  </div>
</section>

<!-- ======================================================================= -->
<!-- SLIDE 2: CONTEXT — FROM INDUSTRIAL SALT PONDS TO TIDAL MARSHES          -->
<!-- ======================================================================= -->
<section class="slide" id="slide-2" aria-label="Slide 2: Salt Ponds Context"
  data-notes="To understand Napa–Sonoma Marshes, you have to picture what these ponds used to be. San Francisco Bay lost over 80% of its historic tidal wetlands, mostly diked off for agriculture and industrial salt evaporation ponds like these. Notice how flat the pond beds are, how close they sit to highways and infrastructure, and how dramatic the transition is once levees are opened back to bay tides.">
  <div class="slide-head">
    <div>
      <div class="section-label">Context &bull; Landscape History</div>
      <h1 class="slide-title">From Diked Salt Evaporation Ponds to Restored Baylands</h1>
    </div>
    <span class="slide-index">2 / 17</span>
  </div>

  <div class="slide-body">
    <div class="split-55-45">
      <div class="photo-wrap">
        <img src="{img_salt_ponds}" alt="Aerial photograph of San Francisco Bay salt evaporation ponds divided by earthen levees next to restored tidal channels and a highway"/>
        <div class="caption">San Francisco Bay salt pond complex: flat diked evaporation basins bounded by earthen levees, tidal sloughs, and urban highways (Photo: Wikimedia Commons, CC BY-SA 4.0).</div>
      </div>

      <div class="prose-block">
        <div>
          <h2>Why Salt Ponds Behave Differently</h2>
          <ul>
            <li><strong>Over 80% Bayland Loss:</strong> Most of Northern San Pablo Bay&rsquo;s historic marsh was diked into salt evaporation ponds and agricultural pastures.</li>
            <li><strong>$600M+ Restoration Effort:</strong> The <strong>100.02 km&sup2; (24,716-acre)</strong> Napa–Sonoma Marshes Wildlife Area is one of California&rsquo;s largest tidal restoration complexes.</li>
            <li><strong>Laser-Leveled Geometry:</strong> Decades of salt production left pond floors extraordinarily flat—so small changes in bay tide flood or expose huge areas at once.</li>
          </ul>
        </div>

        <div class="callout ochre">
          <div class="callout-title">Key Landscape Constraint</div>
          <p>Perimeter levees and <strong>Highway 37</strong> sit directly behind these wetlands, creating &ldquo;coastal squeeze&rdquo; where marshes cannot easily migrate inland as sea level rises.</p>
        </div>
      </div>
    </div>
  </div>

  <div class="slide-foot">
    <span>Napa–Sonoma Marshes Wildlife Area &bull; CDFW ds3077</span>
    <span>Context</span>
  </div>
</section>

<!-- ======================================================================= -->
<!-- SLIDE 3: IMPORTANCE — WATERBIRDS, RESTORATION & REAL-WORLD STAKES       -->
<!-- ======================================================================= -->
<section class="slide" id="slide-3" aria-label="Slide 3: Ecological Importance"
  data-notes="Why does mapping exact mudflat exposure matter so much? Two big reasons: first, this site has 25 years of monthly waterbird surveys from 2000 to 2025. Different bird guilds need completely different water depths—shorebirds forage on exposed tidal mudflats at low tide, while diving and dabbling ducks need calmer, deeper managed ponds. Second, 51.5% of the core mudflat flips from exposed to submerged in a single tidal cycle, and winter storms can drown those flats even during low tide.">
  <div class="slide-head">
    <div>
      <div class="section-label">Importance &bull; Ecological &amp; Management Stakes</div>
      <h1 class="slide-title">Why Mudflat Timing Matters: Bird Guilds, Tides &amp; Storms</h1>
    </div>
    <span class="slide-index">3 / 17</span>
  </div>

  <div class="slide-body">
    <div class="split-50">
      <div class="photo-wrap">
        <img src="{img_restoration}" alt="Long-reach excavator recontouring and breaching a former salt pond levee at a San Francisco Bay wildlife refuge"/>
        <div class="caption">Levee breaching and pond recontouring in San Francisco Baylands (Photo: U.S. Fish &amp; Wildlife Service, Public Domain).</div>
      </div>

      <div class="prose-block">
        <div class="metric-row">
          <div>
            <div class="metric-num" style="color:var(--ochre);">51.5%</div>
            <div class="metric-lbl">Mudflat submerged daily (747 ac swing)</div>
          </div>
          <div>
            <div class="metric-num" style="color:var(--teal);">25 Yrs</div>
            <div class="metric-lbl">Monthly waterbird surveys (2000–2025)</div>
          </div>
          <div>
            <div class="metric-num" style="color:var(--berry);">+0.94 ft</div>
            <div class="metric-lbl">Live storm surge observed Dec 4, 2026</div>
          </div>
        </div>

        <ul>
          <li><strong>Balancing Two Bird Guilds:</strong> Shorebirds rely on narrow low-tide mudflat exposure windows to feed, while diving and dabbling ducks need deeper water inside managed ponds.</li>
          <li><strong>Storm Surges Erase Low Tide:</strong> Winter Atmospheric Rivers and Kelvin waves elevate bay water by <code>+0.5 to +1.2 ft</code>, submerging foraging habitat even when tide tables predict low water.</li>
          <li><strong>Planning for Sea-Level Rise:</strong> Knowing which pond elevations flood first helps managers decide where sediment accretion or managed pond adjustments are needed.</li>
        </ul>
      </div>
    </div>
  </div>

  <div class="slide-foot">
    <span>Importance &bull; Connecting tidal hydrodynamics to 25-year avian monitoring</span>
    <span>Importance</span>
  </div>
</section>

<!-- ======================================================================= -->
<!-- SLIDE 4: CONTEXT — IN-DEPTH PHASED BREACH HISTORY (USER'S OWN MAP!)     -->
<!-- ======================================================================= -->
<section class="slide" id="slide-4" aria-label="Slide 4: Phased Breach History"
  data-notes="This map I created shows the real restoration timeline across the marsh complex. Rather than a single breach year, levees were opened over more than 20 years—starting with Pond 2A in 1995, Pond 3 in 2002, Ponds 4 & 5 in 2006, Ponds 910, WASH, and CRYS in 2008-2010, Cullinan Ranch in 2015, and Pond 6A in 2017. Meanwhile, the purple ponds (1, 1A, 2, 6, 7, 7A, 8) are intentionally kept managed. Recognizing this timeline fixed a major assumption in our satellite time series.">
  <div class="slide-head">
    <div>
      <div class="section-label">Context &bull; Site Restoration Chronology</div>
      <h1 class="slide-title">Two Decades of Phased Breaches &amp; Intentionally Managed Ponds</h1>
    </div>
    <span class="slide-index">4 / 17</span>
  </div>

  <div class="slide-body">
    <div class="split-55-45">
      <div class="photo-wrap contain">
        <img src="{img_breach_map}" alt="Map of Napa-Sonoma Marshes showing breached ponds from 1995 to 2017 in yellow-ochre and managed ponds 1, 1A, 2, 6, 7, 7A, 8 in purple"/>
        <div class="caption">Phased restoration map showing breach locations, breach years (1995–2017), and unbreached managed ponds.</div>
      </div>

      <div class="prose-block" style="justify-content:space-between;">
        <div>
          <h2>Phased Levee Breaches (Ochre)</h2>
          <div class="breach-row"><span class="breach-yr">1995</span><span><strong>Pond 2A</strong> &mdash; earliest breach (~30 yrs of sediment accretion)</span></div>
          <div class="breach-row"><span class="breach-yr">2002</span><span><strong>Pond 3</strong> &mdash; outer San Pablo Bay tidal shelf</span></div>
          <div class="breach-row"><span class="breach-yr">2006</span><span><strong>Ponds 4 &amp; 5</strong> &mdash; central Napa River corridor</span></div>
          <div class="breach-row"><span class="breach-yr">2008–10</span><span><strong>910</strong> (2008), <strong>WASH</strong> (2009), <strong>CRYS</strong> (2010)</span></div>
          <div class="breach-row"><span class="breach-yr">2015</span><span><strong>CULL</strong> (Cullinan Ranch along Hwy 37)</span></div>
          <div class="breach-row" style="border-bottom:none;"><span class="breach-yr">2017</span><span><strong>Pond 6A</strong> &mdash; most recent major breach</span></div>
        </div>

        <div class="callout iris">
          <div class="callout-title">Managed Ponds (Purple: 1, 1A, 2, 6, 7, 7A, 8)</div>
          <p>Kept diked under active water control for diving &amp; dabbling ducks. Because each pond has a different breach age and management regime, we updated our habitat mosaic to inspect <strong>12 exact satellite dates (2016–2025)</strong> rather than assuming 2016 was an &ldquo;initial breach.&rdquo;</p>
        </div>
      </div>
    </div>
  </div>

  <div class="slide-foot">
    <span>Context &bull; Breach age controls sediment elevation, vegetation maturity &amp; tidal lag</span>
    <span>Context</span>
  </div>
</section>

<!-- ======================================================================= -->
<!-- SLIDE 5: THE CORE PROBLEM — THE 11-INCH VERTICAL BAND                   -->
<!-- ======================================================================= -->
<section class="slide" id="slide-5" aria-label="Slide 5: The 11-Inch Vertical Band"
  data-notes="Here is the main geometric problem we found in the 1-ft LiDAR elevation data. 55% of all mudflat habitat—812.6 acres—sits inside an 11-inch vertical band between +3.3 and +3.9 ft NAVD88. A tiny 0.2 ft drop in water exposes 455.9 acres at once on the flat salt pond shelves. Because Sentinel-2 only flies over every 5 days at around 11 AM local time, static satellite pictures miss most of this daily change.">
  <div class="slide-head">
    <div>
      <div class="section-label">Context &bull; The Elevation Problem</div>
      <h1 class="slide-title">Why Static Satellites Fail: 55% of Mudflats Sit in an 11-Inch Band</h1>
    </div>
    <span class="slide-index">5 / 17</span>
  </div>

  <div class="slide-body">
    <div class="split-55-45">
      <div class="svg-wrap">
        <svg viewBox="0 0 540 355" role="img" aria-label="Bar chart showing cumulative exposed mudflat area at each 0.2 to 0.6 ft elevation threshold, highlighting 812.6 acres between +3.3 and +3.9 ft NAVD88">
          <rect x="0" y="0" width="540" height="355" fill="#FFFFFF"/>
          <rect x="92" y="96" width="422" height="104" fill="#FDF3E7" stroke="#A85200" stroke-width="1.5" stroke-dasharray="5 4" rx="4"/>
          <text x="504" y="116" text-anchor="end" font-size="11.5" font-weight="700" fill="#A85200">55% of mudflat habitat (812.6 ac)</text>
          <text x="504" y="132" text-anchor="end" font-size="10" fill="#5C3D1E">concentrated between +3.3&prime; and +3.9&prime; NAVD88</text>

          <line x1="92" y1="26" x2="92" y2="310" stroke="#1B2430" stroke-width="1.5"/>
          <line x1="92" y1="310" x2="514" y2="310" stroke="#1B2430" stroke-width="1.5"/>
          <text x="303" y="338" text-anchor="middle" font-size="11" font-weight="600" fill="#1B2430">Exposed Mudflat Area (Acres) Below Each Water Level</text>

          <text x="84" y="50" text-anchor="end" font-size="10.5" font-weight="600" fill="#1B2430">+5.1 ft</text>
          <rect x="92" y="36" width="12" height="20" fill="#006D5B"/>
          <text x="110" y="50" font-size="10" fill="#1B2430">40.6 ac (High Marsh Edge)</text>

          <text x="84" y="82" text-anchor="end" font-size="10.5" font-weight="600" fill="#1B2430">+4.5 ft</text>
          <rect x="92" y="68" width="32" height="20" fill="#005A8D"/>
          <text x="130" y="82" font-size="10" fill="#1B2430">119.2 ac (Upper Margin)</text>

          <text x="84" y="120" text-anchor="end" font-size="10.5" font-weight="600" fill="#1B2430">+3.9 ft</text>
          <rect x="92" y="106" width="82" height="20" fill="#A85200"/>
          <text x="180" y="120" font-size="10" fill="#1B2430">326.1 ac (Channel Flats)</text>

          <text x="84" y="168" text-anchor="end" font-size="11" font-weight="700" fill="#9E1957">+3.3 ft</text>
          <rect x="92" y="150" width="286" height="28" fill="#A85200"/>
          <text x="385" y="164" font-size="10.5" font-weight="700" fill="#9E1957">1,138.7 ac</text>
          <text x="385" y="177" font-size="9.5" fill="#1B2430">+455.9 ac flat pond floor</text>

          <text x="84" y="222" text-anchor="end" font-size="10.5" font-weight="600" fill="#1B2430">+2.9 ft</text>
          <rect x="92" y="208" width="318" height="20" fill="#005A8D"/>
          <text x="416" y="222" font-size="10" fill="#1B2430">1,270.3 ac (Slough Banks)</text>

          <text x="84" y="254" text-anchor="end" font-size="10.5" font-weight="600" fill="#1B2430">+2.7 ft</text>
          <rect x="92" y="240" width="376" height="20" fill="#006D5B"/>
          <text x="474" y="254" font-size="10" fill="#1B2430">1,504.2</text>

          <text x="84" y="286" text-anchor="end" font-size="10.5" font-weight="600" fill="#1B2430">+2.1 ft</text>
          <rect x="92" y="272" width="408" height="20" fill="#533B82"/>
          <text x="492" y="286" text-anchor="end" font-size="10" font-weight="600" fill="#FFFFFF">1,637.5 ac (Outer Shoals)</text>
        </svg>
      </div>

      <div class="prose-block">
        <div>
          <h2>What This Graph Shows</h2>
          <ul>
            <li><strong>Sharp Tipping Point:</strong> Dropping water from <code>+3.5 ft</code> to <code>+3.3 ft</code> (just 2.4 inches) uncovers <strong>455.9 acres</strong> across the flat beds of Ponds 1, 2, 2A, and 3.</li>
            <li><strong>Why Satellites Alone Fall Short:</strong> Sentinel-2 passes only every <strong>5 days</strong> at ~11 AM local time, missing nighttime or off-cycle low tides.</li>
            <li><strong>Water Interference:</strong> Turbid sediment plumes and wet mud surfaces regularly confuse optical water indices.</li>
          </ul>
        </div>

        <div class="callout">
          <div class="callout-title">Our Solution</div>
          <p>Use <strong>1-ft bare-earth LiDAR</strong> to define continuous elevation steps (0.1 ft), driven by <strong>live NOAA tide gauges</strong> rather than waiting for satellite overpasses.</p>
        </div>
      </div>
    </div>
  </div>

  <div class="slide-foot">
    <span>Context &bull; LiDAR percentiles (NAVD88): p10 = +2.82&prime;, p25 = +3.06&prime;, p50 = +3.45&prime;, p75 = +3.94&prime;</span>
    <span>Context</span>
  </div>
</section>

<!-- ======================================================================= -->
<!-- SLIDE 6: METHODOLOGY (1/3) — DATA PIPELINE & 20M RESOLUTION             -->
<!-- ======================================================================= -->
<section class="slide" id="slide-6" aria-label="Slide 6: Methodology Pipeline"
  data-notes="Here is how the automated pipeline works from start to finish. First, we pull the CDFW Wildlife Area boundary and index 599 NOAA 2025 1-ft LiDAR tiles in pure Python without downloading gigabytes of raw files. Second, we match satellite scenes and live 6-minute observations to two NOAA tide gauges. Third, we run Earth Engine at native 20m resolution—matching Sentinel-2's SWIR band rather than faking 1m resolution. Fourth, everything compiles into an interactive HTML dashboard.">
  <div class="slide-head">
    <div>
      <div class="section-label">Methodology &bull; Data Pipeline</div>
      <h1 class="slide-title">Automated Workflow: Matching LiDAR, Tides &amp; 20m Satellite Imagery</h1>
    </div>
    <span class="slide-index">6 / 17</span>
  </div>

  <div class="slide-body">
    <table class="clean-table" style="margin-bottom:14px;">
      <thead>
        <tr>
          <th style="width:18%;">Pipeline Stage</th>
          <th style="width:32%;">Data Sources</th>
          <th style="width:50%;">What It Does &amp; Why</th>
        </tr>
      </thead>
      <tbody>
        <tr>
          <td><strong>1. Study Grid &amp; LiDAR</strong></td>
          <td>CDFW <code>ds3077</code> + NOAA OCM 2025 Hydro-flattened 1-ft DEM</td>
          <td>Filters 16,260 statewide LiDAR tiles down to <strong>599 intersecting tiles</strong> (272 exact overlap) in NAVD88 GEOID18 (<code>EPSG:6360</code>).</td>
        </tr>
        <tr>
          <td><strong>2. Dual-Gauge Tides</strong></td>
          <td>NOAA CO-OPS 6-min data (Richmond &amp; Port Chicago)</td>
          <td>Interpolates local Napa water level at exact satellite timestamps and pulls live + 48-hour forecast telemetry.</td>
        </tr>
        <tr>
          <td><strong>3. Cloud Classification</strong></td>
          <td>Google Earth Engine: Sentinel-2 L2A + <code>USGS 3DEP 1m</code></td>
          <td>Computes <code>MNDWI</code> (water) &amp; <code>MSAVI</code> (vegetation) at <strong>native 20m</strong> scale and fuses with DEM elevation across 12 clear dates.</td>
        </tr>
        <tr>
          <td><strong>4. Interactive Tool</strong></td>
          <td>Standalone <code>dashboard_v2.html</code> (Leaflet + Chart.js)</td>
          <td>Combines 0.1-ft inundation slicing, storm surge tracking, multi-date habitat mosaics, and LiDAR relief in one portable file.</td>
        </tr>
      </tbody>
    </table>

    <div class="split-50" style="flex:0 0 auto;">
      <div class="callout">
        <div class="callout-title">Respecting Sensor Limits (20m Native Scale)</div>
        <p>Sentinel-2&rsquo;s SWIR Band 11 (which separates water from wet mud) has <strong>20-meter pixels</strong>. Early 60m vector exports were too blocky, while 1m resampling would create false precision—so all optical classifications stay at native <strong>20m</strong> (<code>1,600 m&sup2;</code> minimum mapping unit).</p>
      </div>
      <div class="callout teal">
        <div class="callout-title">Vertical Datum Consistency</div>
        <p>All LiDAR elevations, 3DEP rasters, and NOAA tide gauges are locked to <strong>NAVD88 (GEOID18)</strong>, with <code>MLLW = NAVD88 + 3.12 ft</code> displayed for coastal reference.</p>
      </div>
    </div>
  </div>

  <div class="slide-foot">
    <span>Methodology &bull; Pure Python standard library + Google Earth Engine</span>
    <span>Methodology</span>
  </div>
</section>

<!-- ======================================================================= -->
<!-- SLIDE 7: METHODOLOGY (2/3) — DUAL-GAUGE TIDES & STORM SURGE (NTR)       -->
<!-- ======================================================================= -->
<section class="slide" id="slide-7" aria-label="Slide 7: Dual-Gauge Hydrodynamics"
  data-notes="Because Napa-Sonoma Marshes sits between San Pablo Bay and Carquinez Strait, one tide gauge isn't enough. We weight Richmond (#9414863) at 55% for the ocean pulse and Port Chicago (#9415144) at 45% for the Suisun/Delta end. Subtracting predicted astronomical tide from observed water gives us the Non-Tidal Residual—storm surge and Kelvin waves. On Dec 4, 2026, live gauges showed +0.94 ft of storm setup.">
  <div class="slide-head">
    <div>
      <div class="section-label">Methodology &bull; Estuarine Hydrodynamics</div>
      <h1 class="slide-title">Dual-Gauge Tide Interpolation &amp; Non-Tidal Residual (Storm Surge)</h1>
    </div>
    <span class="slide-index">7 / 17</span>
  </div>

  <div class="slide-body">
    <div class="split-55-45">
      <div class="photo-wrap contain">
        <img src="{img_gauge_map}" alt="Satellite map of San Pablo Bay, Carquinez Strait, and Suisun Bay showing labeled pins for NOAA Richmond #9414863, NOAA Port Chicago #9415144, NOAA Martinez #9415102, and the Napa-Sonoma Marshes boundary" style="max-height:4.85in;"/>
        <div class="caption">Geographic locations of NOAA tide gauges across San Pablo Bay &amp; Carquinez Strait relative to Napa–Sonoma Marshes (Basemap: Esri World Imagery).</div>
      </div>

      <div class="prose-block">
        <div>
          <h2>Separating Tide Tables from Real Weather</h2>
          <ul>
            <li><strong>Why Blend Two Stations?</strong> Water levels differ by up to <strong>1.04 ft</strong> between Richmond and Napa during flood/ebb tides because of river outflow and Carquinez Strait constriction.</li>
            <li><strong>Non-Tidal Residual (<code>NTR = Observed &minus; Predicted</code>):</strong> Measures how much storms, wind setup, and coastal Kelvin waves raise water above the astronomical forecast.</li>
            <li><strong>48-Hour Operational Window:</strong> The dashboard fetches live 6-minute observations + 48-hr NOAA predictions and computes how many hours per day drop below <code>+3.8 ft NAVD88</code>.</li>
          </ul>
        </div>

        <div class="callout berry">
          <div class="callout-title">Real-World Storm Example (Dec 4, 2026)</div>
          <p>NOAA gauges measured <strong>+0.94 ft of live NTR</strong> above predicted tide—submerging over <strong>265 acres</strong> of intertidal mudflat compared to astronomical tide alone.</p>
        </div>
      </div>
    </div>
  </div>

  <div class="slide-foot">
    <span>Methodology &bull; Dual-station estuarine interpolation + NOAA CO-OPS 6-minute API</span>
    <span>Methodology</span>
  </div>
</section>

<!-- ======================================================================= -->
<!-- SLIDE 8: METHODOLOGY (3/3) — DEM + MSAVI + MNDWI HABITAT FUSION         -->
<!-- ======================================================================= -->
<section class="slide" id="slide-8" aria-label="Slide 8: Habitat Mosaic Classification"
  data-notes="For mapping wetland habitats across 2016 to 2025, pure optical vegetation indices miss autumn pickleweed once it turns brown and woody. At the same time, an earlier rule that labeled everything above +7 ft as grey 'upland levee' misclassified vegetated levee slopes! We fixed both by combining DEM elevation with MSAVI and MNDWI so vegetated berms stay mapped as vegetation and only bare gravel levee crests stay grey.">
  <div class="slide-head">
    <div>
      <div class="section-label">Methodology &bull; Habitat Classification</div>
      <h1 class="slide-title">DEM + MSAVI + MNDWI Fusion: Fixing Vegetation &amp; Levee Errors</h1>
    </div>
    <span class="slide-index">8 / 17</span>
  </div>

  <div class="slide-body">
    <table class="clean-table" style="margin-bottom:14px;">
      <thead>
        <tr>
          <th style="width:25%;">Habitat Class</th>
          <th style="width:43%;">Elevation + Spectral Decision Rule</th>
          <th style="width:32%;">What Problem This Solves</th>
        </tr>
      </thead>
      <tbody>
        <tr>
          <td><strong style="color:var(--teal);">Emergent Marsh &amp; Vegetated Berms</strong></td>
          <td><code>MSAVI &ge; 0.18</code> OR (<code>DEM &ge; 5.0&prime; &amp; MNDWI &lt; 0.05 &amp; MSAVI &ge; 0.08</code>)</td>
          <td>Recovers brownish autumn pickleweed AND ensures vegetated levees/berms map as vegetation (<code>4,347–5,903 ac</code>), not bare levees.</td>
        </tr>
        <tr>
          <td><strong style="color:var(--ochre);">Intertidal Mudflat &amp; Pond Floors</strong></td>
          <td><code>2.0 &le; DEM &lt; 5.0&prime;</code> &amp; <code>-0.25 &lt; MNDWI &le; 0.0</code> (not marsh/water)</td>
          <td>Prevents green algal biofilms below <code>+2.0 ft</code> or dry uplands above <code>+5.0 ft</code> from skewing mudflat totals.</td>
        </tr>
        <tr>
          <td><strong style="color:var(--blue);">Subtidal &amp; Shallow Pannes</strong></td>
          <td><code>MNDWI &gt; 0</code> (<code>DEM &lt; 4.5&prime;</code>) or deep channel floor (<code>DEM &lt; 1.5&prime;</code>)</td>
          <td>Keeps deep turbid channels blue during sediment plumes; separates shallow pond pannes (<code>-0.04 &lt; MNDWI &le; 0.05</code>).</td>
        </tr>
        <tr>
          <td><strong style="color:var(--muted);">Bare Levee Crests / Roads</strong></td>
          <td><code>DEM &gt; 7.0&prime;</code> &amp; <code>MSAVI &lt; 0.08</code></td>
          <td>Restricts slate-grey levee class strictly to unvegetated gravel crests &amp; roads (<code>34.7–117.6 ac</code> vs. <code>1,762 ac</code> before).</td>
        </tr>
      </tbody>
    </table>

    <div class="callout teal">
      <div class="callout-title">12 Cloud-Free Acquisition Dates (2016–2025, &lt;0.05% Cloud)</div>
      <p>Users can pick any date from 2016 to 2025 (<code>2016-06-24</code>, <code>2017-10-07</code>, <code>2018-10-12</code>, <code>2019-09-12</code>, <code>2020-10-16</code>, <code>2021-10-16</code>, <code>2022-09-06</code>, <code>2023-10-06</code>, <code>2024-09-30</code>, <code>2025-08-01</code>, <code>2025-09-15</code>, <code>2025-10-20</code>), automatically paired with its real NOAA overpass tide.</p>
    </div>
  </div>

  <div class="slide-foot">
    <span>Methodology &bull; Eco-Geomorphic Topo-Spectral Fusion in Google Earth Engine</span>
    <span>Methodology</span>
  </div>
</section>

<!-- ======================================================================= -->
<!-- SLIDE 9: RESULTS (1/2) — MUDFLAT EXPOSURE CURVE & STORM IMPACT          -->
<!-- ======================================================================= -->
<section class="slide" id="slide-9" aria-label="Slide 9: Results — Mudflat Exposure & Storm Surge"
  data-notes="Here are the core quantitative results we measured for Napa–Sonoma Marshes. First, mudflat exposure swings dramatically across a normal tide: 1,452 acres optically (1,250 acres on the LiDAR curve) at the lowest summer tide (+2.96 ft on Aug 1, 2025) down to just 18 acres on the LiDAR curve at +5.89 ft high tide. Second, 55% of all mudflat habitat (812.6 acres) sits inside an 11-inch band between +3.3 and +3.9 ft, with 455.9 acres flooding in a single 0.2-foot step across the flat salt pond shelves. Third, running live NOAA gauges on December 4, 2026 showed a +0.94 ft storm surge that drowned over 265 acres mid-day and left a 10.1-hour exposure window below +3.8 ft.">
  <div class="slide-head">
    <div>
      <div class="section-label">Results (1 of 2) &bull; Mudflat Area, Elevation &amp; Storm Loss</div>
      <h1 class="slide-title">How Much Mudflat Is Exposed—and How Fast Does It Disappear?</h1>
    </div>
    <span class="slide-index">9 / 17</span>
  </div>

  <div class="slide-body">
    <div class="metric-row" style="margin-bottom:14px;">
      <div>
        <div class="metric-num" style="color:var(--ochre);">1,452 ac <span style="font-size:13pt; color:var(--muted); font-weight:600;">(1,250 LiDAR)</span></div>
        <div class="metric-lbl">Exposed mudflat at lowest 2025 spring tide (<code>+2.96 ft</code>, Aug 1)</div>
      </div>
      <div>
        <div class="metric-num" style="color:var(--blue);">812.6 ac <span style="font-size:13pt; color:var(--muted); font-weight:600;">(55% of total)</span></div>
        <div class="metric-lbl">Concentrated inside one 11-inch band (<code>+3.3 to +3.9 ft</code>)</div>
      </div>
      <div>
        <div class="metric-num" style="color:var(--berry);">265+ ac drowned</div>
        <div class="metric-lbl">Lost to live <code>+0.94 ft</code> storm NTR on Dec 4, 2026 (10.1 hr window &le; 3.8&prime;)</div>
      </div>
    </div>

    <table class="clean-table" style="margin-bottom:12px;">
      <thead>
        <tr>
          <th style="width:24%;">Tidal Scenario / Benchmark</th>
          <th style="width:18%;">Napa Water Level</th>
          <th style="width:20%;">Exposed Mudflat</th>
          <th style="width:38%;">Key Result</th>
        </tr>
      </thead>
      <tbody>
        <tr>
          <td><strong>Extreme Low Ebb</strong> (Model Floor)</td>
          <td><code>+1.50 ft</code> NAVD88</td>
          <td><strong>1,650.0 ac</strong></td>
          <td>Full connected intertidal shelf + outer delta shoals exposed.</td>
        </tr>
        <tr>
          <td><strong>Lowest 2025 Benchmark</strong> (Aug 1)</td>
          <td><code>+2.96 ft</code> NAVD88</td>
          <td><strong>1,250.1 ac</strong> (LiDAR)<br/><span style="font-size:9.5pt;color:var(--muted);">1,452.0 ac optical</span></td>
          <td>Extensive mudflats exposed across breached Pond 2A, 3, 4, 5 &amp; CULL.</td>
        </tr>
        <tr>
          <td><strong>Restored Pond Shelf</strong> (+3.3 ft)</td>
          <td><code>+3.30 ft</code> NAVD88</td>
          <td><strong>1,138.7 ac</strong> &rarr; <strong>682.8 ac</strong></td>
          <td><strong>455.9 acres</strong> flood or emerge across just a <code>0.2 ft</code> (2.4-inch) change.</td>
        </tr>
        <tr>
          <td><strong>High Tide Benchmark</strong> (Oct 20)</td>
          <td><code>+5.89 ft</code> NAVD88</td>
          <td><strong>18.2 ac</strong> (LiDAR)<br/><span style="font-size:9.5pt;color:var(--muted);">704.8 ac optical bias</span></td>
          <td><strong>98.5%</strong> of tidally connected mudflat submerged beneath bay water.</td>
        </tr>
      </tbody>
    </table>

    <div class="callout berry">
      <div class="callout-title">Operational Storm Result (Dec 4, 2026 Live NOAA Run)</div>
      <p>Observed bay levels ran <code>+0.93 to +0.97 ft</code> above predicted tides all morning—reducing the daily low-tide foraging window (<code>&le; +3.8 ft</code>) to <strong>10.1 hours</strong> and drowning <strong>265.3 acres</strong> at mid-day high water.</p>
    </div>
  </div>

  <div class="slide-foot">
    <span>Results &bull; Quantitative mudflat exposure &amp; hydrodynamic findings (data/mudflat_exposure_summary.json)</span>
    <span>Results</span>
  </div>
</section>

<!-- ======================================================================= -->
<!-- SLIDE 10: RESULTS (2/2) — 2016–2025 HABITAT MOSAIC & MARSH RECOVERY     -->
<!-- ======================================================================= -->
<section class="slide" id="slide-10" aria-label="Slide 10: Results — 2016-2025 Habitat Mosaic"
  data-notes="Here is our second set of results: what we actually found when mapping wetland habitats across the 2016 to 2025 Sentinel-2 archive with DEM + MSAVI + MNDWI fusion. First, vegetation (emergent marsh plus vegetated berms and levees) consistently covered 4,347 to 5,903 acres—and our elevation rule recovered 764 acres of senescent autumn marsh in 2025 and 1,000 acres in 2022 that greenness alone missed! Second, fixing the levee rule dropped false 'bare levee' area from 1,762 acres down to just 35–118 acres of actual gravel roads and crests. Third, mudflat and pond-floor acreage varied from 3,281 acres at the +1.24 ft 2016 low tide (before Pond 6A was breached) down to 451–1,125 acres in 2025, proving how strongly overpass tide and breach age control what satellites see.">
  <div class="slide-head">
    <div>
      <div class="section-label">Results (2 of 2) &bull; Multi-Year Habitat Mapping (2016–2025)</div>
      <h1 class="slide-title">10-Year Habitat Results: Vegetation Recovery, Levees &amp; Tidal Stage</h1>
    </div>
    <span class="slide-index">10 / 17</span>
  </div>

  <div class="slide-body">
    <table class="clean-table" style="margin-bottom:12px;">
      <thead>
        <tr>
          <th style="width:18%;">Overpass Date</th>
          <th style="width:16%;">Bay Tide (NAVD88)</th>
          <th style="width:18%;">Marsh &amp; Veg Berms</th>
          <th style="width:18%;">Mudflat &amp; Pond Floors</th>
          <th style="width:15%;">Subtidal / Flooded</th>
          <th style="width:15%;">Bare Levee Crests</th>
        </tr>
      </thead>
      <tbody>
        <tr>
          <td><strong>2016-06-24</strong><br/><span style="font-size:9pt;color:var(--muted);">Pre-Pond 6A breach</span></td>
          <td><code>+1.24 ft</code> (Low)</td>
          <td><strong style="color:var(--teal);">5,207.8 ac</strong></td>
          <td><strong style="color:var(--ochre);">3,281.1 ac</strong></td>
          <td>4,399.1 ac</td>
          <td>38.5 ac</td>
        </tr>
        <tr>
          <td><strong>2017-10-07</strong><br/><span style="font-size:9pt;color:var(--muted);">Pond 6A breach yr</span></td>
          <td><code>+4.83 ft</code> (Mid-Hi)</td>
          <td><strong style="color:var(--teal);">5,048.8 ac</strong></td>
          <td><strong style="color:var(--ochre);">1,152.5 ac</strong></td>
          <td>7,104.2 ac</td>
          <td>37.4 ac</td>
        </tr>
        <tr>
          <td><strong>2019-09-12</strong></td>
          <td><code>+4.74 ft</code> (Mid-Hi)</td>
          <td><strong style="color:var(--teal);">5,269.3 ac</strong></td>
          <td><strong style="color:var(--ochre);">762.0 ac</strong></td>
          <td>7,742.7 ac</td>
          <td>34.7 ac</td>
        </tr>
        <tr>
          <td><strong>2022-09-06</strong></td>
          <td><code>+5.11 ft</code> (High)</td>
          <td><strong style="color:var(--teal);">4,411.6 ac</strong></td>
          <td><strong style="color:var(--ochre);">538.9 ac</strong></td>
          <td>8,099.4 ac</td>
          <td>104.6 ac</td>
        </tr>
        <tr>
          <td><strong>2025-08-01</strong></td>
          <td><code>+2.96 ft</code> (Low Ebb)</td>
          <td><strong style="color:var(--teal);">5,903.2 ac</strong></td>
          <td><strong style="color:var(--ochre);">1,125.2 ac</strong></td>
          <td>6,812.2 ac</td>
          <td>34.7 ac</td>
        </tr>
        <tr>
          <td><strong>2025-10-20</strong></td>
          <td><code>+5.89 ft</code> (High)</td>
          <td><strong style="color:var(--teal);">4,845.1 ac</strong></td>
          <td><strong style="color:var(--ochre);">451.1 ac</strong></td>
          <td>7,705.5 ac</td>
          <td>97.8 ac</td>
        </tr>
      </tbody>
    </table>

    <div class="split-50" style="flex:0 0 auto;">
      <div class="callout teal">
        <div class="callout-title">Vegetation &amp; Levee Mapping Gains</div>
        <p>DEM + MSAVI fusion recovered <strong>+764.4 ac</strong> (Oct 2025) and <strong>+1,000.2 ac</strong> (Sep 2022) of senescent pickleweed missed by optical-only thresholds, while mapping vegetated berms properly reduced bare levees from <code>1,762 ac</code> to <strong>35–118 ac</strong>.</p>
      </div>
      <div class="callout ochre">
        <div class="callout-title">Why Tide &amp; Breach History Drive the Numbers</div>
        <p>Even within 2025, mudflat area more than doubles between <code>+5.89 ft</code> (<strong>451 ac</strong>) and <code>+2.96 ft</code> (<strong>1,125 ac</strong>)—and <code>2016-06-24</code> reflects both an extreme <code>+1.24 ft</code> low tide and unbreached Pond 6A.</p>
      </div>
    </div>
  </div>

  <div class="slide-foot">
    <span>Results &bull; Authentic 20m Google Earth Engine pixel areas across 2016–2025 scenes</span>
    <span>Results</span>
  </div>
</section>

<!-- ======================================================================= -->
<!-- SLIDE 11: VALIDATION 1 — DUAL-GAUGE BLIND TEST AT MARTINEZ              -->
<!-- ======================================================================= -->
<section class="slide" id="slide-11" aria-label="Slide 11: Validation Check 1 — Tide Gauges"
  data-notes="Now let's verify that those results hold up, starting with the tide math. Because there's no NOAA gauge inside Napa–Sonoma Marshes, we tested our two-gauge formula on a third middle station—NOAA Martinez (#9415102)—across all 24 satellite passes. Why not just use Richmond? Richmond alone misses Martinez by up to 1.99 ft because tidal waves travel across the bay and Delta outflow tilts the water surface. Blending Richmond + Port Chicago cuts error by 87.5% down to 0.12 ft (~1.5 inches). And why didn't we just use Martinez alone? Martinez sits inside Carquinez Strait off to one side, whereas Richmond + Port Chicago bracket both San Pablo Bay and the Delta—and keeping Martinez out gave us an honest independent test.">
  <div class="slide-head">
    <div>
      <div class="section-label">Validation (1 of 4) &bull; Testing the Tide Interpolation</div>
      <h1 class="slide-title">Check 1: Does Blending Two Tide Gauges Actually Beat One?</h1>
    </div>
    <span class="slide-index">11 / 17</span>
  </div>

  <div class="slide-body">
    <div class="split-60-40">
      <div class="svg-wrap">{svg_hydro}</div>

      <div class="prose-block">
        <div>
          <h2>How to Read This Chart</h2>
          <ul>
            <li><strong>The Test:</strong> Because no NOAA gauge sits inside Napa–Sonoma Marshes, we tested our two-gauge formula on a third middle station (<strong>Martinez #9415102</strong>) across all 24 satellite passes.</li>
            <li><strong>The Dashed 1:1 Line:</strong> X-axis = Martinez&rsquo;s real measured tide; Y-axis = our predicted tide. Dots right on the diagonal = exact match.</li>
            <li><strong>Orange (Richmond Only) vs. Blue (Dual-Gauge):</strong> Using Richmond alone misses by up to <code>1.99 ft</code> (phase lag &amp; Delta tilt); blending Richmond + Port Chicago hugs the line (<code>R&sup2; = 0.994</code>).</li>
          </ul>
        </div>

        <div class="callout">
          <div class="callout-title">Significance &amp; Why Not Martinez Alone?</div>
          <p>Blending both gauges cut tide error by <strong>87.5%</strong> (<code>0.98 &rarr; 0.12 ft</code>). Richmond + Port Chicago <strong>bracket</strong> both San Pablo Bay and the Delta, while keeping Martinez independent let us prove the interpolation works without guessing.</p>
        </div>
      </div>
    </div>
  </div>

  <div class="slide-foot">
    <span>Validation &bull; Independent Leave-One-Gauge test at NOAA Martinez #9415102 (n = 24 overpasses)</span>
    <span>Validation</span>
  </div>
</section>

<!-- ======================================================================= -->
<!-- SLIDE 12: VALIDATION 2 — WHY RAW SATELLITE MUDFLAT AREA IS NOISY        -->
<!-- ======================================================================= -->
<section class="slide" id="slide-12" aria-label="Slide 12: Validation Check 2 — Optical vs LiDAR"
  data-notes="Second check: why did we stop trusting raw Sentinel-2 mudflat area by itself? On this graph, the x-axis is bay water level and the y-axis is mudflat acres. Physically, as the tide rises from left to right, mudflat area MUST go down smoothly like the blue LiDAR curve. But look at the pink dots—those are what raw Sentinel-2 optical imagery mapped on 11 clear days. On August 11, swirling muddy sediment in the water tricked the satellite into seeing 3,065 acres (more than double!). And at high tide (+5.89 ft), wet edges still mapped 705 acres when almost everything was flooded. That's why we use the LiDAR curve for continuous mudflat tracking.">
  <div class="slide-head">
    <div>
      <div class="section-label">Validation (2 of 4) &bull; Optical vs. Physical Elevation</div>
      <h1 class="slide-title">Check 2: Why Raw Satellite Imagery Miscounts Mudflats</h1>
    </div>
    <span class="slide-index">12 / 17</span>
  </div>

  <div class="slide-body">
    <div class="split-60-40">
      <div class="svg-wrap">{svg_opt}</div>

      <div class="prose-block">
        <div>
          <h2>How to Read This Chart</h2>
          <ul>
            <li><strong>Blue Curve (LiDAR Model):</strong> As water level rises (left &rarr; right), exposed mudflat strictly decreases—just as physics requires.</li>
            <li><strong>Pink Dots (Raw Satellite):</strong> What Sentinel-2 MNDWI/MSAVI counted on 11 cloud-free days (<code>R&sup2; = 0.41–0.43</code>).</li>
            <li><strong>Aug 11 Spike (<code>3,065 ac</code>):</strong> Wind-driven sediment plumes in shallow water looked like bare brown mud to the satellite.</li>
            <li><strong>High-Tide Bias (<code>705 ac</code> @ <code>+5.89&prime;</code>):</strong> Damp shoreline pixels fool optical thresholds at high tide.</li>
          </ul>
        </div>

        <div class="callout ochre">
          <div class="callout-title">Significance for This Project</div>
          <p>Earlier drafts claimed <code>R&sup2; = 0.94</code>; checking the real data exposed why raw optical area fails during sediment plumes and high tides—proving why anchoring to <strong>1-ft LiDAR</strong> is essential.</p>
        </div>
      </div>
    </div>
  </div>

  <div class="slide-foot">
    <span>Validation &bull; 11 cloud-clear Sentinel-2 scenes (Aug–Oct 2025) vs. 1-ft LiDAR hypsometry</span>
    <span>Validation</span>
  </div>
</section>

<!-- ======================================================================= -->
<!-- SLIDE 13: VALIDATION 3 — THE +3.45 FT WATERLINE PLATEAU                 -->
<!-- ======================================================================= -->
<section class="slide" id="slide-13" aria-label="Slide 13: Validation Check 3 — Waterline Plateau"
  data-notes="Check 3 was actually an unexpected scientific discovery. On each clear satellite date, we extracted the exact water's edge seen by Sentinel-2 and checked what LiDAR elevation those shoreline pixels sat on. If ponds filled completely like a bathtub, the waterline elevation (y-axis) would match the bay tide (x-axis) along the diagonal line. At low tides (~3 ft), they match! But as the bay rises to +5 or +6 ft, the satellite waterline flattens out around +3.45 ft. Why? Narrow levee breaches choke incoming water and steep vegetated marsh banks stop the waterline from spreading smoothly—proving muted pond hydraulics!">
  <div class="slide-head">
    <div>
      <div class="section-label">Validation (3 of 4) &bull; Waterline Elevation Discovery</div>
      <h1 class="slide-title">Check 3: The +3.45 ft Plateau Reveals Muted Pond Hydraulics</h1>
    </div>
    <span class="slide-index">13 / 17</span>
  </div>

  <div class="slide-body">
    <div class="split-60-40">
      <div class="svg-wrap">{svg_wl}</div>

      <div class="prose-block">
        <div>
          <h2>How to Read This Chart</h2>
          <ul>
            <li><strong>X-Axis vs. Y-Axis:</strong> Compares NOAA bay water level (x) against the LiDAR elevation of the water&rsquo;s edge visible in Sentinel-2 (y).</li>
            <li><strong>Low Tide Match (<code>~3.0–3.4 ft</code>):</strong> At low tide, the satellite shoreline sits right at the predicted bay water level.</li>
            <li><strong>High Tide Plateau (<code>+3.45 ft</code>):</strong> Above <code>+4 ft</code>, the observed shoreline stalls flat near <code>+3.45 ft</code> instead of climbing to <code>+5.9 ft</code> (<code>R&sup2; = 0.25</code>).</li>
          </ul>
        </div>

        <div class="callout berry">
          <div class="callout-title">Significance for This Project</div>
          <p>Breached ponds do <strong>not</strong> flood instantaneously like an open bathtub. Narrow levee breaches and steep vegetated marsh scarps choke and delay high-tide inflow—a critical physical finding we need interior water loggers to model next.</p>
        </div>
      </div>
    </div>
  </div>

  <div class="slide-foot">
    <span>Validation &bull; Median &amp; IQR LiDAR elevation along Sentinel-2 waterlines (n = 10 clean scenes)</span>
    <span>Validation</span>
  </div>
</section>

<!-- ======================================================================= -->
<!-- SLIDE 14: VALIDATION 4 — 29-SCENE VEGETATION & BIOFILM CHECK            -->
<!-- ======================================================================= -->
<section class="slide" id="slide-14" aria-label="Slide 14: Validation Check 4 — Vegetation & Biofilm"
  data-notes="Check 4 tests our marsh vegetation map. How do we know our single-date DEM + MSAVI rule isn't hallucinating marsh? We stacked all 29 growing-season Sentinel-2 scenes from May to October 2025 to build a seasonal vegetation persistence baseline and compared them pixel by pixel. They agree 87.3% of the time! Even better, our elevation rules recovered 764 to 1,000 acres of brownish autumn pickleweed that optical-only thresholds missed, while excluding 1,020 acres of seasonal algal biofilm growing on low mudflats.">
  <div class="slide-head">
    <div>
      <div class="section-label">Validation (4 of 4) &bull; Marsh Classification Accuracy</div>
      <h1 class="slide-title">Check 4: 87.3% Vegetation Agreement &amp; Filtering Mudflat Algae</h1>
    </div>
    <span class="slide-index">14 / 17</span>
  </div>

  <div class="slide-body">
    <div class="split-60-40">
      <div class="svg-wrap">{svg_veg}</div>

      <div class="prose-block">
        <div>
          <h2>How to Read This Chart</h2>
          <ul>
            <li><strong>The Benchmark:</strong> We built an independent reference map from <strong>29 growing-season scenes</strong> (May–Oct 2025) showing where vegetation persisted across the summer.</li>
            <li><strong>87.3% Agreement:</strong> Our single-date <code>DEM + MSAVI</code> classification matches the 29-scene reference with <strong>87.25%</strong> overall agreement (<code>&kappa; = 0.649</code>) and +11% IoU accuracy over optical-only.</li>
            <li><strong>Catching Both Errors:</strong> Recovers <strong>+764 ac (2025)</strong> &amp; <strong>+1,000 ac (2022)</strong> of senescent pickleweed while excluding <strong>1,020 ac</strong> of low-elevation mudflat algal biofilm.</li>
          </ul>
        </div>

        <div class="callout teal">
          <div class="callout-title">Significance for This Project</div>
          <p>Proves that combining elevation with spectral greenness lets a <strong>single cloud-free scene</strong> separate real rooted marsh from temporary summer algae blooms on mudflats.</p>
        </div>
      </div>
    </div>
  </div>

  <div class="slide-foot">
    <span>Validation &bull; Cross-validated against 29-scene Sentinel-2 persistence stack (May–Oct 2025)</span>
    <span>Validation</span>
  </div>
</section>

<!-- ======================================================================= -->
<!-- SLIDE 15: LIVE DASHBOARD SCREENSHOTS & RECONCILIATION                   -->
<!-- ======================================================================= -->
<section class="slide" id="slide-15" aria-label="Slide 15: Dashboard Screenshots"
  data-notes="Here are actual screenshots of the working dashboard we built—and I'll open it live right after this slide. On the left is View 1, showing real-time Dec 4 NOAA 6-minute tides (+6.37 ft with +0.94 ft storm surge), the daily mudflat exposure window (10.1 hours below +3.8 ft), and live synchronized storm-drowned acres. On the right is View 2 on August 1, 2025 (+2.96 ft low tide), with the 12-date habitat mosaic and the yellow LiDAR mudflat overlay turned on. Notice that the overlay (1,250 ac) and mosaic mudflat (1,125 ac) differ slightly at low tide—and diverge more at high tide—because the overlay tracks only tidally connected 2025-08-01 mudflats while the mosaic maps all bare +2-5 ft pond floors including managed ponds.">
  <div class="slide-head">
    <div>
      <div class="section-label">Prototype &bull; Interactive Decision Support</div>
      <h1 class="slide-title">The Working Dashboard: Live Forecast, Habitat Mosaic &amp; LiDAR Views</h1>
    </div>
    <span class="slide-index">15 / 17</span>
  </div>

  <div class="slide-body">
    <div class="split-50" style="flex:1; min-height:0;">
      <div class="photo-wrap contain" style="justify-content:flex-start;">
        <img src="{img_dash_v1}" alt="Screenshot of Dashboard View 1 showing the 24-hour NOAA 6-minute tidal curve, daily mudflat exposure window, and dynamic inundation map" style="max-height:3.85in;"/>
        <div class="caption"><strong>View 1 (Dynamic Inundation Simulator):</strong> Live NOAA CO-OPS 6-min curve (Dec 4, 2026), daily exposure window (10.1 hrs &le; +3.8 ft), storm NTR penalty &amp; 0.1-ft elevation slicing.</div>
      </div>

      <div class="photo-wrap contain" style="justify-content:flex-start;">
        <img src="{img_dash_v2}" alt="Screenshot of Dashboard View 2 showing the 2025-08-01 Wetland Habitat Mosaic with the Mudflat Tiers Overlay enabled" style="max-height:3.85in;"/>
        <div class="caption"><strong>View 2 (12-Date Habitat Mosaic + Tiers Overlay):</strong> 2025-08-01 overpass (+2.96 ft NAVD88) showing vegetated berms, flooded channels, and overlaid LiDAR mudflat tiers.</div>
      </div>
    </div>

    <div class="callout ochre" style="margin-top:10px;">
      <div class="callout-title">Comparing the Overlay vs. Mosaic Mudflat Numbers</div>
      <p>The <strong>Tiers Overlay</strong> is masked strictly to tidally connected mudflats exposed on <code>2025-08-01</code> (<code>0–1,650 ac</code>), while the <strong>Habitat Mosaic</strong> classifies all bare <code>2–5 ft</code> beds across the <code>100 km&sup2;</code> boundary—including drawn-down managed ponds and damp edges at high tide.</p>
    </div>
  </div>

  <div class="slide-foot">
    <span>Interactive Tool: http://localhost:8080/data/dashboard_v2.html (includes View 3: 1-ft NOAA LiDAR Relief)</span>
    <span>Dashboard</span>
  </div>
</section>

<!-- ======================================================================= -->
<!-- SLIDE 16: WHAT WILL BE DONE NEXT — THESIS ROADMAP                       -->
<!-- ======================================================================= -->
<section class="slide" id="slide-16" aria-label="Slide 16: What Will Be Done Next"
  data-notes="To wrap up, here is what will be done next as this moves into thesis work. First, a static DEM can't predict future drowning because restored marshes accrete sediment at 1 to 2.5 cm per year—so we'll collect field sediment cores, feldspar markers, and RTK GPS elevations to run USGS 2D WARMER accretion models. Second, we'll deploy pond water-level loggers and breach sill geometry to explain that +3.45 ft high-tide plateau. Third, we'll mask managed ponds separately from tidal mudflats in View 2. Finally, we'll link daily tidal hydroperiods directly to the 25 years of monthly waterbird surveys and Highway 37 adaptation planning. Thank you!">
  <div class="slide-head">
    <div>
      <div class="section-label">Future Work &bull; Thesis Roadmap</div>
      <h1 class="slide-title">What Will Be Done Next: Fieldwork, Accretion &amp; Bird Coupling</h1>
    </div>
    <span class="slide-index">16 / 17</span>
  </div>

  <div class="slide-body">
    <table class="clean-table" style="margin-bottom:14px;">
      <thead>
        <tr>
          <th style="width:28%;">Next Phase</th>
          <th style="width:42%;">Planned Field &amp; Modeling Methods</th>
          <th style="width:30%;">Gap It Solves</th>
        </tr>
      </thead>
      <tbody>
        <tr>
          <td><strong style="color:var(--iris);">1. Field Data + 2D WARMER</strong></td>
          <td>Collect sediment cores, feldspar accretion markers, and RTK-GPS elevations across ponds of different breach ages (1995–2017) to run <strong>USGS 2D WARMER</strong>.</td>
          <td>Models <code>1.0–2.5 cm/yr</code> vertical sediment accretion instead of treating the 2025 DEM as static under SLR.</td>
        </tr>
        <tr>
          <td><strong style="color:var(--blue);">2. Pond Breach Hydraulics</strong></td>
          <td>Deploy interior water-level loggers and survey breach sill widths/depths across restored ponds.</td>
          <td>Explains the <code>+3.45 ft</code> high-tide plateau and quantifies muted tidal attenuation inside each pond.</td>
        </tr>
        <tr>
          <td><strong style="color:var(--ochre);">3. Managed vs. Tidal Masks</strong></td>
          <td>Mask diked <strong>managed ponds</strong> (<code>1, 1A, 2, 6, 7, 7A, 8</code>) separately and enforce <code>DEM &ge; tide_ft</code> in View 2&rsquo;s mosaic.</td>
          <td>Aligns spectral mudflat acres cleanly with tidal inundation and tracks managed pond drawdowns accurately.</td>
        </tr>
        <tr>
          <td><strong style="color:var(--teal);">4. Waterbird &amp; Hwy 37 Link</strong></td>
          <td>Couple daily mudflat exposure windows &amp; pond depth bands with the <strong>2000–2025 monthly waterbird surveys</strong> and Hwy 37 corridor plans.</td>
          <td>Directly tests how breach age, storm NTR, and managed ponds shape shorebird vs. waterfowl habitat.</td>
        </tr>
      </tbody>
    </table>

    <div class="callout teal">
      <div class="callout-title">Summary Takeaway</div>
      <p>Combining automated cloud GIS (NOAA + LiDAR + Sentinel-2) with transparent physical validation turns raw imagery into an auditable baseline—ready for field calibration, accretion modeling, and wetland management.</p>
    </div>
  </div>

  <div class="slide-foot">
    <span>GIST 250 &bull; Wetland Geospatial Analysis</span>
    <span>Next Steps</span>
  </div>
</section>

<!-- ====================================================================== -->
<!-- SLIDE 17: REFLECTIONS & LIMITATIONS OF AI IN THIS PROJECT              -->
<!-- ====================================================================== -->
<section class="slide" id="slide-17" data-title="Reflections &amp; AI Limitations"
  data-notes="I want to close honestly with what I learned from doing this project with AI assistance—and where I still need to verify everything myself. Technically, I learned how NAVD88 and MLLW datums interact, why dual-gauge interpolation matters in a funnel-shaped estuary, and why optical satellites see turbidity as mudflat while LiDAR sees only one static tide snapshot. Equally important, building this showed me clear limits of AI: earlier drafts produced an invented R-squared of 0.94 when our real validation was 0.41 to 0.43, mislabeled 2016 as the first breach instead of checking the 1995-2017 breach history, used coarse 60-meter blocks instead of 20-meter SWIR pixels, and turned vegetated levees into bare upland. AI sped up writing scripts and styling the dashboard, but it cannot supply ground truth. Every datum, threshold, and statistic has to be audited independently—and that is why my thesis fieldwork with loggers, sediment cores, and RTK GPS is essential.">
  <div class="slide-head">
    <div>
      <div class="section-label">Reflection &bull; Critical Evaluation</div>
      <h1 class="slide-title">What I Learned &amp; Limitations of AI in This Project</h1>
    </div>
    <span class="slide-index">17 / 17</span>
  </div>

  <div class="slide-body">
    <div class="split-50" style="gap:24px; align-items:start;">
      <div class="prose-block" style="justify-content:flex-start; gap:10px;">
        <h2 style="color:var(--teal); border-bottom:1.5px solid var(--rule); padding-bottom:5px;">What I Learned Technically</h2>
        <ul>
          <li><strong>Datums &amp; Estuary Physics:</strong> How <code>NAVD88</code> differs from <code>MLLW</code> (<code>&minus;3.12 ft</code>) and why tidal amplitude &amp; river inflow bend water levels between Richmond and Port Chicago.</li>
          <li><strong>Sensor Trade-offs:</strong> LiDAR maps bare ground precisely but freezes a single 2025 flight tide; Sentinel-2 captures 10 years of change but confuses sediment plumes (<code>2025-08-11</code>) with mudflat.</li>
          <li><strong>Validation First:</strong> A map or correlation number means nothing until tested against independent gauges, physical elevation rules, and known site history.</li>
        </ul>
      </div>

      <div class="prose-block" style="justify-content:flex-start; gap:10px;">
        <h2 style="color:var(--vermilion); border-bottom:1.5px solid var(--rule); padding-bottom:5px;">AI Limitations Caught During Review</h2>
        <ul>
          <li><strong>Overconfident Metrics:</strong> Early AI output reported <code>R&sup2; = 0.94</code>; checking <code>validation_metrics.json</code> showed raw optical correlation was actually <code>0.41–0.43</code>.</li>
          <li><strong>Missing Local Context:</strong> AI assumed <code>2016</code> was an initial breach baseline until cross-checked against the <code>1995–2017</code> breach history &amp; managed pond maps.</li>
          <li><strong>Scale &amp; Rule Errors:</strong> Initial scripts used coarse <code>60 m</code> blocks instead of <code>20 m</code> SWIR scale and misclassified vegetated high levees as bare dirt.</li>
        </ul>
      </div>
    </div>

    <div class="callout berry" style="margin-top:12px;">
      <div class="callout-title">Key Takeaway: AI Assists Code, Not Ground Truth</div>
      <p>Using AI accelerates API data pulls and dashboard prototyping, but it makes confident-sounding mistakes in spatial rules and scientific interpretation. Building true confidence means auditing every formula myself and backing remote sensing with real field loggers, RTK-GPS, and sediment cores.</p>
    </div>
  </div>

  <div class="slide-foot">
    <span>Thank You &bull; Questions &amp; Live Dashboard Walkthrough</span>
    <span>Reflection</span>
  </div>
</section>

<!-- PRESENTER CONTROLS (Hidden in PDF Print) -->
<div id="notesDrawer" class="notes-drawer" role="region" aria-label="Speaker notes">
  <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:6px;">
    <strong>Speaker Notes (<span id="notesSlideLabel">Slide 1 / 17</span>)</strong>
    <button class="presenter-btn" onclick="toggleNotes()">Close (N)</button>
  </div>
  <div id="notesBody"></div>
</div>

<nav class="presenter-bar" aria-label="Presentation controls">
  <button class="presenter-btn" onclick="prevSlide()" aria-label="Previous slide">&#8592; Prev</button>
  <label for="slideJump" style="font-weight:600;">Slide:</label>
  <select id="slideJump" aria-label="Jump to slide" onchange="goToSlide(parseInt(this.value, 10))"
    style="background:#334155; color:#FFFFFF; border:1px solid #64748B; border-radius:6px; padding:4px 8px; font-weight:600;">
  </select>
  <button class="presenter-btn" onclick="nextSlide()" aria-label="Next slide">Next &#8594;</button>
  <button class="presenter-btn" id="btnPresentMode" onclick="togglePresentMode()" aria-pressed="false">Present (P)</button>
  <button class="presenter-btn" id="btnNotes" onclick="toggleNotes()" aria-expanded="false">Notes (N)</button>
</nav>

<script>
  var slides = Array.prototype.slice.call(document.querySelectorAll('.slide'));
  var currentSlide = 0;
  var presentMode = false;

  var jumpSel = document.getElementById('slideJump');
  slides.forEach(function(s, idx) {{
    var opt = document.createElement('option');
    opt.value = idx;
    var titleEl = s.querySelector('h1');
    var shortTitle = titleEl ? titleEl.textContent.trim().slice(0, 34) : ('Slide ' + (idx + 1));
    opt.textContent = (idx + 1) + ' / ' + slides.length + ' — ' + shortTitle;
    jumpSel.appendChild(opt);
  }});

  function scalePresentSlide() {{
    slides.forEach(function(s) {{
      if (!presentMode) {{
        s.style.transform = '';
        return;
      }}
      if (s.classList.contains('active-slide')) {{
        var scale = Math.min((window.innerWidth - 24) / 1280, (window.innerHeight - 68) / 720, 1.25);
        s.style.transform = 'scale(' + Math.max(0.4, scale).toFixed(4) + ')';
      }}
    }});
  }}

  function updateSlideUI() {{
    slides.forEach(function(s, idx) {{
      s.classList.toggle('active-slide', idx === currentSlide);
    }});
    jumpSel.value = String(currentSlide);
    document.getElementById('notesSlideLabel').textContent = 'Slide ' + (currentSlide + 1) + ' / ' + slides.length;
    document.getElementById('notesBody').textContent = slides[currentSlide].getAttribute('data-notes') || '';
    scalePresentSlide();
    if (!presentMode) {{
      slides[currentSlide].scrollIntoView({{ behavior: 'smooth', block: 'center' }});
    }}
  }}

  window.addEventListener('resize', scalePresentSlide);

  function goToSlide(idx) {{
    currentSlide = Math.max(0, Math.min(slides.length - 1, idx));
    updateSlideUI();
  }}
  function nextSlide() {{ goToSlide(currentSlide + 1); }}
  function prevSlide() {{ goToSlide(currentSlide - 1); }}

  function togglePresentMode() {{
    presentMode = !presentMode;
    document.body.classList.toggle('present-mode', presentMode);
    var btn = document.getElementById('btnPresentMode');
    btn.setAttribute('aria-pressed', presentMode ? 'true' : 'false');
    btn.textContent = presentMode ? 'Scroll View (P)' : 'Present (P)';
    updateSlideUI();
  }}

  function toggleNotes() {{
    var d = document.getElementById('notesDrawer');
    var isOpen = d.classList.toggle('open');
    document.getElementById('btnNotes').setAttribute('aria-expanded', isOpen ? 'true' : 'false');
  }}

  document.addEventListener('keydown', function(e) {{
    if (e.target && (e.target.tagName === 'SELECT' || e.target.tagName === 'INPUT')) return;
    if (e.key === 'ArrowRight' || e.key === ' ') {{
      e.preventDefault();
      nextSlide();
    }} else if (e.key === 'ArrowLeft') {{
      e.preventDefault();
      prevSlide();
    }} else if (e.key === 'Home') {{
      e.preventDefault();
      goToSlide(0);
    }} else if (e.key === 'End') {{
      e.preventDefault();
      goToSlide(slides.length - 1);
    }} else if (e.key === 'n' || e.key === 'N') {{
      toggleNotes();
    }} else if (e.key === 'p' || e.key === 'P') {{
      togglePresentMode();
    }}
  }});

  updateSlideUI();
</script>
</body>
</html>
"""
    HTML_PATH.write_text(html, encoding="utf-8")
    print(f"[OK] Generated 17-slide HTML deck: {HTML_PATH} ({HTML_PATH.stat().st_size // 1024} KB)")

    edge = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
    if Path(edge).exists():
        subprocess.run([
            edge,
            "--headless",
            "--disable-gpu",
            "--no-pdf-header-footer",
            f"--print-to-pdf={PDF_PATH}",
            f"file:///{HTML_PATH.as_posix()}",
        ], check=True)
        print(f"[OK] Compiled 17-slide PDF deck: {PDF_PATH} ({PDF_PATH.stat().st_size // 1024} KB)")
    else:
        print("[WARN] Edge executable not found; skipped PDF export.")


if __name__ == "__main__":
    build_presentation()
