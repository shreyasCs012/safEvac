# Historical data provenance and implementation record

## Source archive

- Original archive: `C:\Users\shrey\Downloads\New folder.zip`
- Archive SHA-256: `2e74565bf9cce22098c3b8212dc2267efdaea55ee219e07ffacce63120bc8f1a`
- Ingested on: `2026-11-27T13:41:40.137473+00:00`
- Extraction: 298 unique approved files staged; 64 duplicate-content entries skipped; 12 unsupported entries left unextracted; 0 errors.
- The dry-run inventory was reviewed before extraction. ZIP members with code/script extensions were inventoried, hashed, and not executed or extracted.
- Raw assets were written once to `data/historical/raw/`; the extractor uses no-overwrite creation and SHA-256 duplicate detection. See `data/historical/manifests/ingestion_manifest.json` for per-entry provenance and `ingestion_dry_run_2026-11-27.json` for the reviewed preview.

## Findings from actual files

- Rainfall: 7,868 daily dam-site rows, 2020-08-13 through 2025-12-31; unit/reporting window remain unverified.
- Reservoir: 7,464 daily derived rows. Source JSON audit: `{"Poringalkuthu": {"records": 2151, "valid_dates": 2148, "start": "2020-08-13", "end": "2026-11-27", "duplicate_dates": 0, "malformed_dates": 3, "examples": ["07-12-2025", "10.042024", "09.04.2.23"]}, "Sholayar": {"records": 2151, "valid_dates": 2148, "start": "2020-08-13", "end": "2026-11-27", "duplicate_dates": 0, "malformed_dates": 3, "examples": ["07-12-2025", "10.042024", "09.04.2.23"]}, "Idamalayar": {"records": 2151, "valid_dates": 2148, "start": "2020-08-13", "end": "2026-11-27", "duplicate_dates": 0, "malformed_dates": 3, "examples": ["07-12-2025", "10.042024", "09.04.2.23"]}, "Idukki": {"records": 2151, "valid_dates": 2148, "start": "2020-08-13", "end": "2026-11-27", "duplicate_dates": 0, "malformed_dates": 3, "examples": ["07-12-2025", "10.042024", "09.04.2.23"]}}`. Suspect source values remain unchanged and flagged.
- Event inventory: 6,876 national/Thrissur records; non-ISO ambiguous date text is not silently reinterpreted. The inventory cannot establish a local flood extent.
- The supplied CWC list contains gauge metadata but no river gauge time series.
- The bundled catalog links the dam records to `https://dams.kseb.in/` and a pinned third-party GitHub data repository; source terms/field units still need confirmation. The flood inventory README links `https://zenodo.org/doi/10.5281/zenodo.4742142` and a pinned HydroSense Lab GitHub revision. The district-boundary README states CC BY 4.0.
- No provider/license metadata or generation script was found for the Assam station-day CSV in the supplied archive. Its SHA-256 identifies the bytes, not the original observation source.

## Transformations

Only derived research outputs were created: file inventory, duplicate report, quality findings, collection-status table, data dictionary, event table with source and parsing fields, and summary reports. Raw source rows were not edited. Missing values were not set to zero, and no coordinates, units, or observations were invented.

See `docs/historical_data_integration.md` for the exact commands, data limitations, and next acquisition needs.
