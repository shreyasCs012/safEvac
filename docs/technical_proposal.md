# Initial Technical Proposal

> **Scope history:** This proposal originally screened a Bengaluru/Vrishabhavathi microcatchment. The current pilot is Chalakudy, Kerala; the proposal's Bengaluru-specific area, source and approval suggestions are retained as historical research context and are superseded by `docs/chalakudy_geographic_foundation.md` and `docs/implementation_roadmap.md`.

## Project understanding

The primary deliverable is a reproducible backend experiment pipeline that starts from real geographic inputs and a saved scenario configuration, runs a time-dependent flood model, produces spatial depth/extent outputs, analyzes exposed assets, and reports scenario-relative safer candidate zones. The API and map client are secondary and should consume these outputs after the Python pipeline works independently.

The system must preserve three distinct products: observed environmental data, provider forecasts, and hypothetical model scenarios. A map can be visually clear while model inputs are incomplete; therefore each output must carry source, time, resolution, CRS, units, assumptions, and data-coverage information.

## What the supplied research supports

- The student synopsis proposes a “1 + N” GIS/BIM scope, hazard-weighted A* evacuation routing, manager/occupant roles, and offline graph caching (Synopsis, Objectives; Proposed System; Methodology). It is a proposal, not an evaluated implementation.
- Wang et al. organize a disaster twin around real-to-virtual data acquisition, simulation, and feedback into real-world planning (2024, PDF pp. 2, 7–8). They discuss mechanistic models and AI acceleration, but their reported 12-minute-to-0.52-second LSTM speedup is for earthquake damage, not flood prediction (PDF pp. 3–4).
- Ba et al. define a three-stage, nine-step multi-hazard scenario process, with uncertainty, alternative plans, field data, and verification (2021, PDF pp. 6–8). Their measured/case-study example is wind–snow, not urban flooding (PDF pp. 9–11).
- All three documents support separating data, model outputs, and response decisions. None validates a Bengaluru flood solver, dataset, ML score, or “safe” zone.

Detailed source summaries and locators are in [research analysis](research_analysis.md).

## Recommended study-area screening rule

**Candidate:** a single 2–5 km² microcatchment in the south-western Vrishabhavathi valley within BBMP, chosen only after overlaying a catchment boundary with a documented KSNDMC/BBMP Flood Vulnerable Area (FVA) and the NRSC/Bhuvan Bengaluru low-lying-area/natural-drainage layer.

**Why this is a reasonable pilot candidate:**

- BBMP's Climate Action and Resilience Plan reports 1,167 KSNDMC flood events city-wide between 2013–2020 and 372 identified FVAs. It also reports a concentration of consecutive heavy/moderate rainfall days in the Vrishabhavathi valley. These are city-planning findings, not measurements for a specific 2–5 km² polygon. [BBMP plan](https://bbmp.gov.in/notifications/BCAP_Summary%20Report.pdf)
- NRSC's Bhuvan portal exposes a Bengaluru low-lying vulnerability product, describing mapped lowlands adjacent to permanent water bodies/natural drainage. NRSC labels this layer experimental, so it is a screening layer rather than flood ground truth. [NRSC Bhuvan flood portal](https://bhuvan-app1.nrsc.gov.in/disaster/usrtasks/flood/flood.php?uname=empty)
- The project can compare local KGIS/KSRSAC terrain and drainage coverage with global fallback data. KSRSAC describes a KGIS DEM and high-resolution imagery layers, but the DEM's exact grid size, vertical accuracy, bare-earth status, and access terms for the pilot tile remain to be verified. [KGIS portal](https://kgis.ksrsac.in/kgis/), [KSRSAC overview](https://nceg.gov.in/assets/pdf/Karnataka-GIS-KSRSAC-By-Dr-DK-PRABHURAJ.pdf)

**Selection gate:** verify that the selected FVA/drain polygon and a catchment boundary can be downloaded, that local terrain quality is adequate, and that at least one dated observed event can support evaluation. If these checks fail, do not quietly substitute an arbitrary Bengaluru boundary; report the missing inputs and choose another candidate with the same criteria. The exact polygon is deliberately not invented here.

## Data plan and present limits

