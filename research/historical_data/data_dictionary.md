# Historical data dictionary and conventions

## Source data status

Raw source files remain under `data/historical/raw/` and are unchanged. This document describes names and types as supplied; it does not convert units.

### Daily dam-site rainfall

- File: `damsite_rainfall_daily_2020_2025.csv` (7,868 rows; Idamalayar, Idukki, Poringalkuthu, Sholayar).
- Fields: `date` (source date text), `dam` (site name), `rainfall_as_reported` (numeric source value; **unit and reporting window unverified**), `cum_3d`, `cum_7d`, `cum_15d`, `cum_30d` (source cumulative fields; `NA` retained).
- Spatial meaning: point measurements at dam sites, not catchment-average rainfall.
- The catalog attributes the underlying daily dam records to a third-party scrape of KSEB Dam Safety/Kerala SDMA and links to a pinned GitHub repository revision. It lists an MIT repository license but says upstream source terms are unstated; review before redistribution.

### Reservoir observations

- File: `dams_daily_2020_2025.csv` (7,464 derived daily records). Fields include dam/system, ISO and published date text, water level, live storage, percentage, inflow, powerhouse discharge, spillway release, total outflow, rainfall, remarks, and `level_suspect`.
- Units/vertical datum for measures are not established by the supplied data dictionary; retain values as reported.
- Original JSON source files are retained. Audit of their record counts and malformed dates: `{"Poringalkuthu": {"records": 2151, "valid_dates": 2148, "start": "2020-08-13", "end": "2026-11-27", "duplicate_dates": 0, "malformed_dates": 3, "examples": ["07-12-2025", "10.042024", "09.04.2.23"]}, "Sholayar": {"records": 2151, "valid_dates": 2148, "start": "2020-08-13", "end": "2026-11-27", "duplicate_dates": 0, "malformed_dates": 3, "examples": ["07-12-2025", "10.042024", "09.04.2.23"]}, "Idamalayar": {"records": 2151, "valid_dates": 2148, "start": "2020-08-13", "end": "2026-11-27", "duplicate_dates": 0, "malformed_dates": 3, "examples": ["07-12-2025", "10.042024", "09.04.2.23"]}, "Idukki": {"records": 2151, "valid_dates": 2148, "start": "2020-08-13", "end": "2026-11-27", "duplicate_dates": 0, "malformed_dates": 3, "examples": ["07-12-2025", "10.042024", "09.04.2.23"]}}`.
- `dam_metadata.csv` carries `coordinate_source`; coordinates are attributed to a repository maintainer and are not independently verified.
- Hydrological grouping in the supplied records: Poringalkuthu and Sholayar are labeled Chalakudy; Idamalayar and Idukki are labeled Periyar. Periyar records are not treated as direct Chalakudy inputs.

### Flood-event inventory

- `India_Flood_Inventory_v3.csv` contains national event records, including 91 rows listing Thrissur. `Major_Flood_Events_2016_2025.xlsx` includes a separate small Thrissur sheet. `Start Date`/`End Date` raw text is preserved in `validated_event_inventory.csv`.
- The supplied event README attributes the dataset to HydroSense Lab, IIT Delhi, in collaboration with IMD; it links the Zenodo record and a pinned GitHub revision. Verify release-specific license terms before redistribution.
- ISO dates are parsed directly; non-ISO numeric dates are parsed only when day/month order is unambiguous. Ambiguous dates remain blank with a status.
- Coordinates are reported values, not independently verified. District-only records provide regional context, not site-level inundation proof.
- `Major_Flood_Events_2016_2025.xlsx` sheets were inspected without installing a spreadsheet dependency; sheet dimensions and headers are recorded in `historical_audit_summary.json`.

### Other files

- CWC gauge list: station metadata only, not historical stage/discharge observations.
- District boundary vector: administrative boundary only, not drainage or catchment delineation. Its README attributes DataMeet map data to CC BY 4.0; the separate maps license file also exists and should be reviewed for intended reuse.
- Catalog/README/license files: contextual claims and provenance; not measurement data.
- The Assam station-day CSV has no provider, license, river-level unit, or target-generation script in the supplied catalog/archive; only its archive entry and checksum are traceable here.
