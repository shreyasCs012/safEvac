# Android ↔ Backend Integration — Initial Plan

**Status:** draft contract for coordination; prediction APIs are not implemented  
**Audit date:** 2026-11-14  
**Purpose:** establish a stable boundary for the separately developed Android application without binding it to the internal flood solver.

> Except for `GET /api/health`, endpoint names and JSON below are proposed contract examples, not live responses. Confirm schemas, authentication, database ownership, and map delivery with the Android developer before implementation or shared MongoDB changes.

## 1. Current implementation status

| Capability | Status |
|---|---|
| `GET /api/health` | Implemented. Reports API status and MongoDB state (`connected`, `not_configured`, or `unavailable`). No auth is required in the current local prototype. |
| `/api/v1/regions/*` | Proposed only. No region API. |
| `/api/v1/scenarios/*` | Proposed only. No scenario CRUD or validation API. Dummy weather inputs now reach the existing solver through a separate synthetic-only CLI; there is no HTTP or persisted scenario workflow. |
| `/api/v1/predictions/*` | Proposed only. No prediction submission, asynchronous status, result retrieval, or persisted output reference. |
| Flood map endpoints | Proposed only. Outputs are local run-folder GeoTIFF/GeoJSON files for current demos; there is no map/tile service or authenticated asset endpoint. |
| Authentication / authorization | Not implemented. No Android OAuth/OIDC/JWT contract exists. |
| Alerts / FCM | Not implemented. The predictor does not send notifications. |
| Atlas access | Backend-only connection shell exists. Android must never connect directly to MongoDB. No agreed shared schema or Android integration test is available. |

The only current API response shape is:

```json
{
  "status": "ok",
  "database": "not_configured"
}
```

This is an example of the implemented health route only. The `status` can be `ok` or `degraded`; `database` can be `connected`, `not_configured`, or `unavailable`.

## 2. Proposed API conventions

- **Base path:** `/api/v1` for public mobile/backend contracts. Existing `/api/health` remains as-is unless a later compatibility decision versions it.
- **Content:** JSON for metadata and summaries; do not embed raster arrays or GeoTIFF bytes as JSON values.
- **Timestamps:** RFC 3339/ISO 8601 with UTC offset, preferably `Z`; store separate `observed_at`, `issued_at`, `valid_from`, `valid_to`, and `ingested_at` where they have different meanings.
- **Coordinates:** GeoJSON API geometries use WGS 84 longitude/latitude coordinate order. Raster/output references include their actual CRS, affine/grid metadata, units, and vertical datum. Chalakudy processing uses EPSG:32643, but synthetic local demo coordinates have no earth CRS and must not be represented as geographic.
- **Units:** flood depth/elevation in metres (elevation includes vertical datum); rainfall rate in mm/h unless the specific provider product is an accumulation; river discharge in m³/s; temperature in °C. Every field includes or inherits a documented unit.
- **Pagination:** cursor-based for event/run/scenario lists, with bounded `limit` and opaque `next_cursor`; details TBD with app query patterns.
- **Compatibility:** additive optional response fields may be added within a version after compatibility review. Breaking changes require a new API version and migration period. Generate OpenAPI from FastAPI/Pydantic models and maintain example fixtures.
- **No fabricated values:** missing values are `null` plus quality flags/reasons. Synthetic, observation, forecast, official warning, and model-prediction source classifications remain distinct.

## 3. Authentication and access requirements

The local prototype has no authentication. Before Android uses non-public data or submits scenarios, choose an identity provider and token contract. Proposed direction is short-lived bearer access tokens from an agreed OIDC provider, with backend authorization by user role, region, and operation (`read`, `scenario:create`, `prediction:run`, `admin`). This is not implemented or selected.

All production calls should use HTTPS. The backend alone holds Atlas credentials. The app must not contain MongoDB connection details or privileged object-storage credentials. Large output references should be protected by backend authorization and, if object storage is later selected, short-lived signed access URLs. Do not expose local filesystem paths.

Decisions needed from both teams: identity provider, guest/read-only behavior, user/device identity, token refresh, region permissions, audit requirements, and offline token/data behavior.

## 4. Proposed endpoints and draft schemas

### Regions

| Method and path | Purpose | Status |
|---|---|---|
| `GET /api/v1/regions` | Paginated list of regions the caller may access, with coverage state. | Proposed |
| `GET /api/v1/regions/{regionId}` | Region metadata, geography references, supported hazards, and data-quality summary. | Proposed |
| `GET /api/v1/regions/{regionId}/status` | Freshness, source coverage, and support status by hazard. | Proposed |

Draft response shape:

