"""Ensemble inference over unknown contamination histories.

A *scenario* is a full contamination history for one pipe:
    exposure concentration C_exp, exposure duration T_exp,
    wall diffusion coefficient D, partition coefficient K.
The investigation clock t=0 is the first flush after the exposure ended.

Key computational trick: for fixed (D, K, T_exp, geometry) every predicted
water concentration is LINEAR in C_exp. We therefore solve the PDE once per
"physics draw" at unit concentration and scale over a log-spaced concentration
grid. N_phys physics draws x N_conc levels = scenarios.

Measurement models
------------------
field ("stagnation test", the post-wildfire protocol):
    The service line is in normal (flowing) use from t=0 until t_start:
    water is continuously replaced, approximated as wall in contact with clean
    water (expose(0)). A test = flush at t_start, stagnate tau days, collect
    the first draw. Tests are treated as independent perturbations of the
    flowing baseline (a stagnation interval *reduces* wall depletion slightly
    relative to flow; see tests for the bound on this approximation).
lab_chain (Haupert et al. 2023 protocol):
    day 0 = soak water, then exact chained changeouts at listed days.

Likelihood
----------
log(y_obs) = log(y_pred) + e, e ~ N(0, sigma^2)   (multiplicative lab+model error)
Non-detects (y < DL) enter as censored: P = Phi((log DL - log y_pred)/sigma).
A non-detect is never treated as zero.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from scipy.special import log_ndtr
from scipy.stats import chi2, qmc

from src.physics.pipe_wall import PipeGeometry, PipeState, WallModel, cm2s_to_cm2day

PRED_FLOOR = 1e-12  # concentrations below this treated as 1e-12 (log-safe)


@dataclass
class Prior:
    """Bounds of the scenario prior.

    D: log-uniform, default spans the Haupert et al. (2023) sensitivity bracket
       (0.33e-9 .. 4.29e-9 cm^2/s), widened.
    K: uniform over the Table-1 range of batch partition coefficients (~21-27).
    T_exp: log-uniform exposure duration, days.
    C_exp: log-uniform exposure concentration (user units, e.g. ug/L).
    """
    D_cm2_s: tuple = (0.2e-9, 6.0e-9)
    K: tuple = (21.0, 27.0)
    T_exp_days: tuple = (1.0, 60.0)
    C_exp: tuple = (10.0, 1.0e5)
    exposure_mode: str = "held"  # "held" (field) or "batch" (lab soak)

    def validate(self):
        for name in ("D_cm2_s", "K", "T_exp_days", "C_exp"):
            lo, hi = getattr(self, name)
            if not (np.isfinite(lo) and np.isfinite(hi) and 0 < lo <= hi):
                raise ValueError(f"Prior bounds for {name} must satisfy 0 < low <= high.")
        if self.exposure_mode not in ("held", "batch"):
            raise ValueError("exposure_mode must be 'held' or 'batch'.")


@dataclass(frozen=True)
class StagnationTest:
    t_start: float  # days since first flush when the test's own flush happens
    tau: float  # stagnation duration before the first draw, days
    label: str = ""

    def __post_init__(self):
        if not (np.isfinite(self.t_start) and self.t_start >= 0):
            raise ValueError("Test start time must be >= 0 days.")
        if not (np.isfinite(self.tau) and self.tau > 0):
            raise ValueError("Stagnation duration must be > 0 days.")

    @property
    def t_sample(self) -> float:
        return self.t_start + self.tau


def _flow_states(m: WallModel, x0: np.ndarray, times) -> dict:
    """Wall state under flowing clean water (held Cw=0) at the given times."""
    out = {}
    s = PipeState(m, 0.0, x0)
    t_prev = 0.0
    for t in sorted(set(float(t) for t in times)):
        if t > t_prev:
            s.expose(0.0, t - t_prev)
            t_prev = t
        out[t] = s.Cp.copy()
    return out


def predict_field_tests(m: WallModel, T_exp: float, tests, exposure_mode: str = "held") -> np.ndarray:
    """Predicted first-draw concentration for each test, per unit C_exp."""
    s = PipeState(m)
    if exposure_mode == "held":
        s.expose(1.0, T_exp)
    else:
        s.expose_batch(1.0, T_exp)
    states = _flow_states(m, s.Cp, [t.t_start for t in tests])
    out = np.empty(len(tests))
    for i, t in enumerate(tests):
        st = PipeState(m, 0.0, states[float(t.t_start)])
        st.stagnate(t.tau)
        out[i] = st.Cw
    return out


def predict_lab_chain(m: WallModel, T_exp: float, days) -> np.ndarray:
    from src.physics.pipe_wall import extraction_history, simulate_history
    y, _ = simulate_history(m, extraction_history(1.0, T_exp, days, mode="batch"))
    return y


@dataclass
class Ensemble:
    """Scenario ensemble: physics draws x concentration levels."""
    phys: np.ndarray  # (P, 3): D_cm2_s, K, T_exp_days
    conc: np.ndarray  # (C,) exposure concentrations
    unit_pred: np.ndarray  # (P, J) per-unit-concentration predictions
    specs: list
    geometry: PipeGeometry
    prior: Prior
    log_w: np.ndarray = field(default=None)  # (P, C) log weights

    @property
    def n_scenarios(self) -> int:
        return self.phys.shape[0] * self.conc.size

    def pred(self, j) -> np.ndarray:
        """Predictions (P, C) for one spec index, or (P, C, J) for an index array."""
        u = self.unit_pred[:, j]
        if np.ndim(j) == 0:
            return u[:, None] * self.conc[None, :]
        return u[:, None, :] * self.conc[None, :, None]

    def weights(self) -> np.ndarray:
        lw = self.log_w - self.log_w.max()
        w = np.exp(lw)
        return w / w.sum()

    def scenario_table(self, top: int = 20) -> list[dict]:
        w = self.weights()
        idx = np.argsort(w.ravel())[::-1][:top]
        rows = []
        for k in idx:
            p, c = np.unravel_index(k, w.shape)
            rows.append(dict(weight=float(w[p, c]), D_cm2_s=float(self.phys[p, 0]), K=float(self.phys[p, 1]),
                             T_exp_days=float(self.phys[p, 2]), C_exp=float(self.conc[c]), p=int(p), c=int(c)))
        return rows


def build_ensemble(geometry: PipeGeometry, specs, prior: Prior | None = None, n_phys: int = 300,
                   n_conc: int = 60, seed: int = 0, mode: str = "field", n_cells: int = 30,
                   outer_bc: str = "sink") -> Ensemble:
    """Latin-hypercube physics draws x log-spaced concentration grid."""
    prior = prior or Prior()
    prior.validate()
    if n_phys < 2 or n_conc < 2:
        raise ValueError("Need at least 2 physics draws and 2 concentration levels.")
    if len(specs) == 0:
        raise ValueError("Need at least one measurement specification.")
    lhs = qmc.LatinHypercube(d=3, seed=seed).random(n_phys)
    lD, hD = np.log(prior.D_cm2_s)
    lT, hT = np.log(prior.T_exp_days)
    D = np.exp(lD + lhs[:, 0] * (hD - lD))
    K = prior.K[0] + lhs[:, 1] * (prior.K[1] - prior.K[0])
    T = np.exp(lT + lhs[:, 2] * (hT - lT))
    phys = np.column_stack([D, K, T])
    conc = np.exp(np.linspace(np.log(prior.C_exp[0]), np.log(prior.C_exp[1]), n_conc))
    unit = np.empty((n_phys, len(specs)))
    for i in range(n_phys):
        m = WallModel(geometry, cm2s_to_cm2day(D[i]), K[i], n_cells=n_cells, grid_stretch=1.5, outer_bc=outer_bc)
        if mode == "field":
            unit[i] = predict_field_tests(m, T[i], specs, prior.exposure_mode)
        elif mode == "lab_chain":
            unit[i] = predict_lab_chain(m, T[i], specs)
        else:
            raise ValueError("mode must be 'field' or 'lab_chain'.")
    ens = Ensemble(phys, conc, unit, list(specs), geometry, prior)
    ens.log_w = np.zeros((n_phys, n_conc))
    return ens


def obs_loglik(pred: np.ndarray, value, dl: float, sigma: float) -> np.ndarray:
    """Log-likelihood of one observation (value None = non-detect below dl)."""
    lp = np.log(np.maximum(pred, PRED_FLOOR))
    if value is None:
        return log_ndtr((np.log(dl) - lp) / sigma)
    z = (np.log(value) - lp) / sigma
    return -0.5 * z ** 2 - np.log(sigma * np.sqrt(2 * np.pi)) - np.log(value)


def normalise_obs(obs):
    """Validate (j, value, dl) tuples; values below DL become censored."""
    out = []
    for j, v, dl in obs:
        if not (np.isfinite(dl) and dl > 0):
            raise ValueError("Detection limit must be positive.")
        if v is not None:
            if not np.isfinite(v) or v < 0:
                raise ValueError("Measured value must be finite and non-negative.")
            if v < dl:
                v = None
        out.append((int(j), v, float(dl)))
    return out


@dataclass
class FitDiagnostics:
    n_obs: int
    ess: float
    best_chi2: float
    chi2_threshold: float
    mismatch: bool
    edge_mass: float
    warnings: list


def update(ens: Ensemble, obs, sigma: float) -> FitDiagnostics:
    """Set ensemble weights from observations [(spec_index, value|None, DL)]."""
    if not (np.isfinite(sigma) and sigma > 0):
        raise ValueError("sigma must be positive.")
    obs = normalise_obs(obs)
    lw = np.zeros((ens.phys.shape[0], ens.conc.size))
    chi = np.zeros_like(lw)
    for j, v, dl in obs:
        p = ens.pred(j)
        lw += obs_loglik(p, v, dl, sigma)
        lp = np.log(np.maximum(p, PRED_FLOOR))
        if v is not None:
            chi += ((np.log(v) - lp) / sigma) ** 2
        else:
            z = (lp - np.log(dl)) / sigma
            chi += np.where(z > 0, z ** 2, 0.0)
    ens.log_w = lw
    w = ens.weights()
    ess = float(1.0 / np.sum(w ** 2))
    best = float(chi.min()) if obs else 0.0
    thr = float(chi2.ppf(0.999, max(len(obs), 1)))
    warns = []
    mismatch = bool(obs) and best > thr
    if mismatch:
        warns.append(f"MODEL MISMATCH: no modelled history reproduces the observations (best chi-square "
                     f"{best:.1f} > 99.9% threshold {thr:.1f}). Predictions are not reliable.")
    cm = w.sum(axis=0)
    edge = float(cm[:2].sum() + cm[-2:].sum())
    if obs and edge > 0.2:
        warns.append("Posterior weight piles up at the edge of the exposure-concentration range; "
                     "the true history may lie outside the modelled range.")
    if obs and ess < 20:
        warns.append(f"Only ~{ess:.0f} effective scenarios remain; results are coarse.")
    return FitDiagnostics(len(obs), ess, best, thr, mismatch, edge, warns)


def weighted_quantiles(values: np.ndarray, weights: np.ndarray, qs) -> np.ndarray:
    v = np.asarray(values).ravel(); w = np.asarray(weights).ravel()
    o = np.argsort(v)
    cw = np.cumsum(w[o]) - 0.5 * w[o]
    cw /= w.sum()
    return np.interp(qs, cw, v[o])


def predictive_summary(ens: Ensemble, j: int, qs=(0.05, 0.5, 0.95), threshold: float | None = None) -> dict:
    w = ens.weights()
    p = ens.pred(j)
    q = weighted_quantiles(p, w, qs)
    out = {"quantiles": {float(a): float(b) for a, b in zip(qs, q)}, "mean": float((w * p).sum())}
    if threshold is not None:
        out["p_exceed"] = float(w[p > threshold].sum())
    return out


def parameter_marginals(ens: Ensemble) -> dict:
    w = ens.weights()
    wp, wc = w.sum(axis=1), w.sum(axis=0)
    q = lambda v, ww: [float(x) for x in weighted_quantiles(v, ww, (0.05, 0.5, 0.95))]
    return {"D_cm2_s": q(ens.phys[:, 0], wp), "K": q(ens.phys[:, 1], wp),
            "T_exp_days": q(ens.phys[:, 2], wp), "C_exp": q(ens.conc, wc)}


def resample_particles(ens: Ensemble, n: int, seed: int = 0):
    """Systematic resampling to n (p, c) index pairs."""
    w = ens.weights().ravel()
    rng = np.random.default_rng(seed)
    u = (rng.random() + np.arange(n)) / n
    idx = np.minimum(np.searchsorted(np.cumsum(w), u), w.size - 1)
    return np.unravel_index(idx, ens.log_w.shape)
