"""Find human-review outlet candidates on a DEM-derived stream raster."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class CandidateOutlet:
    row: int
    column: int
    segment_id: int
    flow_accumulation_cells: int
    upstream_area_km2: float
    x: float
    y: float
    distance_from_reference_m: float
    status: str = "provisional_review_candidate"
    accepted: bool = False


def select_candidate_outlets(
    accumulation: np.ndarray,
    stream_segments: np.ndarray,
    *,
    geotransform: tuple[float, float, float, float, float, float],
    reference_xy: tuple[float, float],
    cell_area_m2: float,
    minimum_area_km2: float,
    maximum_area_km2: float,
    maximum_candidates: int = 3,
    minimum_spacing_m: float = 300.0,
    stream_nodata: int | float = 65535,
) -> list[CandidateOutlet]:
    """Return nearby confluence-like cells for review; never accept a catchment.

    A cell is considered a terrain-derived confluence candidate when its 3x3
    neighborhood contains at least two nonzero stream-segment identifiers.
    The supplied area interval is a discovery filter only. It is not an
    acceptance criterion; every result is marked ``accepted=False``.
    """
    if accumulation.ndim != 2 or stream_segments.ndim != 2:
        raise ValueError("Accumulation and stream rasters must be two-dimensional")
    if accumulation.shape != stream_segments.shape:
        raise ValueError("Accumulation and stream rasters must have identical dimensions")
    if cell_area_m2 <= 0 or minimum_area_km2 <= 0 or maximum_area_km2 <= minimum_area_km2:
        raise ValueError("Cell area and candidate area bounds must be positive and ordered")
    if maximum_candidates <= 0 or minimum_spacing_m < 0:
        raise ValueError("Candidate count must be positive and spacing nonnegative")
    if geotransform[2] != 0 or geotransform[4] != 0:
        raise ValueError("Rotated rasters are unsupported for candidate coordinate extraction")

    pixel_area = abs(geotransform[1] * geotransform[5])
    if not np.isclose(pixel_area, cell_area_m2, rtol=1e-6, atol=1e-6):
        raise ValueError("Declared cell area does not match the raster geotransform")

    min_cells = minimum_area_km2 * 1_000_000 / cell_area_m2
    max_cells = maximum_area_km2 * 1_000_000 / cell_area_m2
    valid_stream = (stream_segments != 0) & (stream_segments != stream_nodata)
    candidates: list[CandidateOutlet] = []
    reference_x, reference_y = reference_xy
    x0, pixel_width, _, y0, _, pixel_height = geotransform

    for row, column in zip(*np.where(valid_stream)):
        accumulation_cells = int(accumulation[row, column])
        if accumulation_cells < min_cells or accumulation_cells > max_cells:
            continue

        row_start, row_end = max(0, row - 1), min(stream_segments.shape[0], row + 2)
        col_start, col_end = max(0, column - 1), min(stream_segments.shape[1], column + 2)
        neighbors = stream_segments[row_start:row_end, col_start:col_end]
        neighbor_ids = np.unique(neighbors[(neighbors != 0) & (neighbors != stream_nodata)])
        if len(neighbor_ids) < 2:
            continue

        x = x0 + (column + 0.5) * pixel_width
        y = y0 + (row + 0.5) * pixel_height
        candidates.append(
            CandidateOutlet(
                row=int(row),
                column=int(column),
                segment_id=int(stream_segments[row, column]),
                flow_accumulation_cells=accumulation_cells,
                upstream_area_km2=accumulation_cells * cell_area_m2 / 1_000_000,
                x=x,
                y=y,
                distance_from_reference_m=float(np.hypot(x - reference_x, y - reference_y)),
            )
        )

    candidates.sort(key=lambda candidate: (
        candidate.distance_from_reference_m,
        candidate.row,
        candidate.column,
    ))
    selected: list[CandidateOutlet] = []
    seen_segments: set[int] = set()
    for candidate in candidates:
        if candidate.segment_id in seen_segments:
            continue
        if any(
            np.hypot(candidate.x - existing.x, candidate.y - existing.y) < minimum_spacing_m
            for existing in selected
        ):
            continue
        selected.append(candidate)
        seen_segments.add(candidate.segment_id)
        if len(selected) == maximum_candidates:
            break
    return selected
