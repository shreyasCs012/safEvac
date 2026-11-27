"""Raster local-inertial solver with closed boundaries and conservative fluxes."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

GRAVITY = 9.80665


@dataclass(frozen=True)
class Snapshot:
    time_s: float
    depth_m: np.ndarray


@dataclass(frozen=True)
class SimulationResult:
    snapshots: list[Snapshot]
    final_depth_m: np.ndarray
    max_depth_m: np.ndarray
    final_volume_m3: float
    rainfall_input_m3: float
    mass_balance_error_m3: float
    steps: int
    min_timestep_s: float
    peak_depth_m: float


def simulate(
    elevation_m: np.ndarray,
    *,
    cell_size: float,
    rainfall_mm_hr: float,
    rain_duration_s: float,
    end_time_s: float,
    roughness: float = 0.04,
    initial_depth_m: np.ndarray | None = None,
    output_interval_s: float = 60.0,
    cfl: float = 0.35,
    max_timestep_s: float = 2.0,
) -> SimulationResult:
    """Run a closed-domain, rain-on-grid local-inertial shallow-water approximation.

    The projected square-cell spacing is in metres. Uniform effective rainfall is
    applied while ``t < rain_duration_s``. No infiltration, drains, buildings, or
    open-boundary losses are represented.
    """
    z = np.asarray(elevation_m, dtype=np.float64)
    if z.ndim != 2 or min(z.shape) < 2 or not np.all(np.isfinite(z)):
        raise ValueError("elevation_m must be a finite 2D array at least 2x2")
    if cell_size <= 0 or not np.isfinite(cell_size):
        raise ValueError("cell_size must be positive and finite")
    if rainfall_mm_hr < 0 or rain_duration_s < 0 or end_time_s <= 0:
        raise ValueError("rainfall and duration must be nonnegative; end time must be positive")
    if roughness <= 0 or output_interval_s <= 0 or max_timestep_s <= 0 or not (0 < cfl <= 0.5):
        raise ValueError("roughness, output interval, and timestep must be positive; CFL must be in (0, 0.5]")
    h = np.zeros_like(z) if initial_depth_m is None else np.asarray(initial_depth_m, dtype=np.float64).copy()
    if h.shape != z.shape or not np.all(np.isfinite(h)) or np.any(h < 0):
        raise ValueError("initial_depth_m must match the elevation grid and be finite/nonnegative")

    ny, nx = z.shape
    dx = dy = float(cell_size)
    area = dx * dy
    rain_rate = rainfall_mm_hr / 1000.0 / 3600.0
    qx = np.zeros((ny, nx + 1), dtype=np.float64)  # positive east
    qy = np.zeros((ny + 1, nx), dtype=np.float64)  # positive north
    t = 0.0
    steps = 0
    min_dt = float("inf")
    rain_input = 0.0
    snapshots = [Snapshot(0.0, h.copy())]
    max_depth = h.copy()
    next_output = output_interval_s

    while t < end_time_s - 1e-10:
        wet = h > 1e-7
        max_h = float(np.max(h))
        speed = 0.0
        if max_h > 0.0:
            hfx = np.maximum(np.maximum(h[:, :-1], h[:, 1:]), 1e-7)
            hfy = np.maximum(np.maximum(h[:-1, :], h[1:, :]), 1e-7)
            if qx[:, 1:-1].size:
                speed = max(speed, float(np.max(np.abs(qx[:, 1:-1]) / hfx)))
            if qy[1:-1, :].size:
                speed = max(speed, float(np.max(np.abs(qy[1:-1, :]) / hfy)))
        wave_speed = np.sqrt(GRAVITY * max(max_h, 1e-7))
        stable_dt = cfl * min(dx, dy) / max(wave_speed + speed, 1e-9)
        dt = min(max_timestep_s, stable_dt, end_time_s - t)
        if t < rain_duration_s:
            dt = min(dt, rain_duration_s - t)
        dt = min(dt, next_output - t)
        if dt <= 1e-10:
            t = min(end_time_s, next_output, rain_duration_s if t < rain_duration_s else end_time_s)
            continue

        eta = z + h
        # Local-inertial momentum update on interior faces; closed exterior edges.
        hfx = np.maximum(np.maximum(h[:, :-1], h[:, 1:]), 1e-7)
        grad_x = (eta[:, 1:] - eta[:, :-1]) / dx
        old_x = qx[:, 1:-1]
        qx[:, 1:-1] = (old_x - GRAVITY * hfx * dt * grad_x) / (
            1.0 + GRAVITY * roughness**2 * dt * np.abs(old_x) / hfx ** (7.0 / 3.0)
        )
        dry_x = (h[:, :-1] <= 1e-7) & (h[:, 1:] <= 1e-7)
        qx[:, 1:-1][dry_x] = 0.0

        hfy = np.maximum(np.maximum(h[:-1, :], h[1:, :]), 1e-7)
        grad_north = (eta[:-1, :] - eta[1:, :]) / dy
        old_y = qy[1:-1, :]
        qy[1:-1, :] = (old_y + GRAVITY * hfy * dt * grad_north) / (
            1.0 + GRAVITY * roughness**2 * dt * np.abs(old_y) / hfy ** (7.0 / 3.0)
        )
        dry_y = (h[:-1, :] <= 1e-7) & (h[1:, :] <= 1e-7)
        qy[1:-1, :][dry_y] = 0.0

        # Rain is a source term. Limit all outgoing face volumes per donor cell,
        # so the conservative update cannot remove more water than is available.
        rain_depth = rain_rate * dt if t < rain_duration_s else 0.0
        available = h + rain_depth
        outgoing = (
            np.maximum(qx[:, 1:], 0.0) * dt / dx
            + np.maximum(-qx[:, :-1], 0.0) * dt / dx
            + np.maximum(qy[:-1, :], 0.0) * dt / dy
            + np.maximum(-qy[1:, :], 0.0) * dt / dy
        )
        limiter = np.minimum(1.0, available / np.maximum(outgoing, 1e-30))
        # qx interior face i: positive donor is cell i-1; negative donor cell i.
        fx = qx[:, 1:-1]
        qx[:, 1:-1] = np.where(fx >= 0.0, fx * limiter[:, :-1], fx * limiter[:, 1:])
        # qy face j: positive donor is cell j; negative donor cell j-1.
        fy = qy[1:-1, :]
        qy[1:-1, :] = np.where(fy >= 0.0, fy * limiter[1:, :], fy * limiter[:-1, :])

        h = available - dt * ((qx[:, 1:] - qx[:, :-1]) / dx + (qy[:-1, :] - qy[1:, :]) / dy)
        if float(h.min()) < -1e-9:
            raise FloatingPointError(f"negative water depth ({h.min():.3g} m); reduce timestep/CFL")
        h = np.maximum(h, 0.0)
        rain_input += rain_depth * area * nx * ny
        max_depth = np.maximum(max_depth, h)
        t += dt
        steps += 1
        min_dt = min(min_dt, dt)
        if abs(t - next_output) <= 1e-7 or t >= end_time_s - 1e-10:
            snapshots.append(Snapshot(float(t), h.copy()))
            next_output += output_interval_s

    final_volume = float(h.sum() * area)
    initial_volume = float((np.zeros_like(h) if initial_depth_m is None else initial_depth_m).sum() * area)
    expected_volume = initial_volume + rain_input
    return SimulationResult(
        snapshots=snapshots,
        final_depth_m=h,
        max_depth_m=max_depth,
        final_volume_m3=final_volume,
        rainfall_input_m3=rain_input,
        mass_balance_error_m3=final_volume - expected_volume,
        steps=steps,
        min_timestep_s=min_dt,
        peak_depth_m=float(max_depth.max()),
    )
