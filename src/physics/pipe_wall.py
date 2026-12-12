"""Radial diffusion + partitioning of a contaminant in a polymer pipe wall,
coupled to a well-mixed, stagnant water column.

Governing equation in the wall (r_i <= r <= r_o):
    dCp/dt = D (1/r) d/dr ( r dCp/dr )
Inner wall: local equilibrium partitioning  Cp(r_i) = K * Cw.
Outer wall: no flux (default) -- the outer surface is treated as impermeable.
Water (volume V per unit length, pi r_i^2):
    V dCw/dt = - (2 pi r_i) * D * dCp/dr |_{r_i}  - k_loss * V * Cw

Discretisation: conservative cell-centred finite volumes in the annulus. The
inner boundary is a half-cell conductance between the water (via K*Cw) and the
first wall cell. The semi-discrete system is linear and time-invariant between
operations, so it is advanced EXACTLY in time with a matrix exponential
(no time-step stability limit). Operations:

  * "stagnate"  : closed system, water and wall exchange mass (batch).
  * "expose"    : water held at a fixed concentration C_exp (continuously
                  renewed contaminated water). Implemented with an augmented
                  constant state.
  * "fill"/"flush": water replaced instantaneously by water at C_in (default 0);
                  the mass stored in the wall is retained. Removed water mass is
                  accounted for in the mass ledger.

All quantities are per unit pipe length. Units: lengths in cm, time in days,
D in cm^2/day (helper converts from cm^2/s), water concentration in the user's
unit (e.g. mg/L), polymer concentration in the same unit per volume of polymer,
K dimensionless (Cp/Cw at equilibrium).
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

import numpy as np
from scipy.linalg import expm

SECONDS_PER_DAY = 86400.0


def cm2s_to_cm2day(d_cm2_s: float) -> float:
    return d_cm2_s * SECONDS_PER_DAY


@dataclass(frozen=True)
class PipeGeometry:
    inner_radius_cm: float
    wall_thickness_cm: float

    def __post_init__(self):
        if not (self.inner_radius_cm > 0 and self.wall_thickness_cm > 0):
            raise ValueError("Pipe radius and wall thickness must be positive.")

    @property
    def outer_radius_cm(self) -> float:
        return self.inner_radius_cm + self.wall_thickness_cm


@dataclass(frozen=True)
class WallModel:
    geometry: PipeGeometry
    D_cm2_day: float
    K: float
    n_cells: int = 40
    k_loss_per_day: float = 0.0  # optional first-order loss of dissolved mass
    grid_stretch: float = 1.0  # >1 refines cells near the inner wall

    def __post_init__(self):
        if self.D_cm2_day <= 0 or self.K <= 0:
            raise ValueError("D and K must be positive.")
        if self.n_cells < 3:
            raise ValueError("Need at least 3 wall cells.")
        if self.k_loss_per_day < 0:
            raise ValueError("Loss rate cannot be negative.")


@dataclass
class _Discretisation:
    faces: np.ndarray
    centres: np.ndarray
    vol: np.ndarray  # cell volumes per unit length
    V_w: float
    A_stag: np.ndarray  # closed system generator, state [Cw, Cp...]
    A_exp: np.ndarray  # held-water generator, state [Cw, Cp..., Cexp]


def _discretise(m: WallModel) -> _Discretisation:
    g = m.geometry
    n = m.n_cells
    ri, ro = g.inner_radius_cm, g.outer_radius_cm
    s = np.linspace(0.0, 1.0, n + 1)
    if m.grid_stretch != 1.0:
        s = s ** m.grid_stretch
    faces = ri + (ro - ri) * s
    centres = 0.5 * (faces[:-1] + faces[1:])
    vol = np.pi * (faces[1:] ** 2 - faces[:-1] ** 2)
    V_w = np.pi * ri ** 2
    D = m.D_cm2_day

    N = n + 1
    A = np.zeros((N, N))
    for j in range(n - 1):
        rf = faces[j + 1]
        G = D * 2 * np.pi * rf / (centres[j + 1] - centres[j])
        a, b = 1 + j, 2 + j
        A[a, a] -= G / vol[j]
        A[a, b] += G / vol[j]
        A[b, b] -= G / vol[j + 1]
        A[b, a] += G / vol[j + 1]
    G0 = D * 2 * np.pi * ri / (centres[0] - ri)
    A[1, 0] += G0 * m.K / vol[0]
    A[1, 1] -= G0 / vol[0]
    A[0, 0] -= G0 * m.K / V_w
    A[0, 1] += G0 / V_w
    A[0, 0] -= m.k_loss_per_day

    Ae = np.zeros((N + 1, N + 1))
    Ae[1:N, 1:N] = A[1:N, 1:N]
    Ae[1, N] = G0 * m.K / vol[0]
    return _Discretisation(faces, centres, vol, V_w, A, Ae)


@lru_cache(maxsize=512)
def _disc_cached(m: WallModel) -> _Discretisation:
    return _discretise(m)


@lru_cache(maxsize=4096)
def _propagator(m: WallModel, kind: str, days: float) -> np.ndarray:
    d = _disc_cached(m)
    A = d.A_stag if kind == "stag" else d.A_exp
    return expm(A * days)


class PipeState:
    """Mutable simulation state with a mass ledger."""

    def __init__(self, model: WallModel, Cw: float = 0.0, Cp: np.ndarray | None = None):
        self.m = model
        self.d = _disc_cached(model)
        self.Cw = float(Cw)
        self.Cp = np.zeros(model.n_cells) if Cp is None else np.asarray(Cp, float).copy()
        self.mass_added = 0.0
        self.mass_removed = 0.0
        self.mass_lost = 0.0

    def water_mass(self) -> float:
        return self.Cw * self.d.V_w

    def wall_mass(self) -> float:
        return float(self.Cp @ self.d.vol)

    def total_mass(self) -> float:
        return self.water_mass() + self.wall_mass()

    def copy(self) -> "PipeState":
        s = PipeState(self.m, self.Cw, self.Cp)
        s.mass_added, s.mass_removed, s.mass_lost = self.mass_added, self.mass_removed, self.mass_lost
        return s

    def fill(self, C_in: float):
        if C_in < 0:
            raise ValueError("Concentration cannot be negative.")
        self.mass_removed += self.water_mass()
        self.Cw = float(C_in)
        self.mass_added += self.water_mass()

    def flush(self):
        self.fill(0.0)

    def stagnate(self, days: float):
        if days < 0:
            raise ValueError("Duration cannot be negative.")
        x = np.concatenate([[self.Cw], self.Cp])
        m0 = self.total_mass()
        x = _propagator(self.m, "stag", float(days)) @ x
        x = np.maximum(x, 0.0)
        self.Cw, self.Cp = float(x[0]), x[1:]
        self.mass_lost += m0 - self.total_mass()

    def stagnation_curve(self, times_days) -> np.ndarray:
        """Cw(t) during a closed stagnation starting now (state unchanged)."""
        x = np.concatenate([[self.Cw], self.Cp])
        return np.array([max((_propagator(self.m, "stag", float(t)) @ x)[0], 0.0) for t in times_days])

    def expose(self, C_exp: float, days: float):
        if C_exp < 0 or days < 0:
            raise ValueError("Exposure concentration and duration must be >= 0.")
        self.fill(C_exp)
        N = self.m.n_cells + 1
        x = np.concatenate([[C_exp], self.Cp, [C_exp]])
        wall0 = self.wall_mass()
        x = _propagator(self.m, "exp", float(days)) @ x
        self.Cp = np.maximum(x[1:N], 0.0)
        self.mass_added += self.wall_mass() - wall0


def equilibrium_Cw(state: PipeState) -> float:
    """Water concentration after infinite closed stagnation (no loss)."""
    return state.total_mass() / (state.d.V_w + state.m.K * state.d.vol.sum())


def simulate_history(model: WallModel, history: list[tuple]):
    """Run operations; return (sampled Cw array, final state).

    ("expose", C_exp, days) | ("fill", C_in) | ("flush",) | ("stagnate", days)
    | ("sample",) | ("sample_flush",)
    """
    s = PipeState(model)
    samples = []
    for op in history:
        kind = op[0]
        if kind == "expose":
            s.expose(op[1], op[2])
        elif kind == "fill":
            s.fill(op[1])
        elif kind == "flush":
            s.flush()
        elif kind == "stagnate":
            s.stagnate(op[1])
        elif kind == "sample":
            samples.append(s.Cw)
        elif kind == "sample_flush":
            samples.append(s.Cw)
            s.flush()
        else:
            raise ValueError(f"Unknown operation {kind!r}")
    return np.array(samples), s