```json
{
  "region_id": "chalakudy-pilot",
  "display_name": "Chalakudy pilot",
  "config_version": "draft-1",
  "geography": {
    "administrative": null,
    "physical_domains": [],
    "analysis_crs": "EPSG:32643"
  },
  "hazards": {
    "flood": {"support": "limited", "validation_status": "not_validated"}
  },
  "data_quality": "provisional"
}
```

This example deliberately shows unavailable boundaries as `null`/empty. It is not a live region record; the current pilot config has a search anchor, not a verified study boundary.

### Scenarios

| Method and path | Purpose | Status |
|---|---|---|
| `POST /api/v1/scenarios` | Validate and create a hypothetical scenario. | Proposed |
| `GET /api/v1/scenarios` | Paginated scenario history, scoped to authorized regions/users. | Proposed |
| `GET /api/v1/scenarios/{scenarioId}` | Retrieve immutable scenario configuration and revision metadata. | Proposed |
| `PUT /api/v1/scenarios/{scenarioId}` | Create/update a scenario revision with optimistic concurrency; prior runs retain their original revision. | Proposed |
| `POST /api/v1/scenarios/{scenarioId}/run` | Submit a simulation request and return a run ID. | Proposed |

Draft request envelope (engine-specific values are intentionally not fixed before engine approval):

```json
{
  "region_id": "chalakudy-pilot",
  "scenario_name": "User-defined rainfall scenario",
  "scenario_type": "hypothetical",
  "model_inputs": {
    "schema_id": "flood-input-schema-to-be-selected",
    "values": {}
  },
  "client_request_id": "client-generated-idempotency-key"
}
```

The selected engine must define and validate `model_inputs`; the API must not accept unsupported fields as if they affected the physics. A 202 response with a run-status URL is the proposed behavior for an accepted asynchronous run, but is not implemented.

### Predictions and results

| Method and path | Purpose | Status |
|---|---|---|
| `POST /api/v1/predictions` | Submit a real-data monitoring prediction using eligible, validated source references. | Proposed; not enabled without real source/model approval |
| `GET /api/v1/predictions/{runId}` | Retrieve run state, provenance, quality, and summary. | Proposed |
| `GET /api/v1/predictions/{runId}/outputs` | List output products and authorized map references. | Proposed |
| `GET /api/v1/regions/{regionId}/flood/latest` | Retrieve latest eligible flood prediction, with its valid time and freshness. | Proposed; must not silently return a hypothetical scenario |

Proposed run state values: `queued`, `running`, `completed`, `failed`. A failed run returns an error code and diagnostics summary without exposing secrets or internal stack traces. Result quality is separate from execution state; a completed run can still be provisional, stale, partial in spatial coverage, or not validated.

Draft response envelope (not a live response):

```json
{
  "run_id": "opaque-run-id",
  "scenario_id": null,
  "region_id": "chalakudy-pilot",
  "status": "completed",
  "prediction_mode": "simulation",
  "input_source_classification": "synthetic_scenario",
  "model": {"name": "not-selected", "version": "not-selected"},
  "started_at": "2026-11-14T00:00:00Z",
  "completed_at": "2026-11-14T00:01:00Z",
  "quality": {"status": "provisional", "freshness": "not_applicable"},
  "summary": {
    "maximum_depth_m": null,
    "flooded_area_km2": null,
    "arrival_time_available": false
  },
  "outputs_url": "/api/v1/predictions/opaque-run-id/outputs",
  "uncertainty": {"status": "not_estimated", "reason": "model_not_selected"},
  "limitations": ["Draft contract only; no prediction API is implemented."]
}
```

The `null` summary values are placeholders and must not be presented as zero. Real values are returned only after a run exists and the relevant metric is supported. `input_source_classification` should distinguish at minimum hypothetical/synthetic, observed, forecast, and mixed-with-explicit-references.

### Flood map product metadata

Draft output record:

```json
{
  "output_id": "opaque-output-id",
  "product_type": "maximum_depth",
  "media_type": "image/tiff; application=geotiff; profile=cloud-optimized",
  "access_url": "authorized-backend-or-short-lived-url",
  "units": "m",
  "crs": "EPSG:32643",
  "vertical_datum": "source-datum-or-null",
  "valid_time": {"from": "2026-11-14T00:00:00Z", "to": "2026-11-14T01:00:00Z"},
  "legend": {"type": "continuous", "minimum": 0.0, "maximum": null, "palette_id": "flood-depth-v1"},
  "quality_status": "provisional",
  "checksum": "sha256:..."
}
```

Candidate products by model capability: maximum depth, flood extent, time-indexed depth, arrival time, water surface, and flow/velocity. Each output declares whether it is supported; no zero raster is substituted for an unsupported product. Include summary polygons only when their threshold/provenance is clear.

