"""Builds provenance, collection, and quality reports for supplied historical files."""

from __future__ import annotations

import csv
import json
import re
import zipfile
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from datetime import date, datetime
from pathlib import Path
from typing import Any


def _read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def _find(root: Path, name: str) -> Path | None:
    matches = [path for path in root.rglob(name) if path.is_file()]
    return sorted(matches)[0] if matches else None


def _parse_iso(value: str) -> date | None:
    try:
        return date.fromisoformat(value.strip())
    except (ValueError, AttributeError):
        return None


def parse_event_date(value: str) -> tuple[str, str]:
    """Parse only unambiguous dates; ambiguous day/month text remains unparsed."""
    text = (value or "").strip()
    if not text:
        return "", "missing"
    iso_match = re.match(r"^(\d{4}-\d{2}-\d{2})(?:[ T].*)?$", text)
    if iso_match:
        parsed = _parse_iso(iso_match.group(1))
        return (parsed.isoformat(), "parsed_iso") if parsed else ("", "invalid_iso")
    match = re.match(r"^(\d{1,2})[-/.](\d{1,2})[-/.](\d{4})(?:\s+.*)?$", text)
    if not match:
        return "", "unparseable_format"
    first, second, year = (int(item) for item in match.groups())
    if first <= 12 and second <= 12:
        return "", "ambiguous_day_month_order"
    if first > 12 and second <= 12:
        day_value, month_value = first, second
    elif second > 12 and first <= 12:
        month_value, day_value = first, second
    else:
        return "", "invalid_date_components"
    try:
        return date(year, month_value, day_value).isoformat(), "parsed_unambiguous_numeric_order"
    except ValueError:
        return "", "invalid_date_components"


