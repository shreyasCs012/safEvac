"""Select review-only candidate outlet cells from GRASS DEM hydrology outputs.

Run with the installed QGIS Python runtime. This utility does not select or
approve an outlet; it creates a reproducible short list for human inspection.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from osgeo import gdal, osr


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from gis.candidates import select_candidate_outlets  # noqa: E402
from study_area import load_study_area  # noqa: E402


def analyze(output_dir: Path) -> Path:
    output_dir = output_dir.resolve()
    accumulation_path = output_dir / "flow_accumulation_cells.tif"
    stream_path = output_dir / "dem_derived_stream_network.tif"
    for path in (accumulation_path, stream_path):
        if not path.is_file():
            raise FileNotFoundError(f"Required hydrology raster is missing: {path}")

    accumulation_ds = gdal.Open(str(accumulation_path), gdal.GA_ReadOnly)
    stream_ds = gdal.Open(str(stream_path), gdal.GA_ReadOnly)
    if not accumulation_ds or not stream_ds:
        raise RuntimeError("GDAL could not open the hydrology rasters")
    if accumulation_ds.GetProjection() != stream_ds.GetProjection():
        raise ValueError("Flow accumulation and stream rasters have different CRS definitions")

    source_srs = osr.SpatialReference()
    source_srs.ImportFromWkt(accumulation_ds.GetProjection())
    source_srs.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
    geographic_srs = osr.SpatialReference()
    geographic_srs.ImportFromEPSG(4326)
    geographic_srs.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
    to_projected = osr.CoordinateTransformation(geographic_srs, source_srs)
    to_geographic = osr.CoordinateTransformation(source_srs, geographic_srs)

    study_area = load_study_area()
    anchor_x, anchor_y, _ = to_projected.TransformPoint(study_area.longitude, study_area.latitude)
    gt = accumulation_ds.GetGeoTransform()
    cell_area_m2 = abs(gt[1] * gt[5])
    candidates = select_candidate_outlets(
        accumulation_ds.GetRasterBand(1).ReadAsArray(),
        stream_ds.GetRasterBand(1).ReadAsArray(),
        geotransform=gt,
        reference_xy=(anchor_x, anchor_y),
        cell_area_m2=cell_area_m2,
        minimum_area_km2=study_area.candidate_area_range_km2[0],
        maximum_area_km2=study_area.candidate_area_range_km2[1],
        maximum_candidates=3,
        minimum_spacing_m=300.0,
        stream_nodata=int(stream_ds.GetRasterBand(1).GetNoDataValue() or 65535),
    )
    if not candidates:
        raise RuntimeError("No terrain-derived stream cells met the review filter; no outlet was chosen")

    rows = []
    for index, candidate in enumerate(candidates, start=1):
        lon, lat, _ = to_geographic.TransformPoint(candidate.x, candidate.y)
        rows.append({
            "candidate_id": f"C{index}",
            "projected_x_m": candidate.x,
            "projected_y_m": candidate.y,
            "longitude": lon,
            "latitude": lat,
            "estimated_upstream_area_km2": candidate.upstream_area_km2,
            "flow_accumulation_cells": candidate.flow_accumulation_cells,
            "dem_stream_segment_id": candidate.segment_id,
            "distance_from_reference_m": candidate.distance_from_reference_m,
            "raster_row": candidate.row,
            "raster_column": candidate.column,
            "status": candidate.status,
            "accepted": candidate.accepted,
        })

    result = {
        "study_area": study_area.name,
        "reference_location": {"latitude": study_area.latitude, "longitude": study_area.longitude,
                               "role": study_area.reference_role},
        "projected_crs": study_area.projected_crs,
        "candidate_area_range_km2": list(study_area.candidate_area_range_km2),
        "area_range_is_acceptance_rule": False,
        "selection_method": (
            "Nearest unique segment cells on the GRASS single-flow-direction stream raster, "
            "where a 3x3 neighborhood contains at least two segment IDs and DEM flow accumulation "
            "falls inside the advisory area range; candidates are spaced at least 300 m apart."
        ),
        "drainage_evidence": "DEM-derived only; no authoritative or OSM drainage vectors were available for confirmation.",
        "candidates": rows,
    }
    target = output_dir / "candidate_outlets.json"
    target.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(f"Wrote {len(rows)} provisional review candidates: {target}")
    for row in rows:
        print(
            f"{row['candidate_id']}: lon={row['longitude']:.8f}, lat={row['latitude']:.8f}; "
            f"flow-accumulation estimate={row['estimated_upstream_area_km2']:.4f} km²; "
            f"accepted={row['accepted']}"
        )
    return target


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "outputs" / "chalakudy")
    args = parser.parse_args()
    analyze(args.output_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
