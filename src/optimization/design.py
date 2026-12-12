"""Budget-constrained, uncertainty-aware selection of stagnation tests.

Given the current posterior ensemble, choose up to `budget` additional tests
(from a feasible candidate set) that most reduce decision-relevant
uncertainty about a forecast quantity of interest (QoI), e.g. "first-draw
benzene after a 72-h stagnation on day 60".

Method (Bayesian experimental design, Monte Carlo, common random numbers):
  1. Resample the posterior to N equally weighted particles.
  2. Simulate M plausible futures: a "true" particle + log-normal lab noise
     (+ censoring at the detection limit) for every candidate.
  3. For a candidate set A, each simulated dataset gives posterior weights over
     particles; the utility is averaged over the M futures:
       objective="qoi_var"   : E[ Var(log QoI | y_A) ]   (lower is better)
       objective="exceed"    : E[ H_binary( P(QoI > threshold | y_A) ) ]
  4. Greedy selection: add the candidate with the largest expected reduction
     per unit cost; stop at the budget. Greedy is a standard, transparent
     approximation of the (intractable) joint optimum.
Single-test expected information gain about the scenario (bits) is reported
for explanation: EIG_j = E[ log p(y_j | s) - log p(y_j) ].

Feasibility: a single pipe cannot run overlapping stagnation tests, tests must
start at or after `now`, and each candidate is used at most once.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from scipy.special import logsumexp, log_ndtr

from src.inference.ensemble import PRED_FLOOR, Ensemble, StagnationTest, resample_particles


def _loglik_matrix(pred_n, y_m, cens_m, dl: float, sigma: float) -> np.ndarray:
    """(M, N) log-likelihood of simulated observations under particle predictions."""
    lp = np.log(np.maximum(pred_n, PRED_FLOOR))[None, :]
    ly = np.log(np.maximum(y_m, PRED_FLOOR))[:, None]
    ll = -0.5 * ((ly - lp) / sigma) ** 2
    llc = log_ndtr((np.log(dl) - lp) / sigma)
    return np.where(cens_m[:, None], np.broadcast_to(llc, ll.shape), ll)


def _objective(LL: np.ndarray, q: np.ndarray, objective: str, threshold_log) -> np.ndarray:
    W = np.exp(LL - LL.max(axis=1, keepdims=True))
    W /= W.sum(axis=1, keepdims=True)
    if objective == "qoi_var":
        mu = W @ q
        return np.maximum(W @ (q ** 2) - mu ** 2, 0.0)
    if objective == "exceed":
        p = np.clip(W @ (q > threshold_log).astype(float), 1e-12, 1 - 1e-12)
        return -(p * np.log2(p) + (1 - p) * np.log2(1 - p))
    raise ValueError("objective must be 'qoi_var' or 'exceed'.")


def _overlaps(a, b) -> bool:
    if not (isinstance(a, StagnationTest) and isinstance(b, StagnationTest)):
        return False  # lab-chain events (plain extraction days) never overlap
    return a.t_start < b.t_sample and b.t_start < a.t_sample


def _start(c) -> float:
    """Start time of a candidate: StagnationTest.t_start, or the day number of a lab-chain event."""
    return float(c.t_start) if isinstance(c, StagnationTest) else float(c)


def feasible(cands, chosen, now: float) -> np.ndarray:
    ok = np.array([_start(c) >= now - 1e-9 for c in cands])
    for i, c in enumerate(cands):
        if ok[i] and any(c == d or _overlaps(c, d) for d in chosen):
            ok[i] = False
    return ok


@dataclass
class PlanStep:
    spec_index: int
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
    candidate_scores: dict = field(default_factory=dict)  # first-step reduction per candidate
    candidate_eig_bits: dict = field(default_factory=dict)

    @property
    def indices(self):
        return [s.spec_index for s in self.steps]


class Designer:
    """Holds particles and simulated futures so plans are scored on common random numbers."""

    def __init__(self, ens: Ensemble, qoi_index: int, sigma: float, dl: float, n_particles: int = 1500,
                 n_futures: int = 200, seed: int = 0, objective: str = "qoi_var", threshold: float | None = None):
        if not (sigma > 0 and dl > 0):
            raise ValueError("sigma and detection limit must be positive.")
        if objective == "exceed" and not (threshold and threshold > 0):
            raise ValueError("The exceedance objective needs a positive threshold.")
        rng = np.random.default_rng(seed)
        self.ens, self.sigma, self.dl, self.objective = ens, sigma, dl, objective
        self.threshold_log = np.log(threshold) if threshold else None
        p, c = resample_particles(ens, n_particles, seed=seed)
        self.F = ens.unit_pred[p, :] * ens.conc[c][:, None]  # (N, J)
        self.q = np.log(np.maximum(self.F[:, qoi_index], PRED_FLOOR))
        self.truth = rng.integers(0, n_particles, n_futures)
        eps = rng.standard_normal((n_futures, self.F.shape[1]))
        self.Y = self.F[self.truth] * np.exp(sigma * eps)  # (M, J)
        self.C = self.Y < dl
        self._ll: dict[int, np.ndarray] = {}

    def ll(self, j: int) -> np.ndarray:
        if j not in self._ll:
            self._ll[j] = _loglik_matrix(self.F[:, j], self.Y[:, j], self.C[:, j], self.dl, self.sigma)
        return self._ll[j]

    def expected_objective(self, idx) -> float:
        LL = np.zeros((self.Y.shape[0], self.F.shape[0]))
        for j in idx:
            LL = LL + self.ll(j)
        return float(_objective(LL, self.q, self.objective, self.threshold_log).mean())

    def eig_bits(self, j: int) -> float:
        L = self.ll(j)
        own = L[np.arange(L.shape[0]), self.truth]
        marg = logsumexp(L, axis=1) - np.log(L.shape[1])
        return float(np.mean(own - marg) / np.log(2))

    def greedy(self, cands, cand_index, budget: float, now: float = 0.0, costs=None, already=None) -> Plan:
        if not (np.isfinite(budget) and budget >= 0):
            raise ValueError("Budget must be a non-negative number.")
        if len(cands) != len(cand_index):
            raise ValueError("cands and cand_index must have equal length.")
        costs = list(costs) if costs is not None else [1.0] * len(cands)
        if any(c <= 0 for c in costs):
            raise ValueError("Test costs must be positive.")
        chosen = list(already or [])
        M, N = self.Y.shape[0], self.F.shape[0]
        LL = np.zeros((M, N))
        cur = float(_objective(LL, self.q, self.objective, self.threshold_log).mean())
        plan = Plan([], cur, self.objective, budget)
        spent, first = 0.0, True
        while True:
            ok = feasible(cands, chosen, now)
            best = None
            for i, (c, j) in enumerate(zip(cands, cand_index)):
                if not ok[i] or spent + costs[i] > budget + 1e-9:
                    continue
                val = float(_objective(LL + self.ll(j), self.q, self.objective, self.threshold_log).mean())
                if first:
                    plan.candidate_scores[j] = cur - val
                    plan.candidate_eig_bits[j] = self.eig_bits(j)
                gain = (cur - val) / costs[i]
                if best is None or gain > best[0] + 1e-15:
                    best = (gain, i, j, val)
            first = False
            if best is None:
                break
            _, i, j, val = best
            plan.steps.append(PlanStep(j, cands[i], val, cur - val, self.eig_bits(j), costs[i]))
            LL = LL + self.ll(j)
            chosen.append(cands[i])
            spent += costs[i]
            cur = val
        return plan


# ---------------------------------------------------------------------------
# Baseline strategies (same candidates, feasibility rules and budget)
# ---------------------------------------------------------------------------
def _fill_feasible(order, cands, budget: int, now: float, already=None) -> list[int]:
    chosen = list(already or []); out = []
    for i in order:
        if len(out) >= budget:
            break
        if feasible([cands[i]], chosen, now)[0]:
            out.append(int(i)); chosen.append(cands[i])
    return out


def baseline_random(cands, budget: int, now: float = 0.0, seed: int = 0, already=None) -> list[int]:
    order = list(np.random.default_rng(seed).permutation(len(cands)))
    return _fill_feasible(order, cands, budget, now, already)


def baseline_uniform(cands, budget: int, now: float, horizon: float, tau: float = 3.0, already=None) -> list[int]:
    """Evenly spaced tests of fixed stagnation tau across [now, horizon]."""
    pool = [i for i, c in enumerate(cands) if abs(c.tau - tau) < 1e-9 and c.t_start >= now]
    if not pool or budget <= 0:
        return []
    order = []
    for tg in np.linspace(now, max(now, horizon - tau), budget):
        order.append(min(pool, key=lambda k: (abs(cands[k].t_start - tg), k)))
    order += sorted(pool, key=lambda k: cands[k].t_start)
    return _fill_feasible(list(dict.fromkeys(order)), cands, budget, now, already)


def baseline_conventional(cands, budget: int, now: float, tau: float = 3.0, already=None) -> list[int]:
    """Back-to-back flush + 72-h stagnation cycles as early as possible (OHA 2020 / EPA 2021 practice)."""
    pool = sorted([i for i, c in enumerate(cands) if abs(c.tau - tau) < 1e-9 and c.t_start >= now],
                  key=lambda k: cands[k].t_start)
    return _fill_feasible(pool, cands, budget, now, already)


def baseline_max_variance(designer: Designer, cands, cand_index, budget: int, now: float, already=None) -> list[int]:
    """Heuristic: largest current predictive spread of log concentration (no look-ahead)."""
    lv = np.log(np.maximum(designer.F[:, cand_index], PRED_FLOOR)).var(axis=0)
    return _fill_feasible(list(np.argsort(-lv)), cands, budget, now, already)


def baseline_max_concentration(designer: Designer, cands, cand_index, budget: int, now: float, already=None) -> list[int]:
    """Heuristic: largest predicted median concentration ('sample where it looks worst')."""
    med = np.median(designer.F[:, cand_index], axis=0)
    return _fill_feasible(list(np.argsort(-med)), cands, budget, now, already)
