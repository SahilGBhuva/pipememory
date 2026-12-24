"""Ensemble inference over unknown contamination histories.

A *scenario* is a full contamination history for one pipe:
    exposure concentration C_exp, exposure duration T_exp,
    wall diffusion coefficient D, partition coefficient K.
The investigation clock t = 0 is the first flush after the exposure ended.

Forward model (exact, schedule-aware)
-------------------------------------
Between flushes the line is STAGNANT (the condition the Haupert et al. model
was validated for; typical of lines to burned or vacated structures under a
do-not-use advisory). A stagnation test = flush at t_start, stagnate tau days,
collect the first draw (small volume: does not change the state). Every flush
removes the dissolved mass, so each test changes the predictions of all later
tests: predictions are computed for the WHOLE executed schedule.

Speed: for each physics draw the stagnation generator A satisfies
M A = S with S symmetric, M = diag(K V_w, cell volumes). The generalized
eigenproblem S w = lambda M w gives exp(A t) = W diag(e^{lambda t}) W^T M,
so any schedule costs a few vectorised mat-vecs per draw (no expm per test).

Key trick: predictions are LINEAR in the exposure concentration, so physics is
solved at unit concentration and scaled over a log concentration grid:
N_phys draws x N_conc levels = scenarios.

Likelihood
----------
log(y_obs) = log(y_pred) + e, e ~ N(0, sigma^2)  (multiplicative lab + model error)
Non-detects (y < DL) are censored: P = Phi((log DL - log y_pred)/sigma).
A non-detect is never treated as zero.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from scipy.linalg import eigh
from scipy.special import log_ndtr
from scipy.stats import chi2, qmc, t as student_t

from src.physics.pipe_wall import PipeGeometry, PipeState, WallModel, _disc_cached, cm2s_to_cm2day

PRED_FLOOR = 1e-12
# Floor on the log-scale error SD. The Haupert et al. (2023) Fig1 measured-vs-model log residual SD is 0.142:
# model-structure + lab error that no single lab replicate's precision removes. Below it, a finite ensemble
# becomes over-confident (adversarial probe: 90% intervals covered 0.65 at sigma = 0.05).
SIGMA_FLOOR = 0.142
SOAK = "soak"  # sentinel: sample of the exposure water itself, before the t=0 flush (lab protocol)


@dataclass
class Prior:
    """Bounds of the scenario prior.

    D: log-uniform; default spans the Haupert et al. (2023) sensitivity bracket
       (0.33e-9 .. 4.29e-9 cm^2/s), widened.
    K: uniform over the Table-1 range of batch partition coefficients (~21-27).
    T_exp: log-uniform exposure duration, days.
    C_exp: log-uniform exposure concentration (user units, e.g. ug/L). The default floor of 0.01 lets
       the ensemble explain clean-pipe non-detects (a floor of 10 reported the commonest field outcome,
       all non-detects at DL 0.5, as MODEL MISMATCH).
    """
    D_cm2_s: tuple = (0.2e-9, 6.0e-9)
    K: tuple = (21.0, 27.0)
    T_exp_days: tuple = (1.0, 60.0)
    C_exp: tuple = (0.01, 1.0e5)
    exposure_mode: str = "held"  # "held" (renewed contaminated supply) or "batch" (lab soak)

    def validate(self):
        for name in ("D_cm2_s", "K", "T_exp_days", "C_exp"):
            lo, hi = getattr(self, name)
            if not (np.isfinite(lo) and np.isfinite(hi) and 0 < lo <= hi):
                raise ValueError(f"Prior bounds for {name} must satisfy 0 < low <= high.")
        if self.exposure_mode not in ("held", "batch"):
            raise ValueError("exposure_mode must be 'held' or 'batch'.")


@dataclass(frozen=True)
class StagnationTest:
    t_start: float  # days since first flush: this test's own flush
    tau: float  # stagnation before the first draw, days
    label: str = field(default="", compare=False)

    def __post_init__(self):
        if not (np.isfinite(self.t_start) and self.t_start >= 0):
            raise ValueError("Test start time must be >= 0 days.")
        if not (np.isfinite(self.tau) and self.tau > 0):
            raise ValueError("Stagnation duration must be > 0 days.")

    @property
    def t_sample(self) -> float:
        return self.t_start + self.tau


def check_schedule(tests) -> list:
    """Sort tests by start time and reject overlapping stagnation windows."""
    ts = sorted(tests, key=lambda t: (t.t_start, t.tau))
    for a, b in zip(ts, ts[1:]):
        if b.t_start < a.t_sample - 1e-9:
            raise ValueError(f"Tests overlap: {a} and {b}. One pipe cannot run overlapping stagnation tests.")
    return ts


def lab_chain_tests(days) -> list:
    """Lab protocol (Haupert et al.): changeout at each listed day; returns the tests
    whose first draws are the samples at days[1:] (days[0] must be 0 = soak sample)."""
    days = [float(d) for d in days]
    if not days or days[0] != 0 or any(b <= a for a, b in zip(days, days[1:])):
        raise ValueError("days must start at 0 and be strictly increasing.")
    return [StagnationTest(a, b - a) for a, b in zip(days, days[1:])]


@dataclass
class Ensemble:
    """Scenario ensemble: physics draws x concentration levels, exact schedule forward model."""
    phys: np.ndarray  # (P, 3): D_cm2_s, K, T_exp_days
    conc: np.ndarray  # (C,)
    geometry: PipeGeometry
    prior: Prior
    lam: np.ndarray  # (P, n) generalized eigenvalues (<= 0)
    W: np.ndarray  # (P, n, n) eigenvectors, W^T M W = I
    W0: np.ndarray  # (P, n) first row of W (water component)
    c0: np.ndarray  # (P, n) column 0 of W^T M (removing water mass in eigen-coordinates)
    z0: np.ndarray  # (P, n) eigen-coordinates of the state right after the t=0 flush
    soak_unit: np.ndarray  # (P,) water concentration at the end of exposure (per unit C_exp)
    log_w: np.ndarray = None  # (P, C)
    observations: list = field(default_factory=list)
    struct: np.ndarray = None      # (P,) index into struct_names (structural-uncertainty ensembles only)
    struct_names: list = None
    flow: np.ndarray = None        # (P,) bool: line in normal (flowing) use between tests instead of stagnant
    Mv: np.ndarray = None          # (P, n) mass-matrix diagonal (needed for flowing gaps)
    lamF: np.ndarray = None        # (P, n-1) wall-only eigenvalues with water held at 0 (flowing clean water)
    WF: np.ndarray = None          # (P, n-1, n-1) wall-only eigenvectors, WF^T diag(vol) WF = I
    wall_factor: np.ndarray = None  # (P,) wall thickness relative to the nominal geometry (1.0 when fixed)
    wall_factor_range: tuple | None = None  # (low, high) when every draw varies the wall over one continuous range
    flow_frac: np.ndarray = None   # (P,) float in [0, 1]: starting flowing fraction of each gap (optional)
    flow_order: str = "first"      # "first" / "last": flowing part at gap start / end (for flow_frac)
    flow_slope: np.ndarray = None  # (P,) change in flowing fraction per positive gap (optional steady ramp)
    flow_order_last: np.ndarray = None  # (P,) bool per-draw order override for structural mixtures (optional)
    log_prior_phys: np.ndarray = None   # (P,) optional log prior weight per physics draw (structural prior weights)

    @property
    def n_phys(self) -> int:
        return self.phys.shape[0]

    @property
    def n_scenarios(self) -> int:
        return self.n_phys * self.conc.size

    def unit_predict(self, schedule, draws=None) -> np.ndarray:
        """Per-unit-concentration first-draw values (P', len(schedule)) for an executed schedule.

        `schedule` may include SOAK (returns the exposure-water value).
        Output columns follow the input order.
        """
        sel = slice(None) if draws is None else draws
        lam, W0, c0 = self.lam[sel], self.W0[sel], self.c0[sel]
        z = self.z0[sel].copy()
        tests = [t for t in schedule if t is not SOAK and t != SOAK]
        order = check_schedule(tests)
        out = {}
        t = 0.0
        fl = None if self.flow is None else np.asarray(self.flow[sel], bool)
        if fl is not None and not fl.any():
            fl = None
        ff = None if self.flow_frac is None else np.asarray(self.flow_frac[sel], float)
        fs = None if self.flow_slope is None else np.asarray(self.flow_slope[sel], float)
        ol_arr = None if self.flow_order_last is None else np.asarray(self.flow_order_last[sel], bool)
        if ol_arr is not None:
            if ol_arr.all() or not ol_arr.any():
                ol_scalar, ol_arr = bool(ol_arr.all()), None
            else:
                ol_scalar = None
        else:
            ol_scalar = (self.flow_order == "last")
        gap_i = 0
        for x in order:
            if x.t_start > t:
                dt = x.t_start - t
                if ff is not None:  # fractional flowing use: part of the gap flowing (water at 0), rest stagnant
                    fg = ff if fs is None else np.clip(ff + fs * gap_i, 0.0, 1.0)
                    if ol_arr is None:
                        pos = fg > 0
                        f_idx = np.flatnonzero(pos) if draws is None else np.asarray(draws)[pos]
                        f_dt = dt * fg[pos]
                        if ol_scalar:  # stagnant first, then flowing at the end of the gap
                            z = z * np.exp(lam * (dt * (1.0 - fg))[:, None])
                            if pos.any():
                                z[pos] = self._flow_gap(f_idx, z[pos], f_dt)
                        else:  # flowing first, then stagnant for the rest of the gap
                            if pos.any():
                                z[pos] = self._flow_gap(f_idx, z[pos], f_dt)
                            z = z * np.exp(lam * (dt * (1.0 - fg))[:, None])
                    else:  # structural mixture with different flowing-part order per member
                        idx_all = np.arange(z.shape[0]) if draws is None else np.asarray(draws)
                        znew = np.empty_like(z)
                        for mask, is_last in ((ol_arr, True), (~ol_arr, False)):
                            if not mask.any():
                                continue
                            fsub, idxs = fg[mask], idx_all[mask]
                            pos = fsub > 0
                            zsub = z[mask]
                            if is_last:
                                zsub = zsub * np.exp(lam[mask] * (dt * (1.0 - fsub))[:, None])
                                if pos.any():
                                    zsub[pos] = self._flow_gap(idxs[pos], zsub[pos], dt * fsub[pos])
                            else:
                                if pos.any():
                                    zsub[pos] = self._flow_gap(idxs[pos], zsub[pos], dt * fsub[pos])
                                zsub = zsub * np.exp(lam[mask] * (dt * (1.0 - fsub))[:, None])
                            znew[mask] = zsub
                        z = znew
                    gap_i += 1
                else:
                    zf = None
                    if fl is not None:  # flowing draws: wall diffuses with the water held at 0
                        idx = np.flatnonzero(fl) if draws is None else np.asarray(draws)[fl]
                        zf = self._flow_gap(idx, z[fl], dt)
                    z = z * np.exp(lam * dt)
                    if zf is not None:
                        z[fl] = zf
            z = z - c0 * np.einsum("pn,pn->p", W0, z)[:, None]  # flush: water -> 0
            z = z * np.exp(lam * x.tau)
            out[x] = np.maximum(np.einsum("pn,pn->p", W0, z), 0.0)
            t = x.t_sample
        cols = []
        for s in schedule:
            cols.append(self.soak_unit[sel] if (s is SOAK or s == SOAK) else out[s])
        return np.column_stack(cols) if cols else np.zeros((lam.shape[0], 0))

    def _flow_gap(self, idx, z, dt):
        """Flowing clean water for dt days: inner water fixed at 0, wall diffuses out (structure 'flow')."""
        W, Mv, WF, lamF = self.W[idx], self.Mv[idx], self.WF[idx], self.lamF[idx]
        x = np.einsum("pij,pj->pi", W, z)               # physical state [Cw, Cp]
        xw = x[:, 1:]
        zf = np.einsum("pji,pj->pi", WF, Mv[:, 1:] * xw)  # wall eigen-coordinates
        dt = np.asarray(dt, dtype=float)
        dec = np.exp(lamF * dt) if dt.ndim == 0 else np.exp(lamF * dt[:, None])
        xw = np.einsum("pij,pj->pi", WF, zf * dec)
        x = np.concatenate([np.zeros((x.shape[0], 1)), xw], axis=1)
        return np.einsum("pji,pj->pi", W, Mv * x)        # back to stagnation eigen-coordinates

    def _flow_params(self, sel, draws):
        fl = None if self.flow is None else np.asarray(self.flow[sel], bool)
        if fl is not None and not fl.any():
            fl = None
        ff = None if self.flow_frac is None else np.asarray(self.flow_frac[sel], float)
        fs = None if self.flow_slope is None else np.asarray(self.flow_slope[sel], float)
        ol_arr = None if self.flow_order_last is None else np.asarray(self.flow_order_last[sel], bool)
        if ol_arr is not None:
            if ol_arr.all() or not ol_arr.any():
                ol_scalar, ol_arr = bool(ol_arr.all()), None
            else:
                ol_scalar = None
        else:
            ol_scalar = (self.flow_order == "last")
        return fl, ff, fs, ol_arr, ol_scalar

    def _propagate_tests(self, order, z, t, gap_i, lam, W0, c0, fl, ff, fs, ol_arr, ol_scalar, draws):
        """Advance eigen-coordinate state through ordered tests; same arithmetic as unit_predict."""
        out = {}
        exp_cache = {}

        def exp_lam(span):
            arr = exp_cache.get(span)
            if arr is None:
                arr = np.exp(lam * span)
                if len(exp_cache) < 32:
                    exp_cache[span] = arr
            return arr

        for x in order:
            if x.t_start > t:
                dt = x.t_start - t
                if ff is not None:
                    fg = ff if fs is None else np.clip(ff + fs * gap_i, 0.0, 1.0)
                    if ol_arr is None:
                        pos = fg > 0
                        f_idx = np.flatnonzero(pos) if draws is None else np.asarray(draws)[pos]
                        f_dt = dt * fg[pos]
                        if ol_scalar:
                            z = z * np.exp(lam * (dt * (1.0 - fg))[:, None])
                            if pos.any():
                                z[pos] = self._flow_gap(f_idx, z[pos], f_dt)
                        else:
                            if pos.any():
                                z[pos] = self._flow_gap(f_idx, z[pos], f_dt)
                            z = z * np.exp(lam * (dt * (1.0 - fg))[:, None])
                    else:
                        idx_all = np.arange(z.shape[0]) if draws is None else np.asarray(draws)
                        znew = np.empty_like(z)
                        for mask, is_last in ((ol_arr, True), (~ol_arr, False)):
                            if not mask.any():
                                continue
                            fsub, idxs = fg[mask], idx_all[mask]
                            pos = fsub > 0
                            zsub = z[mask]
                            if is_last:
                                zsub = zsub * np.exp(lam[mask] * (dt * (1.0 - fsub))[:, None])
                                if pos.any():
                                    zsub[pos] = self._flow_gap(idxs[pos], zsub[pos], dt * fsub[pos])
                            else:
                                if pos.any():
                                    zsub[pos] = self._flow_gap(idxs[pos], zsub[pos], dt * fsub[pos])
                                zsub = zsub * np.exp(lam[mask] * (dt * (1.0 - fsub))[:, None])
                            znew[mask] = zsub
                        z = znew
                    gap_i += 1
                else:
                    zf = None
                    if fl is not None:
                        idx = np.flatnonzero(fl) if draws is None else np.asarray(draws)[fl]
                        zf = self._flow_gap(idx, z[fl], dt)
                    z *= exp_lam(dt)
                    if zf is not None:
                        z[fl] = zf
            z -= c0 * np.einsum("pn,pn->p", W0, z)[:, None]
            z *= exp_lam(x.tau)
            out[x] = np.maximum(np.einsum("pn,pn->p", W0, z), 0.0)
            t = x.t_sample
        return out, z, t, gap_i

    def state_after(self, schedule, draws=None):
        """Exact state (z, t, gap_i) after a prefix of tests, for repeated continuations."""
        sel = slice(None) if draws is None else draws
        lam, W0, c0 = self.lam[sel], self.W0[sel], self.c0[sel]
        z = self.z0[sel].copy()
        tests = [t for t in schedule if t is not SOAK and t != SOAK]
        order = check_schedule(tests)
        fl, ff, fs, ol_arr, ol_scalar = self._flow_params(sel, draws)
        _, z, t, gap_i = self._propagate_tests(order, z, 0.0, 0, lam, W0, c0, fl, ff, fs, ol_arr, ol_scalar, draws)
        return z, t, gap_i

    def unit_predict_and_state(self, schedule):
        """Unit predictions (P, len(schedule)) and the state after the schedule, in one pass.

        Same numbers as unit_predict(schedule) and state_after(schedule). Used for long
        Field records so the executed schedule is advanced once, not twice.
        """
        lam, W0, c0 = self.lam, self.W0, self.c0
        z = self.z0.copy()
        tests = [t for t in schedule if t is not SOAK and t != SOAK]
        order = check_schedule(tests)
        fl, ff, fs, ol_arr, ol_scalar = self._flow_params(slice(None), None)
        out, z, t, gap_i = self._propagate_tests(order, z, 0.0, 0, lam, W0, c0, fl, ff, fs, ol_arr, ol_scalar, None)
        cols = [self.soak_unit if (s is SOAK or s == SOAK) else out[s] for s in schedule]
        U = np.column_stack(cols) if cols else np.zeros((lam.shape[0], 0))
        return U, (z, t, gap_i)

    def unit_predict_from(self, schedule, state, draws=None) -> np.ndarray:
        """Like unit_predict, starting from a state returned by state_after for an earlier prefix."""
        sel = slice(None) if draws is None else draws
        lam, W0, c0 = self.lam[sel], self.W0[sel], self.c0[sel]
        z, t, gap_i = state
        z = z.copy()
        tests = [t0 for t0 in schedule if t0 is not SOAK and t0 != SOAK]
        order = check_schedule(tests)
        fl, ff, fs, ol_arr, ol_scalar = self._flow_params(sel, draws)
        out, z, t, gap_i = self._propagate_tests(order, z, t, gap_i, lam, W0, c0, fl, ff, fs, ol_arr, ol_scalar, draws)
        cols = []
        for s in schedule:
            cols.append(self.soak_unit[sel] if (s is SOAK or s == SOAK) else out[s])
        return np.column_stack(cols) if cols else np.zeros((lam.shape[0], 0))

    def predict(self, schedule) -> np.ndarray:
        """Predictions (P, C, len(schedule))."""
        u = self.unit_predict(schedule)
        return u[:, None, :] * self.conc[None, :, None]

    def weights(self) -> np.ndarray:
        lw = self.log_w if self.log_prior_phys is None else self.log_w + self.log_prior_phys[:, None]
        lw = lw - lw.max()
        w = np.exp(lw)
        return w / w.sum()

    def executed_tests(self) -> list:
        return [o[0] for o in self.observations if o[0] != SOAK]

    def scenario_table(self, top: int = 20) -> list[dict]:
        w = self.weights()
        idx = np.argsort(w.ravel())[::-1][:top]
        rows = []
        for k in idx:
            p, c = np.unravel_index(k, w.shape)
            rows.append(dict(weight=float(w[p, c]), D_cm2_s=float(self.phys[p, 0]), K=float(self.phys[p, 1]),
                             T_exp_days=float(self.phys[p, 2]), C_exp=float(self.conc[c]), p=int(p), c=int(c)))
        return rows


def _draw_operator(m: WallModel, T_exp: float, mode: str):
    d = _disc_cached(m)
    n1 = m.n_cells + 1
    A = d.A_stag[:n1, :n1]
    Mv = np.r_[m.K * d.V_w, d.vol]
    S = Mv[:, None] * A
    S = 0.5 * (S + S.T)
    lam, W = eigh(S, np.diag(Mv))
    s = PipeState(m)
    if mode == "held":
        s.expose(1.0, T_exp)
        soak = 1.0
    else:
        s.expose_batch(1.0, T_exp)
        soak = s.Cw
    x0 = np.r_[0.0, s.Cp]  # after the t=0 flush
    WtM = W.T * Mv[None, :]
    SF = S[1:, 1:]
    lamF, WF = eigh(SF, np.diag(Mv[1:]))
    return np.minimum(lam, 0.0), W, W[0].copy(), WtM[:, 0].copy(), WtM @ x0, soak, Mv, np.minimum(lamF, 0.0), WF


def build_ensemble(geometry: PipeGeometry, prior: Prior | None = None, n_phys: int = 300, n_conc: int = 90,
                   seed: int = 0, n_cells: int = 30, outer_bc: str = "sink", between: str = "stagnant",
                   wall_factor_range=None, flow_fraction_range=None, flow_order: str = "first",
                   flow_slope_range=None) -> Ensemble:
    """Latin-hypercube physics draws x log-spaced concentration grid.

    between: "stagnant" (default; the paper's validated condition: line stands between flushes) or "flow"
    (line in normal use between tests: inner water held at 0; OUTSIDE the paper's validated conditions).
    wall_factor_range: (low, high) wall thickness relative to the nominal geometry, log-uniform, drawn as a
    fourth Latin-hypercube dimension. None (default) keeps the nominal wall. A continuous wall parameter
    covers pipes thinner or thicker than any fixed structural member (limitation L17).
    flow_fraction_range: optional (low, high) with 0 <= low <= high <= 1. When given (and between stays
    "stagnant"), each physics draw gets a flowing fraction f of EVERY gap between tests, drawn uniform on the
    range as an extra Latin-hypercube dimension: the flowing part (water held at 0) comes first when
    flow_order="first" or last when flow_order="last", and the rest of the gap is stagnant. None (default)
    keeps every gap fully stagnant (or fully flowing with between="flow").
    flow_slope_range: optional (low, high) change in flowing fraction per positive gap (a steady ramp across
    successive gaps), drawn uniform as one more Latin-hypercube dimension. Requires flow_fraction_range. The
    fraction at gap i (starting at 0) is clip(start + slope * i, 0, 1); flow_order still sets where the flowing
    part sits inside each gap. None (default) keeps the fraction constant across gaps."""
    if between not in ("stagnant", "flow"):
        raise ValueError("between must be 'stagnant' or 'flow'.")
    if flow_order not in ("first", "last"):
        raise ValueError("flow_order must be 'first' or 'last'.")
    prior = prior or Prior()
    prior.validate()
    if n_phys < 2 or n_conc < 2:
        raise ValueError("Need at least 2 physics draws and 2 concentration levels.")
    if wall_factor_range is not None:
        lo_w, hi_w = wall_factor_range
        if not (np.isfinite(lo_w) and np.isfinite(hi_w) and 0 < lo_w <= hi_w):
            raise ValueError("wall_factor_range must satisfy 0 < low <= high.")
    if flow_fraction_range is not None:
        if between == "flow":
            raise ValueError("flow_fraction_range cannot be combined with between='flow'.")
        lo_f, hi_f = flow_fraction_range
        if not (np.isfinite(lo_f) and np.isfinite(hi_f) and 0 <= lo_f <= hi_f <= 1):
            raise ValueError("flow_fraction_range must satisfy 0 <= low <= high <= 1.")
    if flow_slope_range is not None:
        if flow_fraction_range is None:
            raise ValueError("flow_slope_range requires flow_fraction_range.")
        lo_s, hi_s = flow_slope_range
        if not (np.isfinite(lo_s) and np.isfinite(hi_s) and lo_s <= hi_s):
            raise ValueError("flow_slope_range must satisfy low <= high.")
    d_lhs = (3 + (1 if wall_factor_range else 0) + (1 if flow_fraction_range is not None else 0)
             + (1 if flow_slope_range is not None else 0))
    lhs = qmc.LatinHypercube(d=d_lhs, seed=seed).random(n_phys)
    lD, hD = np.log(prior.D_cm2_s)
    lT, hT = np.log(prior.T_exp_days)
    D = np.exp(lD + lhs[:, 0] * (hD - lD))
    K = prior.K[0] + lhs[:, 1] * (prior.K[1] - prior.K[0])
    T = np.exp(lT + lhs[:, 2] * (hT - lT))
    col = 3
    if wall_factor_range:
        wf = np.exp(np.log(lo_w) + lhs[:, col] * (np.log(hi_w) - np.log(lo_w)))
        col += 1
    else:
        wf = np.ones(n_phys)
    ff = fs = None
    if flow_fraction_range is not None:
        ff = lo_f + lhs[:, col] * (hi_f - lo_f)
        col += 1
        if flow_slope_range is not None:
            fs = lo_s + lhs[:, col] * (hi_s - lo_s)
            col += 1
    conc = np.exp(np.linspace(np.log(prior.C_exp[0]), np.log(prior.C_exp[1]), n_conc))
    ops = [_draw_operator(WallModel(PipeGeometry(geometry.inner_radius_cm, geometry.wall_thickness_cm * wf[i]),
                                    cm2s_to_cm2day(D[i]), K[i], n_cells=n_cells, grid_stretch=1.5,
                                    outer_bc=outer_bc), T[i], prior.exposure_mode) for i in range(n_phys)]
    lam, W, W0, c0, z0, soak, Mv, lamF, WF = (np.array(x) for x in zip(*ops))
    ens = Ensemble(np.column_stack([D, K, T]), conc, geometry, prior, lam, W, W0, c0, z0, soak)
    ens.Mv, ens.lamF, ens.WF = Mv, lamF, WF
    ens.flow = None if ff is not None else np.full(n_phys, bool(between == "flow"))
    ens.flow_frac, ens.flow_order, ens.flow_slope = ff, flow_order, fs
    ens.flow_order_last = None
    ens.log_w = np.zeros((n_phys, n_conc))
    ens.wall_factor = wf
    ens.wall_factor_range = tuple(wall_factor_range) if wall_factor_range and hi_w > lo_w else None
    return ens


DEFAULT_STRUCTURES = [
    dict(name="held exposure, outer sink, nominal wall", mode="held", outer_bc="sink", wall_factor=1.0),
    dict(name="held exposure, sealed outer wall", mode="held", outer_bc="noflux", wall_factor=1.0),
    dict(name="batch exposure, outer sink", mode="batch", outer_bc="sink", wall_factor=1.0),
    dict(name="held exposure, outer sink, wall x1.6", mode="held", outer_bc="sink", wall_factor=1.6),
    dict(name="held exposure, outer sink, wall x0.6", mode="held", outer_bc="sink", wall_factor=0.6),
    dict(name="batch exposure, sealed outer wall, wall x1.6", mode="batch", outer_bc="noflux", wall_factor=1.6),
    dict(name="flowing use between tests (outside validated conditions)", mode="held", outer_bc="sink",
         wall_factor=1.0, between="flow"),
]

# Continuous wall thickness (limitation L17): the fixed members x0.6 and x1.6 cannot cover a pipe wall that is
# thinner or thicker than either, so the structural mixture under-covers such pipes. This set adds one member
# whose wall thickness is a log-uniform continuum instead of a point value.
# Measured (results/continuous_wall_0.25-3.00.md, 30 simulated truths per wall): at wall x0.5 coverage rises
# 0.67 -> 0.90, at x0.35 0.43 -> 0.77, at x2.5 unchanged at 0.90, with intervals about 20% wider. A narrower
# span (0.4-2.0) reached only 0.80 at x0.5 and gave no gain at x0.35.
WALL_SPAN = (0.25, 3.0)
# Custom investigation wall-uncertainty option (opt-in): keep draws near the user's entered wall. The earlier
# 0.25-3.0 span let forecasts use wall thicknesses far outside the measured lab-pipe range; 0.8-1.25 x the
# entered value is the app clamp (not used by the continuous-wall structural member, which keeps WALL_SPAN).
WALL_UNCERTAINTY_SPAN = (0.8, 1.25)
CONTINUOUS_WALL_STRUCTURES = DEFAULT_STRUCTURES + [
    dict(name="held exposure, outer sink, continuous wall thickness (0.25-3.0 x nominal)", mode="held",
         outer_bc="sink", wall_factor=1.0, wall_span=WALL_SPAN),
]


def build_structural_ensemble(geometry: PipeGeometry, prior: Prior | None = None, structures=None,
                              n_phys_per: int = 150, n_conc: int = 90, seed: int = 0,
                              n_cells: int = 30, structure_weights=None) -> Ensemble:
    """Mixture ensemble over model STRUCTURES (exposure mode, outer boundary, wall thickness), equal prior
    weight per structure by default. The first structure is the default model. Posterior structure weights
    (structure_posterior) act as a structural-misspecification diagnostic and widen forecasts when the
    data cannot tell the structures apart (Bayesian model averaging).
    structure_weights: optional positive prior weights, one per structure (normalised to sum 1). None
    (default) keeps equal prior weight per structure and per physics draw; setting it adds a per-structure
    log prior weight to the likelihood weights without changing the draws."""
    structures = structures or DEFAULT_STRUCTURES
    prior = prior or Prior()
    sw = None
    if structure_weights is not None:
        sw = np.asarray(structure_weights, float)
        if sw.shape != (len(structures),) or not np.all(np.isfinite(sw)) or np.any(sw <= 0):
            raise ValueError("structure_weights must give one positive finite weight per structure.")
        sw = sw / sw.sum()
    parts = []
    for i, st in enumerate(structures):
        g = PipeGeometry(geometry.inner_radius_cm, geometry.wall_thickness_cm * st.get("wall_factor", 1.0))
        pr = Prior(prior.D_cm2_s, prior.K, prior.T_exp_days, prior.C_exp, st.get("mode", prior.exposure_mode))
        parts.append(build_ensemble(g, pr, n_phys=n_phys_per, n_conc=n_conc, seed=seed + 7919 * i,
                                    n_cells=n_cells, outer_bc=st.get("outer_bc", "sink"),
                                    between=st.get("between", "stagnant"),
                                    wall_factor_range=st.get("wall_span"),
                                    flow_fraction_range=st.get("flow_fraction_range"),
                                    flow_order=st.get("flow_order", "first"),
                                    flow_slope_range=st.get("flow_slope_range")))
    cat = lambda k: np.concatenate([getattr(e, k) for e in parts])
    ens = Ensemble(cat("phys"), parts[0].conc, geometry, prior, cat("lam"), cat("W"), cat("W0"), cat("c0"),
                   cat("z0"), cat("soak_unit"))
    ens.Mv, ens.lamF, ens.WF = cat("Mv"), cat("lamF"), cat("WF")
    ens.flow_slope, ens.flow_order_last = None, None
    if any(e.flow_frac is not None for e in parts):
        ens.flow = None
        ens.flow_frac = np.concatenate([e.flow_frac if e.flow_frac is not None else np.where(e.flow, 1.0, 0.0)
                                        for e in parts])
        if any(e.flow_slope is not None for e in parts):
            ens.flow_slope = np.concatenate([e.flow_slope if e.flow_slope is not None else
                                             np.zeros(e.n_phys) for e in parts])
        ens.flow_order = next(e.flow_order for e in parts if e.flow_frac is not None)
        frac_orders = [e.flow_order for e in parts if e.flow_frac is not None]
        if len(set(frac_orders)) > 1:
            ens.flow_order_last = np.concatenate([np.full(e.n_phys, e.flow_order == "last") for e in parts])
    else:
        ens.flow, ens.flow_frac = cat("flow"), None
    ens.wall_factor = cat("wall_factor")
    spans = [e.wall_factor_range for e in parts]
    ens.wall_factor_range = spans[0] if spans and spans[0] is not None and all(s == spans[0] for s in spans) else None
    ens.log_w = np.zeros((ens.n_phys, ens.conc.size))
    ens.log_prior_phys = (None if sw is None else
                          np.repeat(np.log(sw), [e.n_phys for e in parts]))
    ens.struct = np.repeat(np.arange(len(structures)), n_phys_per)
    ens.struct_names = [st["name"] for st in structures]
    return ens


def structure_posterior(ens: Ensemble) -> dict:
    """Posterior probability of each model structure (empty for single-structure ensembles)."""
    if ens.struct is None:
        return {}
    wp = ens.weights().sum(axis=1)
    return {nm: float(wp[ens.struct == i].sum()) for i, nm in enumerate(ens.struct_names)}


def obs_loglik(pred: np.ndarray, value, dl: float, sigma: float, likelihood: str = "normal",
               df: float = 4.0) -> np.ndarray:
    """Log-likelihood of one observation (value None = non-detect below dl).

    likelihood="normal" (default): log-normal error with SD sigma (the engine's model).
    likelihood="student_t": Student-t log error with df degrees of freedom and scale sigma (heavier tails;
    experimental, limitation L19). Nothing changes unless a caller asks for it.
    """
    if likelihood not in ("normal", "student_t"):
        raise ValueError("likelihood must be 'normal' or 'student_t'.")
    lp = np.log(np.maximum(pred, PRED_FLOOR))
    if likelihood == "student_t":
        if value is None:
            return student_t.logcdf((np.log(dl) - lp) / sigma, df)
        z = (np.log(value) - lp) / sigma
        return student_t.logpdf(z, df) - np.log(sigma) - np.log(value)
    if value is None:
        return log_ndtr((np.log(dl) - lp) / sigma)
    z = (np.log(value) - lp) / sigma
    return -0.5 * z ** 2 - np.log(sigma * np.sqrt(2 * np.pi)) - np.log(value)


def _residual_sigma(P, obs, sigma: float, min_detections: int = 3) -> float:
    """Log-noise SD estimated from leave-one-out residuals (experimental, limitation L19).

    P: predictions at the observed tests (P, C, n_obs). Each detected observation is compared with the
    posterior median prediction of a first normal fit at `sigma` that LEAVES THAT OBSERVATION OUT (the
    leave-one-out residual), so fitting the same result does not shrink the residual toward zero. The
    estimate is the root-mean-square of those residuals times the finite-sample adjustment sqrt((n-1)/n)
    and is never taken below `sigma` (it cannot shrink the assumed noise). Fewer than `min_detections`
    detected results keep the assumed sigma. Non-detects enter the leave-one-out fits as censored terms.
    """
    det = [k for k, (_, v, _) in enumerate(obs) if v is not None]
    if len(det) < min_detections:
        return sigma
    ll = [obs_loglik(P[:, :, k], v, dl, sigma) for k, (_, v, dl) in enumerate(obs)]
    total = ll[0].copy()
    for part in ll[1:]:
        total += part
    r = []
    for k in det:
        v = obs[k][1]
        lw = total - ll[k]
        lw = lw - lw.max()
        w = np.exp(lw)
        w /= w.sum()
        med = float(weighted_quantiles(P[:, :, k], w, [0.5])[0])
        r.append(np.log(v) - np.log(max(med, PRED_FLOOR)))
    r = np.asarray(r, dtype=float)
    est = float(np.sqrt(np.mean(r ** 2)) * np.sqrt((len(r) - 1) / len(r)))
    return max(sigma, est) if np.isfinite(est) else sigma


def normalise_obs(obs):
    """Validate (test, value, dl) tuples; reported values below the DL become censored."""
    out = []
    for t, v, dl in obs:
        if not (t == SOAK or isinstance(t, StagnationTest)):
            raise ValueError("Observation must refer to a StagnationTest (or SOAK).")
        if not (np.isfinite(dl) and dl > 0):
            raise ValueError("Detection limit must be positive.")
        if v is not None:
            if not np.isfinite(v) or v < 0:
                raise ValueError("Measured value must be finite and non-negative.")
            if v < dl:
                v = None
        out.append((t, None if v is None else float(v), float(dl)))
    return out


# Mismatch test: largest standardized residual among the observations, for the
# best-fitting history.  Threshold is the measured 99th percentile of that
# statistic on 500 clean simulated runs with 6 observations (see
# scripts/mismatch_calibration.py and reports/mismatch_flag.md); the textbook
# chi-square table is not used because the best of many histories is biased low.
MISMATCH_POINT_MISS_THRESHOLD = 2.558

@dataclass
class FitDiagnostics:
    n_obs: int
    ess: float               # effective number of PHYSICS draws (grid-resolution invariant)
    best_chi2: float
    chi2_threshold: float
    mismatch: bool
    edge_mass: float         # posterior mass in the two lowest + two highest concentration levels
    warnings: list
    ess_grid: float = 0.0    # ESS over all (physics x concentration) scenarios; grows with grid density
    sigma_used: float = 0.0
    edges: dict = field(default_factory=dict)  # per-parameter posterior mass near each prior edge


EDGE_BAND, EDGE_ALARM = 0.1, 0.4  # prior mass in each 10% edge band is 0.1; alarm when the posterior has 0.4
# Wall check: run three quick forecasts with the wall at 0.8x, 1x and 1.25x the entered wall and report
# the three medians and their spread as a percent of the entered-wall median. This is an informational
# number, not a warning: no threshold and no banner.
WALL_SENSITIVITY_FACTORS = (0.8, 1.0, 1.25)
WALL_CHECK_PENDING = "WALL CHECK: checking the three wall answers..."


def _fmt_wall_answer(v: float) -> str:
    v = float(v)
    if v >= 100:
        return f"{v:.0f}"
    if v >= 10:
        return f"{v:.1f}"
    if v >= 0.001:
        return f"{v:.3f}"
    return f"{v:.2e}"


def wall_check_result(m_lo: float, m_mid: float, m_hi: float) -> dict:
    """Return the wall-check field for medians at wall 0.8x, 1x and 1.25x the entered wall.

    The spread is (highest - lowest) / entered-wall median, as a percent. There is no cut-off and no
    warning: the three answers and their spread are shown as plain numbers.
    """
    vals = np.asarray([m_lo, m_mid, m_hi], dtype=float)
    if not np.all(np.isfinite(vals)):
        raise ValueError("Wall-check answers must be finite.")
    lo, hi = float(vals.min()), float(vals.max())
    denom = abs(float(m_mid))
    if denom <= 0:
        denom = max(abs(hi), abs(lo), 1e-12)
    spread_pct = 100.0 * (hi - lo) / denom
    line = (
        f"WALL CHECK: with the wall 20% thinner the answer is {_fmt_wall_answer(m_lo)} ug/L, "
        f"as entered it is {_fmt_wall_answer(m_mid)} ug/L, 25% thicker it is {_fmt_wall_answer(m_hi)} ug/L. "
        f"The spread is {spread_pct:.2f}% of the entered answer.")
    return {
        "status": "done",
        "answers_ug_L": {"0.8": float(m_lo), "1.0": float(m_mid), "1.25": float(m_hi)},
        "spread_percent": float(spread_pct),
        "line": line,
    }


def _edge_masses(ens: Ensemble, w: np.ndarray) -> dict:
    wp = w.sum(axis=1)
    pr = ens.prior
    out = {}
    for k, (name, (lo, hi), log) in enumerate([("D", pr.D_cm2_s, True), ("K", pr.K, False),
                                                ("T_exp", pr.T_exp_days, True)]):
        if hi <= lo:
            continue
        x, a, b = (np.log(ens.phys[:, k]), np.log(lo), np.log(hi)) if log else (ens.phys[:, k], lo, hi)
        u = (x - a) / (b - a)
        out[name] = (float(wp[u < EDGE_BAND].sum()), float(wp[u > 1 - EDGE_BAND].sum()))
    cm = w.sum(axis=0)
    n2 = max(1, int(round(EDGE_BAND * cm.size)))
    out["C_exp"] = (float(cm[:n2].sum()), float(cm[-n2:].sum()))
    return out


def update(ens: Ensemble, obs, sigma: float, executed=None, sigma_floor: float = SIGMA_FLOOR,
           likelihood: str = "normal", df: float = 4.0, adaptive_sigma: bool = False,
           precomputed_unit=None) -> FitDiagnostics:
    """Set weights from observations [(test|SOAK, value|None, DL)].

    executed: optional list of additional tests that were RUN (flushed) but not
    analysed; they still change the physics of later tests.
    sigma_floor: the log-error SD actually used is max(sigma, sigma_floor) (pass 0 to disable).
    likelihood: "normal" (default, the log-normal error model) or "student_t" (heavy-tailed log error
    with df degrees of freedom and scale sigma; experimental, limitation L19).
    adaptive_sigma: if True, estimate the log-noise SD from leave-one-out residuals of a first normal fit
    (each detected result is predicted by a fit that leaves it out; root-mean-square with the
    sqrt((n-1)/n) finite-sample adjustment) and refit with the larger value (experimental, limitation L19).
    Never shrinks sigma below the value given.
    precomputed_unit: optional (schedule, U) from Ensemble.unit_predict_and_state for the same schedule;
    long records reuse it instead of advancing the schedule again (same numbers).
    """
    if not (np.isfinite(sigma) and sigma > 0):
        raise ValueError("sigma must be positive.")
    if likelihood not in ("normal", "student_t"):
        raise ValueError("likelihood must be 'normal' or 'student_t'.")
    if likelihood == "student_t" and not (np.isfinite(df) and df > 2):
        raise ValueError("Student-t df must be > 2.")
    obs = normalise_obs(obs)
    warns = []
    if sigma < sigma_floor:
        warns.append(f"Log-error SD raised from {sigma:g} to the model-error floor {sigma_floor:g} "
                     "(Haupert et al. 2023 Fig1 measured-vs-model scatter).")
        sigma = sigma_floor
    # The mismatch test always uses the starting noise level, before any adaptive-sigma increase. A higher
    # fitted noise level widens the interval but must not hide that the model itself fits badly.
    mismatch_sigma = sigma
    ens.observations = obs
    obs_tests = [o[0] for o in obs]
    seen_tests = set(obs_tests)
    sched = obs_tests + [t for t in (executed or []) if t not in seen_tests]
    lw = np.zeros((ens.n_phys, ens.conc.size))
    chi = np.zeros_like(lw)
    maxsq = np.zeros_like(lw)
    worst_idx = np.full(lw.shape, -1, dtype=int)
    if obs:
        if len(obs) > 40 and not adaptive_sigma:
            # Long Field records: stream one observation at a time from the (P, N) unit
            # predictions instead of building the (P, C, N) tensor in memory.
            if precomputed_unit is not None and precomputed_unit[0] == sched:
                U = precomputed_unit[1]
            else:
                U = ens.unit_predict(sched)
            log_norm = np.log(sigma * np.sqrt(2 * np.pi))
            use_logs = likelihood == "normal"
            if use_logs:
                log_conc = np.log(ens.conc)
                log_floor = np.log(PRED_FLOOR)
            for block_start in range(0, len(obs), 512):
                block_end = min(len(obs), block_start + 512)
                log_u = np.log(U[:, block_start:block_end]) if use_logs else None
                for k in range(block_start, block_end):
                    t, v, dl = obs[k]
                    if use_logs:
                        lp = np.maximum(log_u[:, k - block_start][:, None] + log_conc[None, :], log_floor)
                    else:
                        p = U[:, k][:, None] * ens.conc[None, :]
                        lp = np.log(np.maximum(p, PRED_FLOOR))
                    if likelihood == "student_t":
                        lw += obs_loglik(p, v, dl, sigma, likelihood, df)
                        if v is not None:
                            z = (np.log(v) - lp) / mismatch_sigma
                            sq = z ** 2
                            chi += sq
                            better = sq > maxsq
                            maxsq = np.where(better, sq, maxsq)
                            worst_idx = np.where(better, k, worst_idx)
                        else:
                            z = (lp - np.log(dl)) / mismatch_sigma
                            sq = np.where(z > 0, z ** 2, 0.0)
                            chi += sq
                            better = sq > maxsq
                            maxsq = np.where(better, sq, maxsq)
                            worst_idx = np.where(better, k, worst_idx)
                    elif v is not None:
                        lv = np.log(v)
                        z = (lv - lp) / sigma
                        z2 = z ** 2
                        lw += -0.5 * z2 - log_norm - lv
                        r = (lv - lp) / mismatch_sigma
                        sq = r ** 2
                        chi += sq
                        better = sq > maxsq
                        maxsq = np.where(better, sq, maxsq)
                        worst_idx = np.where(better, k, worst_idx)
                    else:
                        ldl = np.log(dl)
                        lw += log_ndtr((ldl - lp) / sigma)
                        z = (lp - ldl) / mismatch_sigma
                        sq = np.where(z > 0, z ** 2, 0.0)
                        chi += sq
                        better = sq > maxsq
                        maxsq = np.where(better, sq, maxsq)
                        worst_idx = np.where(better, k, worst_idx)
        else:
            P = ens.predict(sched)
            if adaptive_sigma:
                lw0 = np.zeros_like(lw)
                for k, (t, v, dl) in enumerate(obs):
                    lw0 += obs_loglik(P[:, :, k], v, dl, sigma)
                ens.log_w = lw0
                est = _residual_sigma(P, obs, sigma)
                if est > sigma * (1 + 1e-9):
                    warns.append(f"Noise level estimated from the residuals: sigma raised from {sigma:g} to {est:g}. "
                                 "A high noise estimate can also mean the model fits the data badly, not only that the "
                                 "lab is noisy. It does not remove the MODEL MISMATCH check.")
                    sigma = est
            for k, (t, v, dl) in enumerate(obs):
                p = P[:, :, k]
                lw += obs_loglik(p, v, dl, sigma, likelihood, df)
                lp = np.log(np.maximum(p, PRED_FLOOR))
                if v is not None:
                    z = (np.log(v) - lp) / mismatch_sigma
                    sq = z ** 2
                    chi += sq
                    better = sq > maxsq
                    maxsq = np.where(better, sq, maxsq)
                    worst_idx = np.where(better, k, worst_idx)
                else:
                    z = (lp - np.log(dl)) / mismatch_sigma
                    sq = np.where(z > 0, z ** 2, 0.0)
                    chi += sq
                    better = sq > maxsq
                    maxsq = np.where(better, sq, maxsq)
                    worst_idx = np.where(better, k, worst_idx)
    ens.log_w = lw
    w = ens.weights()
    ess_grid = float(1.0 / np.sum(w ** 2))
    ess = float(1.0 / np.sum(w.sum(axis=1) ** 2))
    if obs:
        best_idx = int(np.argmin(chi))
        max_point_miss = float(np.sqrt(maxsq.flat[best_idx]))
        worst_point = int(worst_idx.flat[best_idx])
        worst_test = obs[worst_point][0] if 0 <= worst_point < len(obs) else None
        worst_day = getattr(worst_test, "t_start", None)
    else:
        max_point_miss = 0.0
        worst_day = None
    best = max_point_miss
    thr = MISMATCH_POINT_MISS_THRESHOLD
    mismatch = bool(obs) and max_point_miss > thr
    if mismatch:
        day_text = (f"{worst_day:g}" if worst_day is not None else "one of the measurements")
        warns.append(f"Model mismatch: the measurement on day {day_text} is further from every modelled "
                     f"history than the model allows. Predictions are not reliable.")
    edges = _edge_masses(ens, w)
    edge = float(sum(edges["C_exp"]))
    all_nd = bool(obs) and all(o[1] is None for o in obs)
    if obs:
        for name, (lo_m, hi_m) in edges.items():
            for side, m in (("lower", lo_m), ("upper", hi_m)):
                if m <= EDGE_ALARM:
                    continue
                if name == "C_exp" and side == "lower" and all_nd:
                    warns.append("The non-detects are consistent with exposures at or below the lowest "
                                 f"modelled level ({ens.prior.C_exp[0]:g}); this is NOT proof of absence.")
                elif name != "K":
                    warns.append(f"Posterior weight piles up at the {side} edge of the {name} range "
                                 f"({m:.0%} of weight in the outer 10%); the true history may lie outside "
                                 "the modelled range, and forecasts may be biased.")
                else:
                    warns.append(f"Posterior weight piles up at the {side} edge of the partition-coefficient "
                                 "range; the pipe material may differ from the HDPE/PEX-b data in the paper.")
    if obs and ens.struct is not None:
        sp = structure_posterior(ens)
        prior_default = float(np.mean(ens.struct == 0))
        default = sp[ens.struct_names[0]]
        if default < 0.5 * prior_default:
            top = max(sp, key=sp.get)
            warns.append(f"STRUCTURE: the data favour '{top}' ({sp[top]:.0%}) over the default pipe model "
                         f"({default:.0%}, prior {prior_default:.0%}). Exposure type, outer-wall condition or wall "
                         "thickness may differ from the assumptions; forecasts average over structures.")
    n_det = sum(o[1] is not None for o in obs)
    if 0 < n_det < 3 and not mismatch:
        warns.append(f"Only {n_det} detected result(s): with fewer than 3, a wrong model usually cannot be detected "
                     "yet (an independent lab dataset was flagged only at the 3rd sample). Treat forecasts as "
                     "provisional and take a further sample to check the model.")
    if obs and ess < 20:
        warns.append(f"Only ~{ess:.0f} effective physics scenarios remain; results are coarse.")
    if all_nd:
        warns.append("All results are non-detects. A non-detect is NOT proof of absence; "
                     "rebound after longer stagnation remains possible within the modelled range.")
    return FitDiagnostics(len(obs), ess, best, thr, mismatch, edge, warns, ess_grid, float(sigma), edges)


def weighted_quantiles(values: np.ndarray, weights: np.ndarray, qs) -> np.ndarray:
    v = np.asarray(values).ravel(); w = np.asarray(weights).ravel()
    o = np.argsort(v)
    cw = np.cumsum(w[o]) - 0.5 * w[o]
    cw /= w.sum()
    return np.interp(qs, cw, v[o])


def forecast(ens: Ensemble, query, extra_schedule=()) -> np.ndarray:
    """Predictions (P, C) for a future test, chained after the observed (and extra) tests."""
    sched = ens.executed_tests() + list(extra_schedule) + [query]
    return ens.predict(sched)[:, :, -1]


def predictive_summary(ens: Ensemble, query, qs=(0.05, 0.5, 0.95), threshold: float | None = None,
                       extra_schedule=()) -> dict:
    w = ens.weights()
    p = forecast(ens, query, extra_schedule)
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