1. **Terrain:** first inspect KGIS/KSRSAC DEM metadata for grid size, vertical datum/accuracy, acquisition, licensing, and bare-earth/hydrologic suitability. Copernicus GLO-30/GLO-90 DSM is the fallback for broad terrain context only; at 30/90 m it cannot resolve neighborhood drainage or street-scale hydraulic effects.
2. **Hydrology/land cover:** inspect KGIS and BBMP/KSNDMC layers for drains, lakes, FVA boundaries, and land cover. OSM is useful for buildings/roads/water vectors but not complete for building heights, drainage, or infrastructure.
3. **Rainfall:** prefer event-specific IMD/KSNDMC gauge series where obtainable. NASA GPM IMERG has 0.1°/roughly 10 km grid and 30-minute products, useful for regional/event context, not street-level rainfall fields. Open-Meteo outputs are model products; retain timestamps/model metadata and keep forecasts out of hypothetical scenario rainfall unless the user explicitly configures a forecast-driven experiment.
4. **Validation:** investigate dated NRSC Sentinel-1 flood extent products and local flood observations. NRSC notes some satellite inundation maps can contain wet ground/rainwater accumulation and are constrained by satellite pass coverage. Use as uncertain extent evidence, not error-free depth labels.

The repository currently has no terrain, rainfall, drainage, land-cover, or observed flood dataset. Package registry access from this environment also failed DNS resolution for `pypi.org`. Therefore no spatial model can be demonstrated or locally validated until inputs and dependencies are available.

## Proposed flood model

Use a rainfall-on-grid, two-dimensional local-inertial shallow-water solver on a projected regular grid. It evolves water depth and x/y unit discharge; the continuity equation accounts for rainfall and flux divergence, and the momentum approximation retains local acceleration, water-surface gradient, and Manning friction. This is physically grounded in a published raster-model family and more defensible than fixed-fraction pixel spreading, while still simpler than a full shallow-water solver.

**Implementation recommendation:** implement a small CPU-capable local-inertial solver with NumPy behind a clean model interface, and use LISFLOOD-FP ACC as a literature/reference benchmark or optional adapter if its exact release/license/build is approved. This avoids making an external compiled model a hard requirement while preserving a comparison path. If implementing that numerical scheme proves too large or unstable, stop and reconsider the solver rather than weakening it into arbitrary neighbor flow.

Use effective rainfall/runoff assumptions only when supported by local land-cover/soil data; otherwise expose explicit scenario assumptions and sensitivity cases. Do not claim that the model represents drains/sewers, culverts, or detailed buildings unless those are actually included. Require mass-balance, nonnegative depth, wetting/drying, timestep-stability, standard benchmark, and CRS/unit tests before site runs. The solver family is a recommendation; the exact implementation path awaits user agreement.

## Proposed ML and relative safety approach

- First output a transparent scenario-relative screening layer from modeled depth/extent and data coverage. Class labels are configurable and called exposure/risk categories, not probabilities or standards.
- Label locations with insufficient terrain, rainfall, or observation coverage as `unknown`.
- Do not train a supervised model until dated independent flood labels and compatible features are available.
- If labels are obtained, compare logistic regression and Random Forest against the transparent baseline, with holdout events/spatial blocks, no random pixel leakage, and actual metrics (precision, recall, F1, IoU/critical-success index, PR-AUC where relevant, calibration).
- Simulator-only labels may support an emulator study, explicitly called a simulator surrogate. They cannot independently establish real-world prediction skill.
- Use the wording “relatively safer candidate under this scenario” and show scenario/data/uncertainty context. Never mark a location as guaranteed safe.

## Proposed engineering sequence

1. Agree the pilot screening rule and solver path; confirm local DTM and event-data access.
2. Build the standalone dataset registry/preparation pipeline and small reproducible geospatial fixtures.
3. Implement and test the local-inertial solver independently of API/frontend.
4. Produce time-indexed depth/extent and mass-balance outputs.
5. Add building/road impact overlays and the rule-based relative-safety layer.
6. Evaluate against independent local observations if obtainable; otherwise report numerical verification only and leave real-world validation unavailable.
7. Add FastAPI/MongoDB result management.
8. Add a minimal map client that visualizes actual outputs.

## Decisions needed before the next implementation milestone

1. **Pilot area:** approve the rule “small FVA/drainage-intersecting microcatchment in the Vrishabhavathi valley,” or name a different Bengaluru basin/ward.
2. **Solver:** approve a NumPy local-inertial solver with optional LISFLOOD-FP comparison, or prefer integrating the external solver directly.
3. **Data gate:** if high-resolution local DTM/event inputs cannot be acquired, should the first computational milestone be a benchmarked solver on published/test fixtures while we continue sourcing Bengaluru data, rather than a city claim?
