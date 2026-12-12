"""Radial diffusion + partitioning of a contaminant in a polymer pipe wall,
coupled to a well-mixed, stagnant water column.

Model (Haupert et al. 2023, ACS ES&T Water, doi:10.1021/acsestwater.3c00040):
    wall (r_a <= r <= r_b):  dCp/dt = D (1/r) d/dr ( r dCp/dr )
    inner wall:              Cp(r_a) = K * Cw          (local equilibrium, K = Cp/Cw)
    water (well mixed):      V dCw/dt = -(2 pi r_a) D dCp/dr|_{r_a} - k_loss V Cw
    outer wall:              outer_bc="sink"   -> Cp(r_b) = 0  (paper default:
                                                  benzene leaves at the outer surface)
                             outer_bc="noflux" -> dCp/dr = 0   (sealed outer wall)

Discretisation: conservative cell-centred finite volumes in the annulus
(optionally stretched toward the inner wall). Interface and outer boundary use
half-cell conductances. Between operations the semi-discrete system is linear
and time-invariant, so it is advanced EXACTLY in time with a matrix exponential
(no time-step stability limit). An accumulator state integrates mass leaving the
system (outer sink + first-order loss), so the mass ledger closes exactly.

Operations:
  expose_batch(C0, days) : fill with contaminated water at C0, then closed
                           contact (water depletes) -- the paper's soak.
  expose(C, days)        : water HELD at C (continuously renewed contaminated
                           supply). Field-scenario option; not used in the paper.
  fill(C) / flush()      : water replaced instantaneously; wall mass retained
                           (the paper's 'changeout').
  stagnate(days)         : closed contact between water and wall.

Units: lengths cm, time days, D in cm^2/day (cm2s_to_cm2day converts),
concentrations in any consistent unit (e.g. mg/L), polymer concentration per
volume of polymer. All quantities per unit pipe length.
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

import numpy as np
from scipy.linalg import expm

SECONDS_PER_DAY = 86400.0
INCH_CM = 2.54


def _finite_nonneg(x) -> bool:
    return bool(np.isfinite(x) and x >= 0)


def cm2s_to_cm2day(d_cm2_s: float) -> float:
    return d_cm2_s * SECONDS_PER_DAY


@dataclass(frozen=True)
class PipeGeometry:
    inner_radius_cm: float
    wall_thickness_cm: float

    def __post_init__(self):
        if not (np.isfinite(self.inner_radius_cm) and np.isfinite(self.wall_thickness_cm)
                and self.inner_radius_cm > 0 and self.wall_thickness_cm > 0):
            raise ValueError("Pipe radius and wall thickness must be positive.")

    @property
    def outer_radius_cm(self) -> float:
        return self.inner_radius_cm + self.wall_thickness_cm

    @property
    def wall_to_water_volume_ratio(self) -> float:
        ri, ro = self.inner_radius_cm, self.outer_radius_cm
        return (ro ** 2 - ri ** 2) / ri ** 2

    @classmethod
    def from_inner_diameter_dr(cls, inner_diameter_in: float, dr: float) -> "PipeGeometry":
        """Nominal inside-diameter-controlled pipe (SIDR): wall = ID / SIDR.

        Utility for user-entered nominal pipes only. Validation and benchmark use the MEASURED
        Haupert et al. (2023) SI Table S1 dimensions instead (nominal SIDR walls are thinner).
        """
        if inner_diameter_in <= 0 or dr <= 0:
            raise ValueError("Diameter and dimension ratio must be positive.")
        idc = inner_diameter_in * INCH_CM
        return cls(idc / 2, idc / dr)


@dataclass(frozen=True)
class WallModel:
    geometry: PipeGeometry
    D_cm2_day: float
    K: float
    n_cells: int = 40
    outer_bc: str = "sink"
    k_loss_per_day: float = 0.0
    grid_stretch: float = 1.0  # >1 refines cells near the inner wall

    def __post_init__(self):
        if not (np.isfinite(self.D_cm2_day) and np.isfinite(self.K) and self.D_cm2_day > 0 and self.K > 0):
            raise ValueError("D and K must be positive and finite.")
        if self.n_cells < 3:
            raise ValueError("Need at least 3 wall cells.")
        if not (np.isfinite(self.k_loss_per_day) and self.k_loss_per_day >= 0):
            raise ValueError("Loss rate cannot be negative.")
        if self.outer_bc not in ("sink", "noflux"):
            raise ValueError("outer_bc must be 'sink' or 'noflux'.")
        if not (np.isfinite(self.grid_stretch) and self.grid_stretch >= 1.0):
            raise ValueError("grid_stretch must be >= 1.")


@dataclass
class _Discretisation:
    faces: np.ndarray
    centres: np.ndarray
    vol: np.ndarray
    V_w: float
    A_stag: np.ndarray  # state [Cw, Cp(n), L]
    A_exp: np.ndarray  # state [Cw, Cp(n), Cexp, L]; L = cumulative removed mass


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

    W = np.zeros((n, n))
    for j in range(n - 1):
        G = D * 2 * np.pi * faces[j + 1] / (centres[j + 1] - centres[j])
        W[j, j] -= G / vol[j]
        W[j, j + 1] += G / vol[j]
        W[j + 1, j + 1] -= G / vol[j + 1]
        W[j + 1, j] += G / vol[j + 1]
    G0 = D * 2 * np.pi * ri / (centres[0] - ri)
    W[0, 0] -= G0 / vol[0]
    Gout = 0.0
    if m.outer_bc == "sink":
        Gout = D * 2 * np.pi * ro / (ro - centres[-1])
        W[n - 1, n - 1] -= Gout / vol[n - 1]

    A = np.zeros((n + 2, n + 2))
    A[1:n + 1, 1:n + 1] = W
    A[1, 0] = G0 * m.K / vol[0]
    A[0, 0] = -G0 * m.K / V_w - m.k_loss_per_day
    A[0, 1] = G0 / V_w
    A[n + 1, n] = Gout
    A[n + 1, 0] = m.k_loss_per_day * V_w

    Ae = np.zeros((n + 3, n + 3))
    Ae[1:n + 1, 1:n + 1] = W
    Ae[1, n + 1] = G0 * m.K / vol[0]
    Ae[n + 2, n] = Gout
    Ae[n + 2, n + 1] = m.k_loss_per_day * V_w
    return _Discretisation(faces, centres, vol, V_w, A, Ae)


@lru_cache(maxsize=512)
def _disc_cached(m: WallModel) -> _Discretisation:
    return _discretise(m)


@lru_cache(maxsize=8192)
def _propagator(m: WallModel, kind: str, days: float) -> np.ndarray:
    d = _disc_cached(m)
    return expm((d.A_stag if kind == "stag" else d.A_exp) * days)


class PipeState:
    """Mutable simulation state with an exact mass ledger.

    Invariant: mass_added - mass_removed - mass_lost == total_mass()
    """

    def __init__(self, model: WallModel, Cw: float = 0.0, Cp=None):
        self.m = model
        self.d = _disc_cached(model)
        Cp = np.zeros(model.n_cells) if Cp is None else np.asarray(Cp, float).copy()
        if Cp.shape != (model.n_cells,) or not (_finite_nonneg(Cw) and np.all(np.isfinite(Cp)) and np.all(Cp >= 0)):
            raise ValueError("Initial state must be finite, non-negative and match n_cells.")
        self.Cw = float(Cw)
        self.Cp = Cp
        self.mass_added = self.total_mass()  # initial inventory counts as added
        self.mass_removed = 0.0
        self.mass_lost = 0.0

    def water_mass(self) -> float:
        return self.Cw * self.d.V_w

    def wall_mass(self) -> float:
        return float(self.Cp @ self.d.vol)

    def total_mass(self) -> float:
        return self.water_mass() + self.wall_mass()

    def ledger_error(self) -> float:
        return self.mass_added - self.mass_removed - self.mass_lost - self.total_mass()

    def copy(self) -> "PipeState":
        s = PipeState(self.m, self.Cw, self.Cp)
        s.mass_added, s.mass_removed, s.mass_lost = self.mass_added, self.mass_removed, self.mass_lost
        return s

    def fill(self, C_in: float):
        if not _finite_nonneg(C_in):
            raise ValueError("Concentration cannot be negative.")
        self.mass_removed += self.water_mass()
        self.Cw = float(C_in)
        self.mass_added += self.water_mass()

    def flush(self):
        self.fill(0.0)

    def stagnate(self, days: float):
        if not _finite_nonneg(days):
            raise ValueError("Duration cannot be negative.")
        x = np.concatenate([[self.Cw], self.Cp, [0.0]])
        x = _propagator(self.m, "stag", float(days)) @ x
        self.Cw = max(float(x[0]), 0.0)
        self.Cp = np.maximum(x[1:-1], 0.0)
        self.mass_lost += float(x[-1])

    def stagnation_curve(self, times_days) -> np.ndarray:
        """Cw(t) for a closed stagnation starting now (state unchanged)."""
        x = np.concatenate([[self.Cw], self.Cp, [0.0]])
        return np.array([max((_propagator(self.m, "stag", float(t)) @ x)[0], 0.0) for t in times_days])

    def expose_batch(self, C0: float, days: float):
        self.fill(C0)
        self.stagnate(days)

    def expose(self, C_exp: float, days: float):
        """Hold water at C_exp for `days` (renewed contaminated supply)."""
        if not (_finite_nonneg(C_exp) and _finite_nonneg(days)):
            raise ValueError("Exposure concentration and duration must be >= 0.")
        self.fill(C_exp)
        n = self.m.n_cells
        x = np.concatenate([[C_exp], self.Cp, [C_exp, 0.0]])
        wall0 = self.wall_mass()
        x = _propagator(self.m, "exp", float(days)) @ x
        self.Cp = np.maximum(x[1:n + 1], 0.0)
        lost = float(x[-1])
        self.mass_lost += lost
        self.mass_added += self.wall_mass() - wall0 + lost


def equilibrium_Cw(state: PipeState) -> float:
    """Closed-system equilibrium water concentration (valid for outer_bc='noflux', no loss)."""
    return state.total_mass() / (state.d.V_w + state.m.K * state.d.vol.sum())


def simulate_history(model: WallModel, history: list[tuple]):
    """Run operations; return (sampled Cw array, final state).

    ("expose_batch", C0, days) | ("expose", C, days) | ("fill", C) | ("flush",)
    | ("stagnate", days) | ("sample",) | ("sample_flush",)
    """
    s = PipeState(model)
    samples = []
    for op in history:
        kind = op[0]
        if kind == "expose_batch":
            s.expose_batch(op[1], op[2])
        elif kind == "expose":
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


def extraction_history(C0: float, soak_days: float, extract_days, mode: str = "batch") -> list[tuple]:
    """Paper protocol: soak, sample soak water at day 0, then changeouts.

    extract_days: strictly increasing days since end of soak, starting at 0
    (day 0 = the soak water itself). Between samples the pipe holds clean water.
    """
    days = list(extract_days)
    if not days or days[0] != 0:
        raise ValueError("extract_days must start at day 0 (soak water sample).")
    if any(b <= a for a, b in zip(days, days[1:])):
        raise ValueError("extract_days must be strictly increasing.")
    ops: list[tuple] = [("expose_batch" if mode == "batch" else "expose", C0, soak_days)]
    if mode != "batch":
        ops.append(("fill", C0))
    ops.append(("sample_flush",))
    for a, b in zip(days, days[1:]):
        ops += [("stagnate", b - a), ("sample_flush",)]
    return ops
