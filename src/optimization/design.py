"""Budget-constrained, uncertainty-aware selection of stagnation tests.

Given the current posterior ensemble, choose up to `budget` additional tests
(from a feasible candidate set) that most reduce decision-relevant
uncertainty about a forecast quantity of interest (QoI), e.g. "first-draw
benzene after a 72-h stagnation on day 57-60".

Method (Bayesian experimental design, Monte Carlo, common random numbers):
  1. Resample the posterior to N equally weighted particles.
  2. Simulate M plausible futures: a "true" particle + log-normal lab noise
     (+ censoring at the detection limit). The noise for a given test is a
     fixed random stream keyed by the test, so every plan is scored on the
     same futures.
  3. A candidate plan A is evaluated with the EXACT schedule-aware forward
     model (each test's flush changes every later test and the QoI). Each
     simulated dataset gives posterior weights over particles; the utility is
     averaged over the M futures:
       objective="qoi_var"     : E[ Var(log QoI | y_A) ]                (rebound-forecast uncertainty)
       objective="exceed"      : E[ H_binary( P(QoI > threshold | y_A) ) ] (bits; decision uncertainty)
       objective="eig"         : -EIG(A) about the whole scenario, bits   (classic Bayesian design)
       objective="history_var" : E[ Var(log C_exp | y) + Var(log T_exp | y) ] (exposure-history uncertainty)
     INFORMATION-ONLY SCORING: a planned test's flush physically changes the QoI it is forecasting. Plans are
     therefore scored relative to the SAME flush schedule with no lab analysis,
       J(A) = E[obj | y_A] - obj_nodata(A) + obj_nodata({}),
     so a test is credited only for what its measurement teaches, not for flushing the pipe. Greedy uses the
     conditional form: gain(c | A) = E[obj | y_A] - E[obj | y_A, y_c], both under the flush chain A + c.
  4. Greedy: add the candidate with the largest expected reduction per unit
     cost until the budget is spent. Greedy is a standard, transparent
     approximation of the intractable joint optimum.
Single-test expected information gain about the scenario (bits) is reported
for explanation: EIG = E[ log p(y | s) - log p(y) ].

Feasibility: one pipe cannot run overlapping stagnation tests (including tests
already performed), tests start at or after `now`, each candidate used once.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from scipy.special import logsumexp, log_ndtr

from src.inference.ensemble import PRED_FLOOR, SIGMA_FLOOR, Ensemble, StagnationTest, resample_particles


def _loglik_matrix(pred_n, y_m, cens_m, dl: float, sigma: float) -> np.ndarray:
    """(M, N) log-likelihood of simulated observations y_m under particle predictions pred_n."""
    lp = np.log(np.maximum(pred_n, PRED_FLOOR))[None, :]
    ly = np.log(np.maximum(y_m, PRED_FLOOR))[:, None]
    ll = -0.5 * ((ly - lp) / sigma) ** 2
    llc = log_ndtr((np.log(dl) - lp) / sigma)
    return np.where(cens_m[:, None], np.broadcast_to(llc, ll.shape), ll)


OBJECTIVES = ("qoi_var", "exceed", "eig", "history_var")


def _loglik_matrix_fast(pred_n, y_m, cens_m, dl: float, sigma: float) -> np.ndarray:
    """Same (M, N) log-likelihood as _loglik_matrix, skipping the censor mask when no row is censored."""
    lp = np.log(np.maximum(pred_n, PRED_FLOOR))
    ly = np.log(np.maximum(y_m, PRED_FLOOR))
    ll = ly[:, None] - lp[None, :]
    ll *= ll
    ll *= -0.5 / (sigma * sigma)
    if not np.any(cens_m):
        return ll
    llc = log_ndtr((np.log(dl) - lp) / sigma)
    if np.all(cens_m):
        return np.broadcast_to(llc, ll.shape).copy()
    return np.where(cens_m[:, None], llc, ll)


def _logsumexp_rows(L: np.ndarray) -> np.ndarray:
    m = L.max(axis=1)
    return m + np.log(np.exp(L - m[:, None]).sum(axis=1))


def _objective_fast(LL: np.ndarray, q: np.ndarray, objective: str, threshold_log, H=None, truth=None) -> np.ndarray:
    """Same objective as _objective without normalising the full (M, N) weight matrix."""
    if objective == "eig":
        own = LL[np.arange(LL.shape[0]), truth]
        marg = _logsumexp_rows(LL) - np.log(LL.shape[1])
        return -(own - marg) / np.log(2)
    m = LL.max(axis=1, keepdims=True)
    W = LL - m
    np.exp(W, out=W)
    s = W.sum(axis=1)
    if objective == "history_var":
        H2 = H * H
        mu = (W @ H) / s[:, None]
        return np.maximum((W @ H2) / s[:, None] - mu ** 2, 0.0).sum(axis=1)
    if objective == "qoi_var":
        q2 = q * q
        mu = (W @ q) / s
        return np.maximum((W @ q2) / s - mu * mu, 0.0)
    if objective == "exceed":
        p = np.clip((W @ (q > threshold_log).astype(float)) / s, 1e-12, 1 - 1e-12)
        return -(p * np.log2(p) + (1 - p) * np.log2(1 - p))
    raise ValueError(f"objective must be one of {OBJECTIVES}.")


def _objective(LL: np.ndarray, q: np.ndarray, objective: str, threshold_log, H=None, truth=None) -> np.ndarray:
    if objective == "eig":
        own = LL[np.arange(LL.shape[0]), truth]
        marg = logsumexp(LL, axis=1) - np.log(LL.shape[1])
        return -(own - marg) / np.log(2)
    W = np.exp(LL - LL.max(axis=1, keepdims=True))
    W /= W.sum(axis=1, keepdims=True)
    if objective == "history_var":
        mu = W @ H
        return np.maximum(W @ (H ** 2) - mu ** 2, 0.0).sum(axis=1)
    if objective == "qoi_var":
        mu = W @ q
        return np.maximum(W @ (q ** 2) - mu ** 2, 0.0)
    if objective == "exceed":
        p = np.clip(W @ (q > threshold_log).astype(float), 1e-12, 1 - 1e-12)
        return -(p * np.log2(p) + (1 - p) * np.log2(1 - p))
    raise ValueError(f"objective must be one of {OBJECTIVES}.")


def _overlaps(a: StagnationTest, b: StagnationTest) -> bool:
    return a.t_start < b.t_sample - 1e-9 and b.t_start < a.t_sample - 1e-9


def feasible(cands, chosen, now: float) -> np.ndarray:
    ok = np.array([c.t_start >= now - 1e-9 for c in cands])
    for i, c in enumerate(cands):
        if ok[i] and any(c == d or _overlaps(c, d) for d in chosen):
            ok[i] = False
    return ok


@dataclass
class PlanStep:
    test: StagnationTest
    expected_objective: float
    reduction: float
    eig_bits: float
    cost: float


@dataclass
class Plan:
    steps: list
    prior_objective: float
    objective: str
    budget: float
    candidate_scores: dict = field(default_factory=dict)  # first-step reduction per candidate test
    candidate_eig_bits: dict = field(default_factory=dict)
    unspent: float = 0.0       # budget left because no feasible test was expected to help
    stop_reason: str = ""

    @property
    def tests(self):
        return [s.test for s in self.steps]


class Designer:
    """Scores sampling plans on common simulated futures with the exact schedule-aware model.

    past: tests already performed (they flushed the pipe). Defaults to the
          ensemble's observed tests.
    fixed_schedule: for the lab protocol, the changeouts happen regardless;
          planning only chooses which of them to analyse.
    """

    def __init__(self, ens: Ensemble, query: StagnationTest, sigma: float, dl: float, n_particles: int = 1000,
                 n_futures: int = 150, seed: int = 0, objective: str = "qoi_var",
                 threshold: float | None = None, past=None, fixed_schedule=None, slow_path: bool = False):
        if not (sigma > 0 and dl > 0):
            raise ValueError("sigma and detection limit must be positive.")
        if objective == "exceed" and not (threshold and threshold > 0):
            raise ValueError("The exceedance objective needs a positive threshold.")
        if objective not in OBJECTIVES:
            raise ValueError(f"objective must be one of {OBJECTIVES}.")
        sigma = max(sigma, SIGMA_FLOOR)  # same model-error floor as inference (else the design is over-optimistic)
        self.ens, self.query, self.sigma, self.dl, self.objective = ens, query, sigma, dl, objective
        # Decision-irrelevant floor for the forecast target: below min(DL, threshold)/10 the exact value does not
        # matter, and without a floor clean-pipe futures (QoI ~1e-4) dominate E[Var log QoI].
        self.qoi_floor_log = np.log(min(dl, threshold or dl) / 10.0)
        self.threshold_log = np.log(threshold) if threshold else None
        self.past = list(ens.executed_tests() if past is None else past)
        self.fixed = list(fixed_schedule) if fixed_schedule is not None else None
        self.seed = seed
        p, c = resample_particles(ens, n_particles, seed=seed)
        self.ud, self.inv = np.unique(p, return_inverse=True)
        self.cscale = ens.conc[c]
        self.H = np.column_stack([np.log(ens.phys[p, 2]), np.log(self.cscale)])  # log T_exp, log C_exp
        self.truth = np.random.default_rng(seed).integers(0, n_particles, n_futures)
        self._eps: dict = {}
        self._fcache: dict = {}
        self.slow_path = bool(slow_path)
        self._fixed_base = None
        self._past_state = None
        self._nodata_cache: dict = {}

    # -- forward model -------------------------------------------------------
    def _forward(self, planned) -> tuple[np.ndarray, np.ndarray]:
        if self.slow_path:
            return self._forward_slow(planned)
        return self._forward_fast(planned)

    def _forward_slow(self, planned) -> tuple[np.ndarray, np.ndarray]:
        key = tuple(sorted(planned, key=lambda t: (t.t_start, t.tau)))
        if key in self._fcache:
            return self._fcache[key]
        if self.fixed is not None:
            sched = list(self.fixed) + ([self.query] if self.query not in self.fixed else [])
        else:
            sched = self.past + list(key) + [self.query]
        U = self.ens.unit_predict(sched, draws=self.ud)[self.inv] * self.cscale[:, None]
        cols = [sched.index(t) for t in key]
        out = (U[:, cols], np.maximum(np.log(np.maximum(U[:, sched.index(self.query)], PRED_FLOOR)),
                                      self.qoi_floor_log))
        if len(self._fcache) > 5000:
            self._fcache.clear()
        self._fcache[key] = out
        return out

    def _forward_fast(self, planned) -> tuple[np.ndarray, np.ndarray]:
        key = tuple(sorted(planned, key=lambda t: (t.t_start, t.tau)))
        if key in self._fcache:
            return self._fcache[key]
        if self.fixed is not None:
            if self._fixed_base is None:
                sched = list(self.fixed) + ([self.query] if self.query not in self.fixed else [])
                U = self.ens.unit_predict(sched, draws=self.ud)[self.inv] * self.cscale[:, None]
                q = np.maximum(np.log(np.maximum(U[:, sched.index(self.query)], PRED_FLOOR)), self.qoi_floor_log)
                self._fixed_base = (sched, U, q)
            sched, U, q = self._fixed_base
            out = (U[:, [sched.index(t) for t in key]], q)
        else:
            if self._past_state is None:
                self._past_state = self.ens.state_after(self.past, draws=self.ud)
            tail = sorted(list(key) + [self.query], key=lambda t: (t.t_start, t.tau))
            if tail and tail[0].t_start < self._past_state[1] - 1e-9:
                sched = self.past + list(key) + [self.query]
                U = self.ens.unit_predict(sched, draws=self.ud)[self.inv] * self.cscale[:, None]
                out = (U[:, [sched.index(t) for t in key]],
                       np.maximum(np.log(np.maximum(U[:, sched.index(self.query)], PRED_FLOOR)),
                                  self.qoi_floor_log))
            else:
                Ut = self.ens.unit_predict_from(tail, self._past_state, draws=self.ud)[self.inv] * self.cscale[:, None]
                idx = {t: j for j, t in enumerate(tail)}
                out = (Ut[:, [idx[t] for t in key]],
                       np.maximum(np.log(np.maximum(Ut[:, idx[self.query]], PRED_FLOOR)), self.qoi_floor_log))
        if len(self._fcache) > 5000:
            self._fcache.clear()
        self._fcache[key] = out
        return out

    def _noise(self, t: StagnationTest) -> np.ndarray:
        if t not in self._eps:
            rng = np.random.default_rng([self.seed, int(round(t.t_start * 1000)), int(round(t.tau * 1000))])
            self._eps[t] = rng.standard_normal(self.truth.size)
        return self._eps[t]

    def _LL(self, planned, analysed=None) -> tuple[np.ndarray, np.ndarray]:
        """Log-likelihoods of simulated results for the tests in `analysed` (default: all), under the
        flush chain of ALL `planned` tests (a flushed-but-not-analysed test still changes the physics)."""
        key = sorted(planned, key=lambda t: (t.t_start, t.tau))
        F, q = self._forward(key)
        an = None if analysed is None else set(analysed)
        if self.slow_path:
            LL = np.zeros((self.truth.size, F.shape[0]))
            for k, t in enumerate(key):
                if an is not None and t not in an:
                    continue
                y = F[self.truth, k] * np.exp(self.sigma * self._noise(t))
                LL += _loglik_matrix(F[:, k], y, y < self.dl, self.dl, self.sigma)
            return LL, q
        LL = None
        for k, t in enumerate(key):
            if an is not None and t not in an:
                continue
            y = F[self.truth, k] * np.exp(self.sigma * self._noise(t))
            L = _loglik_matrix_fast(F[:, k], y, y < self.dl, self.dl, self.sigma)
            LL = L if LL is None else LL + L
        if LL is None:
            LL = np.zeros((self.truth.size, F.shape[0]))
        return LL, q

    def _obj(self, LL, q) -> float:
        if self.slow_path:
            return float(_objective(LL, q, self.objective, self.threshold_log, self.H, self.truth).mean())
        return float(_objective_fast(LL, q, self.objective, self.threshold_log, self.H, self.truth).mean())

    def _obj_uniform(self, q) -> float:
        if self.objective == "eig":
            return 0.0
        if self.objective == "history_var":
            mu = self.H.mean(axis=0)
            return float(np.maximum((self.H ** 2).mean(axis=0) - mu ** 2, 0.0).sum())
        if self.objective == "qoi_var":
            mu = float(q.mean())
            return float(max(float((q * q).mean()) - mu * mu, 0.0))
        if self.objective == "exceed":
            p = float(np.clip((q > self.threshold_log).mean(), 1e-12, 1 - 1e-12))
            return float(-(p * np.log2(p) + (1 - p) * np.log2(1 - p)))
        raise ValueError(f"objective must be one of {OBJECTIVES}.")

    def expected_posterior_objective(self, planned, analysed=None) -> float:
        """Raw E[objective | data from `analysed` tests] under the flush schedule of all `planned` tests."""
        if not self.slow_path and analysed is not None and len(analysed) == 0:
            _, q = self._forward(sorted(planned, key=lambda t: (t.t_start, t.tau)))
            return self._obj_uniform(q)
        LL, q = self._LL(planned, analysed)
        return self._obj(LL, q)

    def conditional_gain(self, chosen, c) -> float:
        """Information value of ANALYSING test c given the already chosen tests, with the same flush chain
        (chosen + c) on both sides: E[obj | y_chosen] - E[obj | y_chosen, y_c]."""
        chain = list(chosen) + [c]
        if self.slow_path:
            return (self.expected_posterior_objective(chain, analysed=chosen)
                    - self.expected_posterior_objective(chain))
        key = sorted(chain, key=lambda t: (t.t_start, t.tau))
        F, q = self._forward(key)
        chosen_set = set(chosen)
        LL_chosen = None
        LL_full = None
        for k, t in enumerate(key):
            y = F[self.truth, k] * np.exp(self.sigma * self._noise(t))
            L = _loglik_matrix_fast(F[:, k], y, y < self.dl, self.dl, self.sigma)
            LL_full = L if LL_full is None else LL_full + L
            if t in chosen_set:
                LL_chosen = L if LL_chosen is None else LL_chosen + L
        if LL_chosen is None:
            LL_chosen = np.zeros((self.truth.size, F.shape[0]))
        return self._obj(LL_chosen, q) - self._obj(LL_full, q)

    def nodata_objective(self, planned) -> float:
        """Objective under the plan's flush schedule if no sample were analysed."""
        key = tuple(sorted(planned, key=lambda t: (t.t_start, t.tau)))
        if self.slow_path:
            _, q = self._forward(key)
            return self._obj(np.zeros((self.truth.size, q.size)), q)
        if key in self._nodata_cache:
            return self._nodata_cache[key]
        _, q = self._forward(key)
        val = self._obj_uniform(q)
        self._nodata_cache[key] = val
        return val

    def expected_objective(self, planned) -> float:
        """Information-only score J(A) (see module docstring); lower is better."""
        if not planned:
            return self.nodata_objective([])
        return self.expected_posterior_objective(planned) - self.nodata_objective(planned) + self.nodata_objective([])

    def eig_bits(self, t: StagnationTest) -> float:
        L, _ = self._LL([t])
        own = L[np.arange(L.shape[0]), self.truth]
        marg = (logsumexp(L, axis=1) if self.slow_path else _logsumexp_rows(L)) - np.log(L.shape[1])
        return float(np.mean(own - marg) / np.log(2))

    def predictive_log_var(self, t: StagnationTest) -> float:
        F, _ = self._forward([t])
        return float(np.log(np.maximum(F[:, 0], PRED_FLOOR)).var())

    def predictive_median(self, t: StagnationTest) -> float:
        F, _ = self._forward([t])
        return float(np.median(F[:, 0]))

    # -- greedy plan -----------------------------------------------------------
    def _eig_from_LL(self, L: np.ndarray) -> float:
        own = L[np.arange(L.shape[0]), self.truth]
        marg = _logsumexp_rows(L) - np.log(L.shape[1])
        return float(np.mean(own - marg) / np.log(2))

    def greedy(self, cands, budget: float, now: float = 0.0, costs=None, min_gain_frac: float = 1e-3,
               min_eig_bits: float = 1e-3) -> Plan:
        """Greedy benefit-per-cost selection. Stops early (budget left unspent) when the best feasible
        test's expected reduction is <= min_gain_frac x |prior objective|. Tests whose result carries
        < min_eig_bits of information about the scenario are never bought (a flush alone is not information)."""
        if not (np.isfinite(budget) and budget >= 0):
            raise ValueError("Budget must be a non-negative number.")
        costs = list(costs) if costs is not None else [1.0] * len(cands)
        if len(costs) != len(cands) or any(not (c > 0) for c in costs):
            raise ValueError("Test costs must be positive, one per candidate.")
        if self.slow_path:
            return self._greedy_slow(cands, budget, now, costs, min_gain_frac, min_eig_bits)
        return self._greedy_fast(cands, budget, now, costs, min_gain_frac, min_eig_bits)

    def _greedy_slow(self, cands, budget, now, costs, min_gain_frac, min_eig_bits) -> Plan:
        chosen: list = []
        cur = self.expected_objective([])
        plan = Plan([], cur, self.objective, budget)
        spent, first = 0.0, True
        eig_cache: dict = {}
        blocked = self.past if self.fixed is None else []
        while True:
            ok = feasible(cands, blocked + chosen, now)
            best = None
            any_feasible = False
            for i, c in enumerate(cands):
                if not ok[i]:
                    continue
                if c not in eig_cache:
                    eig_cache[c] = self.eig_bits(c)
                if eig_cache[c] < min_eig_bits:
                    continue
                any_feasible = True
                if spent + costs[i] > budget + 1e-9:
                    continue
                g = self.conditional_gain(chosen, c)
                if first:
                    plan.candidate_scores[c] = g
                    plan.candidate_eig_bits[c] = eig_cache[c]
                gain = g / costs[i]
                if best is None or gain > best[0] + 1e-15:
                    best = (gain, i, g)
            first = False
            if best is None:
                plan.stop_reason = ("no remaining test fits the remaining budget" if any_feasible else
                                    "no remaining informative test can be scheduled (all overlap earlier tests, "
                                    "start before now, or carry no information)")
                break
            if best[0] * costs[best[1]] <= min_gain_frac * max(abs(plan.prior_objective), 1e-12):
                plan.stop_reason = "no remaining feasible test is expected to reduce uncertainty"
                break
            _, i, g = best
            chosen.append(cands[i])
            plan.steps.append(PlanStep(cands[i], self.expected_posterior_objective(chosen), g,
                                       eig_cache[cands[i]], costs[i]))
            spent += costs[i]
        plan.unspent = float(budget - spent)
        return plan

    def _greedy_fast(self, cands, budget, now, costs, min_gain_frac, min_eig_bits) -> Plan:
        chosen: list = []
        cur = self.expected_objective([])
        plan = Plan([], cur, self.objective, budget)
        spent, first = 0.0, True
        eig_cache: dict = {}
        blocked = self.past if self.fixed is None else []
        while True:
            ok = feasible(cands, blocked + chosen, now)
            best = None
            any_feasible = False
            for i, c in enumerate(cands):
                if not ok[i]:
                    continue
                if c not in eig_cache:
                    if not chosen:
                        LLc, q = self._LL([c])
                        eig = self._eig_from_LL(LLc)
                        eig_cache[c] = eig
                        if eig < min_eig_bits:
                            continue
                        any_feasible = True
                        if spent + costs[i] > budget + 1e-9:
                            continue
                        g = self._obj_uniform(q) - self._obj(LLc, q)
                    else:
                        eig_cache[c] = self.eig_bits(c)
                        if eig_cache[c] < min_eig_bits:
                            continue
                        any_feasible = True
                        if spent + costs[i] > budget + 1e-9:
                            continue
                        g = self.conditional_gain(chosen, c)
                else:
                    if eig_cache[c] < min_eig_bits:
                        continue
                    any_feasible = True
                    if spent + costs[i] > budget + 1e-9:
                        continue
                    g = self.conditional_gain(chosen, c)
                if first:
                    plan.candidate_scores[c] = g
                    plan.candidate_eig_bits[c] = eig_cache[c]
                gain = g / costs[i]
                if best is None or gain > best[0] + 1e-15:
                    best = (gain, i, g)
            first = False
            if best is None:
                plan.stop_reason = ("no remaining test fits the remaining budget" if any_feasible else
                                    "no remaining informative test can be scheduled (all overlap earlier tests, "
                                    "start before now, or carry no information)")
                break
            if best[0] * costs[best[1]] <= min_gain_frac * max(abs(plan.prior_objective), 1e-12):
                plan.stop_reason = "no remaining feasible test is expected to reduce uncertainty"
                break
            _, i, g = best
            chosen.append(cands[i])
            plan.steps.append(PlanStep(cands[i], self.expected_posterior_objective(chosen), g,
                                       eig_cache[cands[i]], costs[i]))
            spent += costs[i]
        plan.unspent = float(budget - spent)
        return plan


