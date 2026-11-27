# Hydraulic Benchmark Harness Implementation Plan

> **For agentic workers:** This is an incremental implementation of the first unblocked hydraulic-evaluation milestone. The user explicitly requested implementation in this session.

**Goal:** Add a reproducible, machine-readable benchmark harness for the existing NumPy solver without changing its equations or claiming unsupported benchmark cases.

**Architecture:** A standalone backend script runs analytical closed-domain checks and records solver/environment/configuration metrics as JSON. Tests exercise the runner on small grids. Open-outlet and published flood-wave cases are recorded as unsupported until an engine with the required boundary behavior and reference adapter is available.

**Tech Stack:** Existing Python, NumPy and unittest; no new dependencies.

**Spec:** User-pasted Urban Flood Digital Twin master implementation prompt (2026-11-27), sections 1, 5, 7, 17, 19 and 20.

## Global Constraints

- Preserve the existing solver and synthetic workflows.
- Do not install external engines or alter catchments/outlets.
- Do not run real Chalakudy simulations.
- Label synthetic/manufactured results and unsupported cases explicitly.
- Do not claim cross-engine benchmark success.

## Review Focus

- Grid-size arguments must reject invalid dimensions before running.
- Rainfall analytical references must account for units, cell area and duration.
- Unsupported boundary cases must be visible in output, not silently omitted.
- JSON must remain deterministic except recorded runtime/environment fields.
- A numerical error or solver exception must not be converted to a passing benchmark.

---

### Task 1: Reproducible NumPy benchmark runner

**Files:**
- Create: `backend/run_hydraulic_benchmarks.py`
- Create: `backend/tests/test_hydraulic_benchmarks.py`
- Modify: `docs/hydraulic_engine_evaluation.md`
- Modify: `docs/implementation_status.md`
- Modify: `docs/implementation_roadmap.md`
- Modify: `docs/handoff.md`

**Interfaces:**
- `run_benchmark_suite(grid_sizes: tuple[int, ...] = (16, 32, 64)) -> dict[str, object]`
- CLI: `python backend/run_hydraulic_benchmarks.py --output <json-path> --grid-sizes 16 32 64`
- JSON contains run configuration, environment, supported case results, and explicitly unsupported case results.

- [ ] Write tests for exact flat-grid rainfall depth/volume, steady free-surface state, unsupported outlet status, invalid grid-size rejection, and JSON serialization.
- [ ] Run the new tests and confirm expected failures before implementation.
- [ ] Implement the harness using the existing `simulate()` function only; no solver changes or new dependencies.
- [ ] Run focused tests, execute a CLI smoke run, and inspect the JSON output.
- [ ] Run the complete backend test suite and update status/handoff/evaluation docs with measured results and limitations.
