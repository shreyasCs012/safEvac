# Phase 1 Foundation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Establish a runnable FastAPI and React/TypeScript/Vite foundation with a truthful health response, MongoDB Atlas configuration boundary, and frontend-to-backend connectivity.

**Architecture:** FastAPI owns the `/api/health` route, settings, and optional Atlas client. Health remains available when Atlas is absent or unreachable and reports the database state without exposing the URI. The Vite frontend calls that endpoint through a configurable base URL and shows its connection status; CesiumJS is mounted as a real viewer shell with independent layer controls but no invented city data.

**Tech Stack:** Python 3.11+, FastAPI, Pydantic settings, PyMongo, pytest; React, TypeScript, Vite, CesiumJS, Recharts.

**Spec:** `docs/architecture.md`; project requirements in the user's Master Development Prompt.

## Global Constraints

- Use MongoDB Atlas; connection string comes from environment configuration and is never committed.
- Do not store large rasters in MongoDB.
- Keep the backend responsible for processing and the frontend responsible for interaction/rendering.
- Distinguish actual external data from absent data; no fake map features or metrics.
- A missing database connection must be explicit and must not leak secrets.
- The frontend must consume backend health output rather than showing hard-coded operational status.

## Review Focus

- Missing Atlas configuration: health remains reachable and reports `not_configured`.
- Failed Atlas ping: health reports degraded database state without leaking URI/credentials.
- API request failure or backend not running: frontend shows disconnected state rather than claiming service availability.
- Missing Cesium token: viewer shell still loads without trying ion services.
- Empty geography: viewer does not fabricate roads/buildings or hazard results.

### Task 1: Backend health and Atlas boundary

**Files:**
- Create: `backend/pyproject.toml`
- Create: `backend/.env.example`
- Create: `backend/app/__init__.py`
- Create: `backend/app/config.py`
- Create: `backend/app/database.py`
- Create: `backend/app/main.py`
- Create: `backend/tests/test_health.py`
- Modify: `.gitignore`

**Interfaces:**
- `GET /api/health` returns JSON `{ "status": "ok" | "degraded", "database": "connected" | "not_configured" | "unavailable" }`.
- Atlas uses `MONGODB_URI` and `MONGODB_DATABASE`; no credentials appear in response/log messages.
- When configured, startup/index setup creates indexes for scenario creation time and simulation identifier only when a successful connection is available.

- [ ] **Step 1: Write failing health tests** for unconfigured, successful database ping, and failed ping. Assert response does not contain a supplied secret URI.
- [ ] **Step 2: Run backend test** with `python -m pytest backend/tests/test_health.py -q`; confirm failure is due to missing app/route.
- [ ] **Step 3: Implement settings, Atlas client lifecycle, indexes, and health route** using injected test clients and bounded ping timeout.
- [ ] **Step 4: Run backend tests** with `python -m pytest backend/tests -q`; confirm all pass.

### Task 2: Frontend foundation and API connectivity

**Files:**
- Create: `frontend/package.json`
- Create: `frontend/tsconfig.json`
- Create: `frontend/vite.config.ts`
- Create: `frontend/index.html`
- Create: `frontend/src/main.tsx`
- Create: `frontend/src/App.tsx`
- Create: `frontend/src/api/health.ts`
- Create: `frontend/src/components/CityViewer.tsx`
- Create: `frontend/src/styles.css`

**Interfaces:**
- `VITE_API_BASE_URL` defaults to `http://localhost:8000` for local development.
- Health client parses the backend status and surfaces connection failures to the UI.
- Cesium viewer initializes without Ion-dependent assets when no token is configured.

- [ ] **Step 1: Add frontend connectivity component and build check** asserting the disconnected/loading/connected states from actual health responses.
- [ ] **Step 2: Run frontend build/test check** using the manifest-defined command; confirm the expected missing implementation failure.
- [ ] **Step 3: Implement Vite app, API client, theme, and Cesium viewer shell** with layer toggles but no fabricated features.
- [ ] **Step 4: Run frontend build/test check** and confirm clean output.

### Task 3: Project setup and handoff

**Files:**
- Create: root `package.json` or documented per-folder commands (choose based on package manager support)
- Create: `README.md`
- Modify: `docs/implementation_roadmap.md`
- Modify: `docs/handoff.md`

- [ ] Add local commands, configuration instructions, Atlas setup steps, and token guidance.
- [ ] Update roadmap/handoff with test results, files, known gaps, and Phase 2 tasks.
- [ ] Verify `.env`, virtual environments, caches, and local outputs are ignored.