# ---------------------------------------------------------------------------
# Baseline strategies (same candidates, feasibility rules and budget)
# ---------------------------------------------------------------------------
def _fill_feasible(order, cands, budget: int, now: float, past=()) -> list:
    chosen, out = list(past), []
    for i in order:
        if len(out) >= budget:
            break
        if feasible([cands[i]], chosen, now)[0]:
            out.append(cands[i]); chosen.append(cands[i])
    return out


def baseline_random(cands, budget: int, now: float = 0.0, seed: int = 0, past=()) -> list:
    return _fill_feasible(list(np.random.default_rng(seed).permutation(len(cands))), cands, budget, now, past)


def baseline_uniform(cands, budget: int, now: float, horizon: float, tau: float = 3.0, past=()) -> list:
    """Evenly spaced tests of fixed stagnation tau across [now, horizon]."""
    pool = [i for i, c in enumerate(cands) if abs(c.tau - tau) < 1e-9 and c.t_start >= now]
    if not pool or budget <= 0:
        return []
    order = [min(pool, key=lambda k: (abs(cands[k].t_start - tg), k))
             for tg in np.linspace(now, max(now, horizon - tau), budget)]
    order += sorted(pool, key=lambda k: cands[k].t_start)
    return _fill_feasible(list(dict.fromkeys(order)), cands, budget, now, past)