def _write_csv(path: Path, rows: list[dict[str, Any]], columns: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def _finding(dataset: str, field: str, issue: str, count: int, examples: list[Any], severity: str, action: str) -> dict[str, Any]:
    return {
        "dataset_identifier": dataset,
        "field": field,
        "issue_type": issue,
        "affected_rows": count,
        "example_original_values": json.dumps(examples[:5], ensure_ascii=False),
        "severity": severity,
        "record_modified": False,
        "recommended_action": action,
    }


def _xlsx_summary(path: Path) -> list[dict[str, Any]]:
    """Read workbook sheet names and dimensions from XLSX XML without installing readers."""
    main_ns = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    rel_ns = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    package_ns = "http://schemas.openxmlformats.org/package/2006/relationships"
    with zipfile.ZipFile(path) as workbook:
        wb = ET.fromstring(workbook.read("xl/workbook.xml"))
        rels = ET.fromstring(workbook.read("xl/_rels/workbook.xml.rels"))
        targets = {item.attrib["Id"]: item.attrib["Target"] for item in rels.findall(f"{{{package_ns}}}Relationship")}
        shared: list[str] = []
        if "xl/sharedStrings.xml" in workbook.namelist():
            root = ET.fromstring(workbook.read("xl/sharedStrings.xml"))
            shared = ["".join(node.itertext()) for node in root.findall(f"{{{main_ns}}}si")]
        result = []
        for sheet in wb.findall(f".//{{{main_ns}}}sheet"):
            target = targets.get(sheet.attrib.get(f"{{{rel_ns}}}id", ""), "")
            member = str(Path("xl") / target).replace("\\", "/")
            while member.startswith("xl/../"):
                member = member[6:]
            if member not in workbook.namelist():
                continue
            sheet_root = ET.fromstring(workbook.read(member))
            rows = sheet_root.findall(f".//{{{main_ns}}}sheetData/{{{main_ns}}}row")
            first = rows[0] if rows else None
            headers = []
            if first is not None:
                for cell in first.findall(f"{{{main_ns}}}c"):
                    value = cell.find(f"{{{main_ns}}}v")
                    text = value.text if value is not None else ""
                    if cell.attrib.get("t") == "s" and text:
                        text = shared[int(text)]
                    headers.append(text)
            result.append({"sheet": sheet.attrib.get("name", ""), "rows_including_header": len(rows), "first_row_values": headers})
        return result


def build_historical_reports(raw_root: str | Path, manifest_path: str | Path, report_dir: str | Path) -> dict[str, Any]:
    raw, reports = Path(raw_root), Path(report_dir)
    manifest = json.loads(Path(manifest_path).read_text(encoding="utf-8"))
    reports.mkdir(parents=True, exist_ok=True)
    findings: list[dict[str, Any]] = []

    inventory: list[dict[str, Any]] = []
    duplicates: list[dict[str, Any]] = []
    for entry in manifest.get("entries", []):
        if entry.get("is_directory"):
            continue
        combined = f"{entry.get('nested_archive_path', '')}/{entry.get('entry_path', '')}"
        file_name = entry.get("file_name", "")
        region = "national" if any(token in file_name for token in ("India_Flood_Inventory", "Master_Dataset_Catalog")) else (
            "Chalakudy" if "Chalakudy" in combined or "Kerala" in combined else (
                "Assam" if "Assam" in combined or "assam_station" in combined else "regional_or_national"
            )
        )
        inventory.append({
            "archive_path": entry.get("archive_path", ""),
            "nested_archive_path": entry.get("nested_archive_path", ""),
            "entry_path": entry.get("entry_path", ""),
            "file_name": entry.get("file_name", ""),
            "extension": entry.get("extension", ""),
            "compressed_size": entry.get("compressed_size", ""),
            "uncompressed_size": entry.get("uncompressed_size", ""),
            "sha256": entry.get("sha256", ""),
            "is_directory": entry.get("is_directory", False),
            "is_nested_archive": entry.get("is_nested_archive", False),
            "duplicate_of": entry.get("duplicate_of", "") or "",
            "extraction_status": entry.get("extraction_status", ""),
            "parsing_error": entry.get("parsing_error", "") or "",
            "region_classification": region,
        })
        if entry.get("duplicate_of"):
            duplicates.append({
                "sha256": entry.get("sha256", ""), "duplicate_entry": entry.get("entry_path", ""),
                "nested_archive_path": entry.get("nested_archive_path", ""),
                "canonical_entry": entry.get("duplicate_of", ""),
                "status": entry.get("extraction_status", ""),
            })
    _write_csv(reports / "data_inventory.csv", inventory, list(inventory[0]) if inventory else [])
    _write_csv(reports / "duplicate_report.csv", duplicates, ["sha256", "duplicate_entry", "nested_archive_path", "canonical_entry", "status"])

    rainfall_path = _find(raw, "damsite_rainfall_daily_2020_2025.csv")
    rainfall_stats: dict[str, Any] = {"present": bool(rainfall_path)}
    if rainfall_path:
        rainfall_rows = _read_csv(rainfall_path)
        dam_dates: dict[str, list[date]] = defaultdict(list)
        pairs: Counter[tuple[str, str]] = Counter()
        bad_dates: list[str] = []
        negative: list[str] = []
        missing_values = 0
        for row in rainfall_rows:
            dam = row.get("dam", "")
            parsed = _parse_iso(row.get("date", ""))
            if parsed:
                dam_dates[dam].append(parsed)
            else:
                bad_dates.append(row.get("date", ""))
            pairs[(dam, row.get("date", ""))] += 1
            value = row.get("rainfall_as_reported", "").strip()
            if value.lower() in {"", "na", "nan", "null"}:
                missing_values += 1
            else:
                try:
                    if float(value) < 0:
                        negative.append(value)
                except ValueError:
                    bad_dates.append(f"rainfall_as_reported={value}")
        duplicate_dates = sum(n - 1 for n in pairs.values() if n > 1)
        findings.append(_finding("chalakudy_damsite_rainfall", "rainfall_as_reported", "unit_ambiguity", len(rainfall_rows), [], "high", "Obtain source metadata defining unit and aggregation/reporting window before any rainfall accumulation, model forcing, or event linkage."))
        findings.append(_finding("chalakudy_damsite_rainfall", "date", "observation_window_unverified", len(rainfall_rows), [], "high", "Verify the timestamp/reporting window and publication time from the original provider before use as historical forecast input."))
        if missing_values:
            findings.append(_finding("chalakudy_damsite_rainfall", "rainfall_as_reported", "missing_values", missing_values, ["NA"], "medium", "Preserve missing values; determine gaps from source rather than treating as zero."))
        if negative:
            findings.append(_finding("chalakudy_damsite_rainfall", "rainfall_as_reported", "negative_value", len(negative), negative, "high", "Retain and investigate against source records; do not silently correct."))
        if duplicate_dates:
            findings.append(_finding("chalakudy_damsite_rainfall", "dam,date", "duplicate_station_date", duplicate_dates, [], "high", "Resolve against source records before aggregating."))
        if bad_dates:
            findings.append(_finding("chalakudy_damsite_rainfall", "date", "invalid_or_non_numeric", len(bad_dates), bad_dates, "medium", "Retain original rows and resolve date/value representation from source."))
        rainfall_stats = {
            "present": True, "rows": len(rainfall_rows), "dams": sorted(dam_dates),
            "start": min((d for values in dam_dates.values() for d in values), default=None).isoformat() if dam_dates else None,
            "end": max((d for values in dam_dates.values() for d in values), default=None).isoformat() if dam_dates else None,
            "units": "unverified", "reporting_window": "unverified", "missing_value_rows": missing_values,
            "duplicate_dam_date_rows": duplicate_dates, "invalid_dates_or_numbers": len(bad_dates),
            "negative_rows": len(negative),
            "daily_records_by_dam": {dam: len(values) for dam, values in sorted(dam_dates.items())},
            "per_dam_coverage": {dam: {"start": min(values).isoformat(), "end": max(values).isoformat(), "date_count": len(set(values)), "calendar_days": (max(values) - min(values)).days + 1, "missing_days": (max(values) - min(values)).days + 1 - len(set(values))} for dam, values in sorted(dam_dates.items()) if values},
        }

    dams_path = _find(raw, "dams_daily_2020_2025.csv")
    dam_rows: list[dict[str, str]] = _read_csv(dams_path) if dams_path else []
    if dam_rows:
        by_dam: dict[str, list[dict[str, str]]] = defaultdict(list)
        invalid_iso: list[str] = []
        malformed_published: list[str] = []
        suspect: list[str] = []
        for row in dam_rows:
            by_dam[row.get("dam", "")].append(row)
            if _parse_iso(row.get("date_iso", "")) is None:
                invalid_iso.append(row.get("date_iso", ""))
            published = row.get("date_as_published", "")
            if not (re.match(r"^\d{1,2}\.\d{1,2}\.\d{4}$", published) and _safe_dmy(published)):
                malformed_published.append(published)
            if row.get("level_suspect", "").lower() == "true":
                suspect.append(f"{row.get('dam')} {published} {row.get('waterLevel')}")
        findings.append(_finding("chalakudy_reservoir_observations", "waterLevel/liveStorage/inflow/outflow", "unit_metadata_missing", len(dam_rows), [], "high", "Obtain authoritative field units, vertical datum, and storage/discharge definitions; retain source values unchanged."))
        findings.append(_finding("chalakudy_dam_metadata", "latitude/longitude", "coordinates_unverified", 4, [], "medium", "Verify each dam coordinate from an authoritative source before spatial linkage."))
        if invalid_iso:
            findings.append(_finding("chalakudy_reservoir_observations", "date_iso", "invalid_date", len(invalid_iso), invalid_iso, "high", "Retain the record and original date; confirm with the original source."))
        if malformed_published:
            findings.append(_finding("chalakudy_reservoir_observations", "date_as_published", "malformed_published_date", len(malformed_published), malformed_published, "high", "Do not infer a corrected date; compare the raw published source and preserve unresolved records."))
        if suspect:
            findings.append(_finding("chalakudy_reservoir_observations", "waterLevel", "source_suspect_flag", len(suspect), suspect, "high", "Keep original values and flag; confirm units/transcription with the source before analysis."))
        findings.append(_finding("chalakudy_reservoir_observations", "river_system", "hydrological_relevance_filter", len(dam_rows), ["Poringalkuthu/Sholayar: Chalakudy system", "Idamalayar/Idukki: Periyar system"], "medium", "Only use Poringalkuthu/Sholayar as candidate Chalakudy context. Do not use Periyar-system records as direct catchment inputs without verified connectivity."))
        for dam, items in sorted(by_dam.items()):
            valid_dates = [_parse_iso(item.get("date_iso", "")) for item in items]
            dates = [value for value in valid_dates if value]
            missing = (max(dates) - min(dates)).days + 1 - len(set(dates)) if dates else 0
            if missing:
                findings.append(_finding(f"dam:{dam}", "date_iso", "temporal_gaps", missing, [], "medium", "Keep gaps explicit; do not impute zero or interpolate without a declared method."))

    original_json_stats = {}
    for dam in ("Poringalkuthu", "Sholayar", "Idamalayar", "Idukki"):
        path = _find(raw, f"{dam}.json")
        if not path:
            continue
        try:
            source_doc = json.loads(path.read_text(encoding="utf-8"))
            records = source_doc.get("data", [])
            bad = [record.get("date", "") for record in records if not _safe_dmy(record.get("date", ""))]
            valid_dates = []
            for record in records:
                try:
                    valid_dates.append(datetime.strptime(record.get("date", ""), "%d.%m.%Y").date())
                except ValueError:
                    continue
            duplicate_count = len(valid_dates) - len(set(valid_dates))
            original_json_stats[dam] = {
                "records": len(records), "valid_dates": len(valid_dates),
                "start": min(valid_dates).isoformat() if valid_dates else None,
                "end": max(valid_dates).isoformat() if valid_dates else None,
                "duplicate_dates": duplicate_count, "malformed_dates": len(bad), "examples": bad[:5],
            }
            if bad:
                findings.append(_finding(f"dam_source_json:{dam}", "date", "malformed_source_date", len(bad), bad, "high", "Preserve source entries; reconcile date with the publisher before producing any normalized record."))
        except (OSError, json.JSONDecodeError) as exc:
            original_json_stats[dam] = {"parsing_error": str(exc)}

    event_path = _find(raw, "India_Flood_Inventory_v3.csv")
    event_records: list[dict[str, Any]] = []
    event_stats: dict[str, Any] = {"present": bool(event_path)}
    if event_path:
        source_events = _read_csv(event_path)
        parse_status = Counter()
        for row in source_events:
            original_start = row.get("Start Date", "")
            original_end = row.get("End Date", "")
            parsed_start, status = parse_event_date(original_start)
            parsed_end, end_status = parse_event_date(original_end)
            parse_status[status] += 1
            lat, lon = row.get("Latitude", "").strip(), row.get("Longitude", "").strip()
            has_coordinates = False
            try:
                has_coordinates = bool(lat and lon and -90 <= float(lat) <= 90 and -180 <= float(lon) <= 180)
            except ValueError:
                pass
            if status not in {"parsed_iso", "parsed_unambiguous_numeric_order", "missing"}:
                pass
            event_records.append({
                "event_id": row.get("UEI", ""), "original_event_date": original_start,
                "parsed_event_date": parsed_start, "original_end_date": original_end,
                "parsed_end_date": parsed_end, "date_parse_status": status,
                "end_date_parse_status": end_status, "location": row.get("Location", ""),
                "district": row.get("Districts", ""), "state": row.get("State", ""),
                "latitude_original": lat, "longitude_original": lon,
                "source": row.get("Event Source", ""), "source_id": row.get("Event Souce ID", ""),
                "geographic_precision": "coordinates_reported_unverified" if has_coordinates else ("district_or_text_only" if row.get("Districts") or row.get("Location") else "unknown"),
                "verification_status": "source_inventory_not_independently_verified",
                "severity_original": row.get("Severity", ""), "event_cause_original": row.get("Main Cause", ""),
            })
        if parse_status.get("ambiguous_day_month_order"):
            examples = [item["original_event_date"] for item in event_records if item["date_parse_status"] == "ambiguous_day_month_order"]
            findings.append(_finding("india_flood_inventory_national", "Start Date", "ambiguous_date_order", parse_status["ambiguous_day_month_order"], examples, "high", "Verify date order against source metadata; keep parsed date blank until unambiguous."))
        _write_csv(reports / "validated_event_inventory.csv", event_records, list(event_records[0]) if event_records else [])
        thrissur_count = sum("thrissur" in row.get("Districts", "").lower() for row in source_events)
        coordinate_rows = sum(bool(row.get("Latitude", "").strip() and row.get("Longitude", "").strip()) for row in source_events)
        event_stats = {"present": True, "rows": len(source_events), "thrissur_district_rows": thrissur_count, "coordinate_rows": coordinate_rows, "date_parse_status_counts": dict(parse_status), "parsed_events": sum(parse_status[key] for key in ("parsed_iso", "parsed_unambiguous_numeric_order")), "xlsx_review": []}
        xlsx = _find(raw, "Major_Flood_Events_2016_2025.xlsx")
        if xlsx:
            try:
                event_stats["xlsx_review"] = _xlsx_summary(xlsx)
            except Exception as exc:
                event_stats["xlsx_review_error"] = f"{type(exc).__name__}: {exc}"
        findings.append(_finding("india_flood_inventory_national", "Districts/Location", "geographic_precision_limit", len(source_events), [], "medium", "Use district-level entries as regional context only; they do not establish inundation at a specific Chalakudy location."))

    gauge_path = _find(raw, "cwc_gauge_list_chalakudy.csv")
    gauge_rows = _read_csv(gauge_path) if gauge_path else []
    if gauge_rows:
        findings.append(_finding("chalakudy_cwc_gauge_list", "all", "station_metadata_not_timeseries", len(gauge_rows), [], "high", "Acquire historical gauge observations (level/discharge and timestamps) from CWC/India-WRIS; station metadata alone is not a time series."))

    quality_fields = ["dataset_identifier", "field", "issue_type", "affected_rows", "example_original_values", "severity", "record_modified", "recommended_action"]
    _write_csv(reports / "quality_report.csv", findings, quality_fields)

    status_rows = [
        {"data_category": "Rainfall observations", "status": "partially_available", "evidence": f"Daily dam-site dataset; {rainfall_stats.get('rows', 0)} rows, dates {rainfall_stats.get('start')}–{rainfall_stats.get('end')}; units/reporting interval unresolved.", "limitation": "Point measurements at four dam sites; not catchment-wide rainfall."},
        {"data_category": "Archived weather forecasts", "status": "missing", "evidence": "No archived issue-time/valid-time forecast series identified.", "limitation": "Cannot reconstruct what forecast was available at historical decision time."},
        {"data_category": "River gauge observations", "status": "missing", "evidence": f"CWC station list has {len(gauge_rows)} metadata rows; no gauge time-series values identified.", "limitation": "Dam reservoir level is not river gauge stage/discharge."},
        {"data_category": "Reservoir observations", "status": "partially_available", "evidence": f"{len(dam_rows)} daily derived dam records plus four original JSON source files; source includes suspect values/malformed dates; metadata units/datum unverified.", "limitation": "Idamalayar/Idukki are Periyar-system records and not direct Chalakudy inputs absent verified connectivity."},
        {"data_category": "Terrain", "status": "partially_available", "evidence": "Project cache contains Copernicus GLO-30 DSM, ~30 m; existing project metadata documents EPSG:32643 processing.", "limitation": "DSM is not a bare-earth street-scale DTM; not supplied by the historical archive."},
        {"data_category": "Catchment boundaries", "status": "unverified", "evidence": "Project has provisional DEM-derived C1/C2/C3 review basins; none accepted.", "limitation": "No outlet accepted; derived basins are not authoritative catchments."},
        {"data_category": "Drainage network", "status": "missing", "evidence": "Archive provides an administrative boundary only; no authoritative connected drainage inventory identified.", "limitation": "Urban drains, culverts, and modified channels are not captured."},
        {"data_category": "Flood extent observations", "status": "missing", "evidence": "No event-specific georeferenced inundation observations identified.", "limitation": "Cannot calibrate/validate spatial flood extent."},
        {"data_category": "Flood depth", "status": "missing", "evidence": "No measured or independently derived Chalakudy flood-depth surface identified.", "limitation": "No depth validation target."},
        {"data_category": "Flood event inventory", "status": "partially_available", "evidence": f"National inventory has {event_stats.get('rows', 0)} rows, including {event_stats.get('thrissur_district_rows', 0)} rows listing Thrissur; some dates have unresolved day/month order.", "limitation": "Does not prove inundation at a particular Chalakudy coordinate."},
        {"data_category": "Exposure", "status": "missing", "evidence": "No validated building/road/population inventory in the Chalakudy subset.", "limitation": "Impact totals cannot be supported."},
        {"data_category": "Safe locations", "status": "missing", "evidence": "No official shelter/site capacity and access data identified.", "limitation": "No safety certification or evacuation routing."},
    ]
    _write_csv(reports / "collection_status.csv", status_rows, ["data_category", "status", "evidence", "limitation"])

    data_dictionary = _render_dictionary(rainfall_stats, dam_rows, event_stats, original_json_stats)
    (reports / "data_dictionary.md").write_text(data_dictionary, encoding="utf-8")
    provenance = _render_provenance(manifest, rainfall_stats, dam_rows, event_stats, original_json_stats)
    (reports / "provenance_report.md").write_text(provenance, encoding="utf-8")
    summary = {
        "inventory_files": len(inventory), "duplicate_entries": len(duplicates),
        "quality_findings": len(findings), "rainfall": rainfall_stats,
        "dam_rows": len(dam_rows), "dam_source_json": original_json_stats,
        "events": event_stats, "cwc_gauge_rows": len(gauge_rows),
    }
    (reports / "historical_audit_summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return summary


def _safe_dmy(value: str) -> bool:
    try:
        datetime.strptime(value.strip(), "%d.%m.%Y")
        return True
    except (ValueError, AttributeError):
        return False


def _render_dictionary(rainfall: dict[str, Any], dams: list[dict[str, str]], events: dict[str, Any], source_json: dict[str, Any]) -> str:
    return f"""# Historical data dictionary and conventions

## Source data status

Raw source files remain under `data/historical/raw/` and are unchanged. This document describes names and types as supplied; it does not convert units.

### Daily dam-site rainfall

- File: `damsite_rainfall_daily_2020_2025.csv` ({rainfall.get('rows', 0):,} rows; {', '.join(rainfall.get('dams', []))}).
- Fields: `date` (source date text), `dam` (site name), `rainfall_as_reported` (numeric source value; **unit and reporting window unverified**), `cum_3d`, `cum_7d`, `cum_15d`, `cum_30d` (source cumulative fields; `NA` retained).
- Spatial meaning: point measurements at dam sites, not catchment-average rainfall.
- The catalog attributes the underlying daily dam records to a third-party scrape of KSEB Dam Safety/Kerala SDMA and links to a pinned GitHub repository revision. It lists an MIT repository license but says upstream source terms are unstated; review before redistribution.

### Reservoir observations

- File: `dams_daily_2020_2025.csv` ({len(dams):,} derived daily records). Fields include dam/system, ISO and published date text, water level, live storage, percentage, inflow, powerhouse discharge, spillway release, total outflow, rainfall, remarks, and `level_suspect`.
- Units/vertical datum for measures are not established by the supplied data dictionary; retain values as reported.
- Original JSON source files are retained. Audit of their record counts and malformed dates: `{json.dumps(source_json, ensure_ascii=False)}`.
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
"""


def _render_provenance(manifest: dict[str, Any], rainfall: dict[str, Any], dams: list[dict[str, str]], events: dict[str, Any], source_json: dict[str, Any]) -> str:
    summary = manifest.get("summary", {})
    return f"""# Historical data provenance and implementation record

## Source archive

- Original archive: `{manifest.get('source_archive')}`
- Archive SHA-256: `{manifest.get('archive_sha256')}`
- Ingested on: `{manifest.get('created_at_utc')}`
- Extraction: {summary.get('extracted', 0)} unique approved files staged; {summary.get('duplicates_skipped', 0)} duplicate-content entries skipped; {summary.get('unsupported', 0)} unsupported entries left unextracted; {summary.get('errors', 0)} errors.
- The dry-run inventory was reviewed before extraction. ZIP members with code/script extensions were inventoried, hashed, and not executed or extracted.
- Raw assets were written once to `data/historical/raw/`; the extractor uses no-overwrite creation and SHA-256 duplicate detection. See `data/historical/manifests/ingestion_manifest.json` for per-entry provenance and `ingestion_dry_run_2026-11-27.json` for the reviewed preview.

## Findings from actual files

- Rainfall: {rainfall.get('rows', 0):,} daily dam-site rows, {rainfall.get('start')} through {rainfall.get('end')}; unit/reporting window remain unverified.
- Reservoir: {len(dams):,} daily derived rows. Source JSON audit: `{json.dumps(source_json, ensure_ascii=False)}`. Suspect source values remain unchanged and flagged.
- Event inventory: {events.get('rows', 0):,} national/Thrissur records; non-ISO ambiguous date text is not silently reinterpreted. The inventory cannot establish a local flood extent.
- The supplied CWC list contains gauge metadata but no river gauge time series.
- The bundled catalog links the dam records to `https://dams.kseb.in/` and a pinned third-party GitHub data repository; source terms/field units still need confirmation. The flood inventory README links `https://zenodo.org/doi/10.5281/zenodo.4742142` and a pinned HydroSense Lab GitHub revision. The district-boundary README states CC BY 4.0.
- No provider/license metadata or generation script was found for the Assam station-day CSV in the supplied archive. Its SHA-256 identifies the bytes, not the original observation source.

## Transformations

Only derived research outputs were created: file inventory, duplicate report, quality findings, collection-status table, data dictionary, event table with source and parsing fields, and summary reports. Raw source rows were not edited. Missing values were not set to zero, and no coordinates, units, or observations were invented.

See `docs/historical_data_integration.md` for the exact commands, data limitations, and next acquisition needs.
"""


def main(argv: list[str] | None = None) -> int:
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-root", required=True, type=Path)
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--report-dir", required=True, type=Path)
    args = parser.parse_args(argv)
    result = build_historical_reports(args.raw_root, args.manifest, args.report_dir)
    print(json.dumps({key: result[key] for key in ("inventory_files", "duplicate_entries", "quality_findings", "dam_rows", "cwc_gauge_rows")}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