## 5. Map delivery strategy to evaluate with Android

| Option | Benefit | Cost / limitation | Current status |
|---|---|---|---|
| Full GeoTIFF download | Simple archival and offline processing; QGIS friendly. | Large transfer and app-side raster/render complexity. | Current local demo artifact only; no API delivery. |
| Cloud Optimized GeoTIFF with range requests | Supports windowed/zoomed reads if object storage/CDN honors byte ranges and app renderer supports COG. | Requires suitable COG production, access control, range-capable storage, and Android library evaluation. | Not implemented; current GeoTIFFs are not established as COGs. |
| Raster tiles (XYZ/WMTS or equivalent) | Efficient map viewport display, styling and multi-zoom access. | Requires tile generation/serving, color/legend consistency, cache invalidation, and potentially a tiling service. | Not implemented. |
| Vector summaries | Small, convenient for affected-boundary overlays and simple summaries. | Loses depth detail and threshold choices; polygonization may be expensive and can imply false precision. | Local GeoJSON is created by GIS tools in some cases; no backend API. |

Initial recommendation for evaluation, not selection: return compact metadata/summary plus a raster tile or COG access path for visualization, and optional vector summaries for affected boundaries. Select after the Android map SDK, typical region size/resolution, offline requirement, expected concurrency, and storage/authorization are known. Do not send entire raster values in JSON.

## 6. Error and failure format (proposal)

Use a stable machine-readable error object and appropriate HTTP status. Example only:

```json
{
  "error": {
    "code": "INPUT_DATA_STALE",
    "message": "The required river-level input is outside the configured freshness window.",
    "request_id": "opaque-request-id",
    "retryable": false,
    "details": {"source_id": "source-id", "last_observed_at": "2026-11-13T22:00:00Z"}
  }
}
```

Do not return database connection strings, local absolute paths, Python tracebacks, secrets, or credentials. Distinguish invalid request/schema, unauthorized/forbidden, missing region/run, stale/incomplete source, unsupported model input, rate limiting, and transient provider/worker failure. Final codes and statuses require API design and client coordination.

## 7. Alert-service responsibilities

The prediction API returns model outputs and quality/provenance only. Proposed downstream flow:

1. Validate and persist prediction metadata/output references.
2. Publish or record `prediction.completed` with run and region IDs.
3. Impact service consumes run outputs and versioned exposure layers.
4. Alert/advisory service applies reviewed rules and records its own source run IDs.
5. Notification service handles FCM delivery and status.
6. Android fetches complete alert/advisory content from backend APIs.

No official warning level, exposed population count, road closure, evacuation route, or notification is invented by the predictor. Each service and collection is not implemented today.

## 8. Database contract coordination

Current Python startup defines indexes on `scenarios` and `simulations`; no documents or CRUD operations are present. The prompt proposes `scenarios`, `prediction_runs`, `data_sources`, `data_manifests`, `alerts`, `devices`, and `advisories`. Resolve whether `simulations` is retained/renamed to `prediction_runs` before code changes. Establish one owner for each collection and canonical IDs, region authorization, retention, status transitions, schema version, and migration strategy.

The Android application must not access Atlas directly. Device registration and FCM token references are private backend metadata and must not be accepted as trusted identity without authenticated user/device validation. No collection in the proposed list should be created until the shared contract is approved.

## 9. Integration acceptance checklist

Before Android production integration:

- [ ] Android developer confirms auth provider/token claims, base URL environments, pagination, timestamps, CRS, and map SDK constraints.
- [ ] Backend and Android agree Pydantic/OpenAPI schemas and versioning policy; sample fixtures are generated from those models.
- [ ] Backend API exposes only authorized data and never database credentials or local paths.
- [ ] Scenario/run schemas are tied to the selected engine and reject unsupported parameters.
- [ ] Run status, idempotency, retry, failure, and cancellation behavior is exercised.
- [ ] Map delivery path is benchmarked on a representative viewport and supports units, legend, valid time, and quality status.
- [ ] Atlas collections/indexes/migrations are coordinated; Android has no direct database connection.
- [ ] API integration tests run against a test backend/database and actual Android client when available.
- [ ] Mock fixtures are labeled as mock/synthetic; live and hypothetical data cannot be confused.

## 10. Immediate next dependency

Do not freeze the flood scenario input schema until a hydraulic engine and supported boundary/rainfall processes are approved. Do not freeze the map transport until the Android developer confirms their map SDK and offline/zoom requirements. The next work remains Phase 1 geography evidence review and Phase 2 benchmark design/execution under separate approval gates; this document does not authorize either a real-data run or solver replacement.