def baseline_conventional(cands, budget: int, now: float, tau: float = 3.0, past=()) -> list:
    """Back-to-back flush + 72-h stagnation cycles as early as possible (OHA 2020 / EPA 2021 practice)."""
    pool = sorted([i for i, c in enumerate(cands) if abs(c.tau - tau) < 1e-9 and c.t_start >= now],
                  key=lambda k: cands[k].t_start)
    return _fill_feasible(pool, cands, budget, now, past)


def baseline_max_variance(designer: Designer, cands, budget: int, now: float, past=()) -> list:
    """Heuristic: largest current predictive spread of log concentration (no look-ahead)."""
    lv = np.array([designer.predictive_log_var(c) for c in cands])
    return _fill_feasible(list(np.argsort(-lv, kind="stable")), cands, budget, now, past)


def baseline_max_concentration(designer: Designer, cands, budget: int, now: float, past=()) -> list:
    """Heuristic: largest predicted median concentration ('sample where it looks worst')."""
    med = np.array([designer.predictive_median(c) for c in cands])
    return _fill_feasible(list(np.argsort(-med, kind="stable")), cands, budget, now, past)


def _nearest_fill(cands, targets, tau_of, budget, now, past):
    """Pick, for each target start time, the nearest feasible candidate with the requested tau."""
    chosen, out = list(past), []
    for k, tg in enumerate(targets):
        if len(out) >= budget:
            break
        tau = tau_of(k)
        pool = [c for c in cands if abs(c.tau - tau) < 1e-9 and c.t_start >= now - 1e-9]
        for c in sorted(pool, key=lambda c: (abs(c.t_start - tg), c.t_start)):
            if feasible([c], chosen, now)[0]:
                out.append(c); chosen.append(c)
                break
    return out


def baseline_weekly(cands, budget: int, now: float, tau: float = 3.0, interval: float = 7.0, past=()) -> list:
    """Flush + 72-h stagnation repeated weekly from `now` (repeat-until-clear cadence; cadence assumed)."""
    return _nearest_fill(cands, [now + interval * k for k in range(budget)], lambda k: tau, budget, now, past)


def baseline_late(cands, budget: int, now: float, horizon: float, tau: float = 3.0, past=()) -> list:
    """Back-to-back 72-h cycles packed at the END of the window, closest to the decision time."""
    pool = sorted([c for c in cands if abs(c.tau - tau) < 1e-9 and c.t_start >= now - 1e-9
                   and c.t_sample <= horizon + 1e-9], key=lambda c: -c.t_start)
    chosen, out = list(past), []
    for c in pool:
        if len(out) >= budget:
            break
        if feasible([c], chosen, now)[0]:
            out.append(c); chosen.append(c)
    return sorted(out, key=lambda c: c.t_start)


EPA_DURATIONS = (8 / 24, 1.0, 2.0, 3.0)  # EPA 2021 lists 8, 24, 48 and 72 h stagnation


def baseline_epa_durations(cands, budget: int, now: float, horizon: float, past=()) -> list:
    """Evenly spaced tests cycling through EPA's listed stagnation durations (8/24/48/72 h)."""
    targets = np.linspace(now, max(now, horizon - 3.0), budget) if budget > 0 else []
    return _nearest_fill(cands, list(targets), lambda k: EPA_DURATIONS[k % 4], budget, now, past)
