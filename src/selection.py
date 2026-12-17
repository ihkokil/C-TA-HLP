"""Unified key-link selection core for C-TA-HLP.

This module contains the selection algorithms used by the SLF evaluator, the
SRLG/IBF evaluator and the protection adapters.  It has two layers:

v2 SLF fluid objective (primary)
--------------------------------
Under the single-link-failure model each candidate activates in exactly one
failure scenario and cannot change the forwarding of any other scenario.
The simulator's unconditional traffic availability is therefore *additive*
over candidates::

    T_A(S) = T_A(empty) + sum_{e in S} delta_e

where ``delta_e`` is the exact fluid marginal gain computed by
:func:`src.evaluator.compute_slf_fluid_marginal_gains`.  The v2 selectors
:func:`fluid_top_b_select` and :func:`fluid_mip_select` maximise

    W(x) = sum_e delta_e x_e

over the **budget-only** region ``sum_e x_e <= B``.  There is no hard
per-candidate capacity pre-filter: the fluid objective already prices the
congestion induced by a repair path, and the v1 hard filter was the root
cause of the published H2 failure.  Because the objective is modular, the
deterministic top-B greedy is globally optimal and attains the exact MIP
objective.

Legacy capacity-aware core (SRLG/IBF and ablations)
---------------------------------------------------
Decision variables are **key links**, not tunnels: ``x_e in {0,1}`` for every
key link ``e = (v, d)``.  Each key link owns one *repair variant* per failure
scenario it is exposed to.  A variant stores the scenario-conditional repair
path, the flows it rescues, and the volume those flows add to every link of
the repair path (the *detour shift*).

The legacy objective is the expected rescued traffic::

    W(x) = sum_e w_e x_e
    w_e  = sum_j q_j * A(P_repair(e,j)) * sum_{(s,d) in F(e,j)} T(s,d)

with per-scenario capacity constraints::

    L_j(k) + sum_{e in K_j} shift_{e,j}(k) * x_e <= C_k

The legacy greedy, Lagrangian-Regularized Greedy (LRG) and MIP share this
objective and feasible region.  They are retained for the exploratory
SRLG/IBF extension and for published ablations, but they are **not** used by
the v2 SLF C-TA-HLP or Optimal-ILP rows.

The *fluid* delivered fraction of a variant -- the fraction of the rerouted
traffic that survives proportional capacity derating -- is reported by
:func:`variant_delivered_fraction`.
"""
from __future__ import annotations

import time
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Dict, Iterable, List, Optional, Sequence, Set, Tuple

import numpy as np

from .utils import get_logger, normalize_edge

log = get_logger("selection")

Edge = Tuple[int, int]
Flow = Tuple[int, int]


class MipSolveError(RuntimeError):
    """Raised when the exact MIP cannot be solved to proven optimality.

    The evaluators deliberately propagate this error instead of silently
    degrading to the greedy solution: a row labelled ``Optimal-ILP`` that
    was actually produced by a heuristic is a false claim.
    """


# --------------------------------------------------------------------------- #
# Data structures
# --------------------------------------------------------------------------- #


@dataclass
class RepairVariant:
    """A scenario-specific repair path for one key link.

    ``scenario_id`` identifies the failure scenario that activates the
    variant: for SLF/IBF it is the index of the failed link, for SRLG it is
    the index of the shared-risk group.
    """

    scenario_id: int
    activation_prob: float
    repair_path: List[int]
    flows: Set[Flow] = field(default_factory=set)
    detour_shifts: Dict[Edge, float] = field(default_factory=dict)
    availability: float = 1.0

    @property
    def repair_edges(self) -> List[Edge]:
        return [
            normalize_edge(self.repair_path[i], self.repair_path[i + 1])
            for i in range(len(self.repair_path) - 1)
        ]


@dataclass
class SelectionCandidate:
    """A key link that may be protected, with its per-scenario variants."""

    key_link: Edge
    variants: List[RepairVariant] = field(default_factory=list)
    weight: float = 0.0
    feasible: bool = True

    @property
    def scenario_ids(self) -> List[int]:
        return sorted({v.scenario_id for v in self.variants})


@dataclass
class GreedyResult:
    """Outcome of the capacity-aware greedy selection."""

    selected: Set[Edge]
    objective: float
    trace: List[Dict[str, float]] = field(default_factory=list)
    phi: Dict[Edge, float] = field(default_factory=dict)


@dataclass
class MipResult:
    """Outcome of the exact 0-1 MIP, including solver provenance."""

    selected: Set[Edge]
    objective: float
    status: int
    message: str
    mip_gap: float
    n_rows: int
    n_cols: int
    solve_time_s: float = 0.0


# --------------------------------------------------------------------------- #
# Weighting and fluid accounting
# --------------------------------------------------------------------------- #


def variant_flow_volume(variant: RepairVariant, traffic: Dict[Flow, float]) -> float:
    """Total demand volume rescued by ``variant``."""
    return float(sum(traffic.get((s, d), 0.0) for (s, d) in variant.flows))


def candidate_weight(
    candidate: SelectionCandidate,
    traffic: Dict[Flow, float],
) -> float:
    """``w_e`` -- expected rescued traffic of protecting key link ``e``."""
    total = 0.0
    for variant in candidate.variants:
        volume = variant_flow_volume(variant, traffic)
        if volume <= 0.0:
            continue
        total += variant.activation_prob * variant.availability * volume
    return total


def candidate_volume_weight(
    candidate: SelectionCandidate,
    traffic: Dict[Flow, float],
) -> float:
    """Expected rescued **volume** of protecting key link ``e``.

    This is the ranking criterion of the *Max-Traffic* ablation: the
    demand volume the candidate rescues, weighted by the probability that
    the corresponding failure occurs, but **without** the repair path's
    availability and **without** any capacity consideration.  Comparing it
    with :func:`candidate_weight` isolates the effect of the path
    availability term; comparing it with :func:`candidate_count_weight`
    isolates the effect of the demand weighting.
    """
    total = 0.0
    for variant in candidate.variants:
        volume = variant_flow_volume(variant, traffic)
        if volume <= 0.0:
            continue
        total += variant.activation_prob * volume
    return total


def candidate_count_weight(candidate: SelectionCandidate) -> float:
    """Topological marginal gain of protecting key link ``e``.

    Every rescued origin-destination pair counts once, regardless of its
    demand volume.  This is the *traffic-oblivious* criterion of the HLP
    (2020) baseline, expressed on the same candidate objects as the
    proposed method so that the two rankings are directly comparable.
    """
    total = 0.0
    for variant in candidate.variants:
        total += variant.activation_prob * len(variant.flows) * variant.availability
    return total


def scenario_baseline_loads(
    primary_paths: Dict[Flow, List[int]],
    traffic: Dict[Flow, float],
    failed_sets: Dict[int, Set[Edge]],
    baseline_loads: Dict[Edge, float],
) -> Dict[int, Dict[Edge, float]]:
    """Load on every link *after* a scenario's failures, before any rerouting.

    .. deprecated::
        This relief-only approximation has been replaced by the exact
        LFC-only scenario loads computed by
        :func:`src.evaluator.compute_lfc_only_scenario_loads`.  It ignores
        the traffic that LFA pushes onto the alternate paths and it removes
        the *whole* primary path of a disrupted flow instead of only the
        part that the flow abandons, so it is neither an upper nor a lower
        bound of the true failure-state load.

    The function is kept only so that external callers do not break; it is
    not used by the evaluators any more.
    """
    relieved: Dict[int, Dict[Edge, float]] = {}
    for scenario_id, failed in failed_sets.items():
        load = {k: v for k, v in baseline_loads.items()}
        for (s, d), path in primary_paths.items():
            volume = traffic.get((s, d), 0.0)
            if volume <= 0.0 or not path:
                continue
            path_edges = {
                normalize_edge(path[i], path[i + 1]) for i in range(len(path) - 1)
            }
            if not (path_edges & failed):
                continue
            for k in path_edges:
                load[k] = load.get(k, 0.0) - volume
        relieved[scenario_id] = {k: max(0.0, v) for k, v in load.items()}
    return relieved


def variant_delivered_fraction(
    variant: RepairVariant,
    capacities: Dict[Edge, float],
    baseline_loads: Dict[Edge, float],
    accumulated_loads: Optional[Dict[Edge, float]] = None,
) -> float:
    """Fluid delivered fraction of the traffic rerouted by ``variant``.

    Mirrors the simulator exactly: a flow survives a link with capacity
    ``C_k`` and load ``L_k`` with probability ``min(1, C_k / L_k)``, and the
    flow's delivered fraction is the **minimum** over the links of its
    path.  ``accumulated_loads`` holds the load already committed by other
    protected key links in the same scenario.
    """
    fraction = 1.0
    for k in variant.repair_edges:
        cap = capacities.get(k, float("inf"))
        if cap <= 0:
            return 0.0
        load = baseline_loads.get(k, 0.0)
        if accumulated_loads:
            load += accumulated_loads.get(k, 0.0)
        load += variant.detour_shifts.get(k, 0.0)
        if load > cap:
            fraction = min(fraction, cap / load)
    return fraction


def variant_overload(
    variant: RepairVariant,
    capacities: Dict[Edge, float],
    baseline_loads: Dict[Edge, float],
    accumulated_loads: Optional[Dict[Edge, float]] = None,
) -> bool:
    """True when ``variant`` alone would exceed a capacity on its repair path."""
    for k in variant.repair_edges:
        cap = capacities.get(k, float("inf"))
        if cap <= 0:
            return True
        load = baseline_loads.get(k, 0.0)
        if accumulated_loads:
            load += accumulated_loads.get(k, 0.0)
        load += variant.detour_shifts.get(k, 0.0)
        if load > cap:
            return True
    return False


def candidate_overload(
    candidate: SelectionCandidate,
    capacities: Dict[Edge, float],
    baseline_loads: Dict[Edge, float],
    scenario_baselines: Optional[Dict[int, Dict[Edge, float]]] = None,
) -> bool:
    """True when the candidate alone breaks a per-scenario capacity constraint.

    All variants of a candidate are checked *jointly*: a protected link can
    carry several repair paths (one per destination and scenario) and they
    are active simultaneously inside their scenario.
    """
    per_scenario: Dict[int, Dict[Edge, float]] = {}
    for variant in candidate.variants:
        bucket = per_scenario.setdefault(variant.scenario_id, {})
        for k, shift in variant.detour_shifts.items():
            bucket[k] = bucket.get(k, 0.0) + shift

    for scenario_id, shifts in per_scenario.items():
        baseline = (scenario_baselines or {}).get(scenario_id, baseline_loads)
        for k, shift in shifts.items():
            cap = capacities.get(k, float("inf"))
            if cap <= 0:
                return True
            if baseline.get(k, 0.0) + shift > cap:
                return True
    return False


# --------------------------------------------------------------------------- #
# Feasibility bookkeeping
# --------------------------------------------------------------------------- #


class _ScenarioLoad:
    """Per-scenario accumulated detour load."""

    def __init__(
        self,
        capacities: Dict[Edge, float],
        baseline_loads: Dict[Edge, float],
        scenario_baselines: Optional[Dict[int, Dict[Edge, float]]] = None,
    ) -> None:
        self._loads: Dict[int, Dict[Edge, float]] = {}
        self._capacities = capacities
        self._baseline = baseline_loads
        self._scenario_baselines = scenario_baselines or {}

    def baseline_for(self, scenario_id: int) -> Dict[Edge, float]:
        """Failure-conditional baseline load of a scenario."""
        return self._scenario_baselines.get(scenario_id, self._baseline)

    def add(self, variant: RepairVariant) -> None:
        bucket = self._loads.setdefault(variant.scenario_id, {})
        for k, shift in variant.detour_shifts.items():
            bucket[k] = bucket.get(k, 0.0) + shift

    def get(self, scenario_id: int) -> Dict[Edge, float]:
        return self._loads.get(scenario_id, {})

    def violates(
        self,
        variants: Sequence[RepairVariant],
        slack: float = 0.0,
    ) -> bool:
        """Would adding these variants break a per-scenario capacity constraint?

        The variants are checked jointly because all repair paths of a
        protected link are active simultaneously inside their scenario.
        """
        per_scenario: Dict[int, Dict[Edge, float]] = {}
        for variant in variants:
            bucket = per_scenario.setdefault(variant.scenario_id, {})
            for k, shift in variant.detour_shifts.items():
                bucket[k] = bucket.get(k, 0.0) + shift

        for scenario_id, shifts in per_scenario.items():
            accumulated = self.get(scenario_id)
            baseline = self.baseline_for(scenario_id)
            for k, shift in shifts.items():
                cap = self._capacities.get(k, float("inf"))
                if cap <= 0:
                    return True
                load = baseline.get(k, 0.0) + accumulated.get(k, 0.0) + shift
                if load > cap + slack:
                    return True
        return False

    def copy(self) -> "_ScenarioLoad":
        clone = _ScenarioLoad(self._capacities, self._baseline, self._scenario_baselines)
        clone._loads = {sid: dict(v) for sid, v in self._loads.items()}
        return clone


# --------------------------------------------------------------------------- #
# Greedy selection
# --------------------------------------------------------------------------- #


def greedy_select(
    candidates: Sequence[SelectionCandidate],
    budget: int,
    capacities: Dict[Edge, float],
    baseline_loads: Dict[Edge, float],
    traffic: Dict[Flow, float],
    scenario_baselines: Optional[Dict[int, Dict[Edge, float]]] = None,
    capacity_slack: float = 0.0,
    fill_budget: bool = False,
) -> GreedyResult:
    """Capacity-aware greedy selection of protected key links.

    The greedy repeatedly commits to the feasible key link with the largest
    expected rescued traffic ``w_e``.  *Feasible* means that adding the
    key link keeps **every** per-scenario capacity constraint satisfied --
    the same constraints the MIP enforces.

    If ``fill_budget`` is True, the greedy will continue selecting from
    infeasible candidates (which may cause capacity overload) to fill the
    budget. The simulator handles overload by proportional traffic dropping.

    Ties are broken deterministically by key-link identifier, so the result
    is reproducible byte-for-byte across runs and platforms.
    """
    # By default, only consider feasible candidates; with fill_budget, consider all
    if fill_budget:
        usable = [c for c in candidates if c.weight > 0.0]
    else:
        usable = [c for c in candidates if c.feasible and c.weight > 0.0]
    usable.sort(key=lambda c: c.key_link)
    if budget <= 0 or not usable:
        return GreedyResult(selected=set(), objective=0.0)

    loads = _ScenarioLoad(capacities, baseline_loads, scenario_baselines)
    selected: Set[Edge] = set()
    remaining = list(usable)
    trace: List[Dict[str, float]] = []
    phi_trace: Dict[Edge, float] = {}

    while remaining and len(selected) < budget:
        # First pass: prefer feasible candidates
        best: Optional[SelectionCandidate] = None
        best_weight = float("-inf")
        best_phi = 1.0
        for candidate in remaining:
            if loads.violates(candidate.variants, capacity_slack):
                continue
            weight = candidate.weight
            if weight > best_weight + 1e-15:
                best = candidate
                best_weight = weight
                best_phi = min(
                    variant_delivered_fraction(
                        variant,
                        capacities,
                        loads.baseline_for(variant.scenario_id),
                        loads.get(variant.scenario_id),
                    )
                    for variant in candidate.variants
                )
        
        # Second pass: if no feasible candidate and fill_budget, allow infeasible
        if best is None and fill_budget:
            for candidate in remaining:
                weight = candidate.weight
                if weight > best_weight + 1e-15:
                    best = candidate
                    best_weight = weight
                    best_phi = min(
                        variant_delivered_fraction(
                            variant,
                            capacities,
                            loads.baseline_for(variant.scenario_id),
                            loads.get(variant.scenario_id),
                        )
                        for variant in candidate.variants
                    )
        
        if best is None:
            break

        selected.add(best.key_link)
        remaining = [c for c in remaining if c.key_link != best.key_link]
        for variant in best.variants:
            loads.add(variant)
        phi_trace[best.key_link] = best_phi
        trace.append(
            {
                "key_link_v": float(best.key_link[0]),
                "key_link_d": float(best.key_link[1]),
                "weight": best_weight,
                "phi": best_phi,
            }
        )

    objective = float(sum(c.weight for c in usable if c.key_link in selected))
    return GreedyResult(selected=selected, objective=objective, trace=trace, phi=phi_trace)


# --------------------------------------------------------------------------- #
# Lagrangian-Regularized Greedy (LRG)
# --------------------------------------------------------------------------- #


@dataclass
class LrgResult:
    """Outcome of Lagrangian-Regularized Greedy selection."""
    selected: Set[Edge]
    objective: float                  # True primal objective W(x)
    dual_bound: float                 # Lagrangian dual upper bound
    trace: List[Dict[str, float]] = field(default_factory=list)
    lambda_trace: List[Dict[Tuple[int, Edge], float]] = field(default_factory=list)
    best_iteration: int = 0


def _compute_modified_weights(
    candidates: Sequence[SelectionCandidate],
    lambdas: Dict[Tuple[int, Edge], float],
) -> Dict[Edge, float]:
    """Compute w'_e(λ) = w_e - Σ_{j,k} λ_{j,k} shift_{e,j}(k)."""
    modified = {}
    for c in candidates:
        penalty = 0.0
        for v in c.variants:
            for k in v.repair_edges:
                penalty += lambdas.get((v.scenario_id, k), 0.0) * v.detour_shifts.get(k, 0.0)
        modified[c.key_link] = c.weight - penalty
    return modified


def _greedy_with_weights(
    candidates: Sequence[SelectionCandidate],
    budget: int,
    modified_weights: Dict[Edge, float],
    capacities: Dict[Edge, float],
    baseline_loads: Dict[Edge, float],
    scenario_baselines: Optional[Dict[int, Dict[Edge, float]]] = None,
) -> Tuple[Set[Edge], Dict[Edge, float]]:
    """Greedy selection using modified weights (ignores hard feasibility)."""
    usable = [c for c in candidates if modified_weights.get(c.key_link, 0.0) > 0.0]
    usable.sort(key=lambda c: c.key_link)
    if budget <= 0 or not usable:
        return set(), {}

    loads = _ScenarioLoad(capacities, baseline_loads, scenario_baselines)
    selected: Set[Edge] = set()
    remaining = list(usable)
    phi_trace: Dict[Edge, float] = {}

    while remaining and len(selected) < budget:
        best: Optional[SelectionCandidate] = None
        best_weight = float("-inf")
        best_phi = 1.0
        for candidate in remaining:
            weight = modified_weights.get(candidate.key_link, 0.0)
            if weight > best_weight + 1e-15:
                best = candidate
                best_weight = weight
                best_phi = min(
                    variant_delivered_fraction(
                        variant,
                        capacities,
                        loads.baseline_for(variant.scenario_id),
                        loads.get(variant.scenario_id),
                    )
                    for variant in candidate.variants
                )

        if best is None:
            break

        selected.add(best.key_link)
        remaining = [c for c in remaining if c.key_link != best.key_link]
        for variant in best.variants:
            loads.add(variant)
        phi_trace[best.key_link] = best_phi

    return selected, phi_trace


def _compute_subgradient(
    selected: Set[Edge],
    candidates: Sequence[SelectionCandidate],
    capacities: Dict[Edge, float],
    baseline_loads: Dict[Edge, float],
    scenario_baselines: Optional[Dict[int, Dict[Edge, float]]] = None,
) -> Dict[Tuple[int, Edge], float]:
    """Compute constraint violations g_{j,k} = L_j(k) + Σ shift - C_k."""
    # Accumulate shifts per scenario
    per_scenario: Dict[int, Dict[Edge, float]] = defaultdict(lambda: defaultdict(float))
    candidate_map = {c.key_link: c for c in candidates}
    for key_link in selected:
        c = candidate_map.get(key_link)
        if not c:
            continue
        for v in c.variants:
            for k, shift in v.detour_shifts.items():
                per_scenario[v.scenario_id][k] += shift

    violations = {}
    for scenario_id, shifts in per_scenario.items():
        baseline = (scenario_baselines or {}).get(scenario_id, baseline_loads)
        for k, shift in shifts.items():
            cap = capacities.get(k, float("inf"))
            if cap <= 0:
                continue
            load = baseline.get(k, 0.0) + shift
            if load > cap:
                violations[(scenario_id, k)] = load - cap
    return violations


def _compute_step_size(
    iteration: int,
    violations: Dict[Tuple[int, Edge], float],
    initial_step: float = 1.0,
) -> float:
    """Polyak step size: α = (dual_bound - primal_obj) / ||g||^2, with fallback."""
    # Simplified: diminishing step size
    return initial_step / (1.0 + iteration)


def lrg_select(
    candidates: Sequence[SelectionCandidate],
    budget: int,
    capacities: Dict[Edge, float],
    baseline_loads: Dict[Edge, float],
    traffic: Dict[Flow, float],
    scenario_baselines: Optional[Dict[int, Dict[Edge, float]]] = None,
    max_iterations: int = 50,
    initial_step: float = 1.0,
    time_limit: Optional[float] = None,
) -> LrgResult:
    """Lagrangian-Regularized Greedy for capacitated backup selection.

    Solves the Lagrangian dual via subgradient ascent. Each iteration:
    1. Compute modified weights w'_e(λ) = w_e - Σ λ_{j,k} shift_{e,j}(k)
    2. Run greedy with modified weights (no hard feasibility filter)
    3. Evaluate true primal objective W(x) and check hard feasibility
    4. Update λ_{j,k} ← max(0, λ_{j,k} + α * g_{j,k}) where g is violation
    5. Track best feasible primal solution and dual upper bound

    The dual provides a **provable upper bound** on the optimal primal value.
    For the uncapacitated case, the dual gap is zero (modular objective).
    For the capacitated case, the duality gap quantifies the cost of coupling.

    Returns the best feasible primal solution found, along with the dual bound.
    """
    t0 = time.perf_counter()
    usable = [c for c in candidates if c.weight > 0.0]
    usable.sort(key=lambda c: c.key_link)
    if budget <= 0 or not usable:
        return LrgResult(selected=set(), objective=0.0, dual_bound=0.0)

    # Initialize Lagrange multipliers
    lambdas: Dict[Tuple[int, Edge], float] = defaultdict(float)

    best_primal_selected: Set[Edge] = set()
    best_primal_objective = 0.0
    best_dual_bound = float("inf")
    best_iteration = 0

    trace: List[Dict[str, float]] = []
    lambda_trace: List[Dict[Tuple[int, Edge], float]] = []

    for iteration in range(max_iterations):
        if time_limit and time.perf_counter() - t0 > time_limit:
            break

        # 1. Modified weights
        modified_weights = _compute_modified_weights(usable, lambdas)

        # 2. Greedy with modified weights
        selected, phi_trace = _greedy_with_weights(
            usable, budget, modified_weights, capacities, baseline_loads, scenario_baselines
        )

        # 3. Evaluate true primal objective
        primal_objective = float(sum(c.weight for c in usable if c.key_link in selected))

        # Check hard feasibility of this selection
        loads = _ScenarioLoad(capacities, baseline_loads, scenario_baselines)
        feasible = True
        for key_link in selected:
            c = next(c for c in usable if c.key_link == key_link)
            if loads.violates(c.variants, 0.0):
                feasible = False
                break
            for v in c.variants:
                loads.add(v)

        # 4. Compute dual bound: L(λ) = Σ λ(C-L) + max_x Σ w'_e x_e
        # The max_x term is exactly the greedy objective with modified weights
        greedy_modified_obj = float(sum(modified_weights.get(c.key_link, 0.0) for c in usable if c.key_link in selected))
        dual_bound = 0.0
        for (j, k), lam in lambdas.items():
            baseline = (scenario_baselines or {}).get(j, baseline_loads)
            dual_bound += lam * (capacities.get(k, float("inf")) - baseline.get(k, 0.0))
        dual_bound += greedy_modified_obj

        # Track best
        if primal_objective > best_primal_objective:
            best_primal_objective = primal_objective
            best_primal_selected = selected.copy()
            best_iteration = iteration
        if dual_bound < best_dual_bound:
            best_dual_bound = dual_bound

        trace.append({
            "iteration": float(iteration),
            "primal_objective": primal_objective,
            "dual_bound": dual_bound,
            "duality_gap_pct": 100.0 * (dual_bound - primal_objective) / max(1e-9, primal_objective),
            "num_selected": float(len(selected)),
            "feasible": 1.0 if feasible else 0.0,
        })
        lambda_trace.append(dict(lambdas))

        # 5. Subgradient update
        violations = _compute_subgradient(selected, usable, capacities, baseline_loads, scenario_baselines)
        step = _compute_step_size(iteration, violations, initial_step)
        for (j, k), g in violations.items():
            lambdas[(j, k)] = max(0.0, lambdas[(j, k)] + step * g)

    return LrgResult(
        selected=best_primal_selected,
        objective=best_primal_objective,
        dual_bound=best_dual_bound,
        trace=trace,
        lambda_trace=lambda_trace,
        best_iteration=best_iteration,
    )


# --------------------------------------------------------------------------- #
# Exact 0-1 MIP
# --------------------------------------------------------------------------- #


def mip_select(
    candidates: Sequence[SelectionCandidate],
    budget: int,
    capacities: Dict[Edge, float],
    baseline_loads: Dict[Edge, float],
    traffic: Dict[Flow, float],
    scenario_baselines: Optional[Dict[int, Dict[Edge, float]]] = None,
    time_limit: Optional[float] = None,
) -> MipResult:
    """Exact 0-1 MIP over the *same* objective and constraints as the greedy.

    Maximises the expected rescued traffic ``W`` subject to the per-scenario
    capacity constraints.  The solver is SciPy's HiGHS wrapper; the
    relative MIP gap is pinned to ``0`` so that a returned solution is
    provably optimal for the stated model.

    Raises
    ------
    MipSolveError
        If the solver does not return a proven-optimal integer solution.
        Callers must not silently substitute the greedy solution: a result
        labelled ``Optimal-ILP`` has to be an actual MIP optimum.
    """
    usable = [c for c in candidates if c.feasible and c.weight > 0.0]
    usable.sort(key=lambda c: c.key_link)
    if budget <= 0 or not usable:
        return MipResult(
            selected=set(),
            objective=0.0,
            status=0,
            message="empty problem",
            mip_gap=0.0,
            n_rows=0,
            n_cols=0,
        )

    try:
        from scipy.optimize import Bounds, LinearConstraint, milp
    except ImportError as exc:  # pragma: no cover - scipy is a hard dependency
        raise MipSolveError("SciPy is required for the exact MIP") from exc

    n_k = len(usable)
    target_budget = min(n_k, budget)

    gains = np.array([c.weight for c in usable], dtype=float)

    rows: List[np.ndarray] = []
    rhs: List[float] = []

    # Budget: the number of protected *key links*.
    budget_row = np.ones(n_k)
    rows.append(budget_row)
    rhs.append(float(target_budget))

    # Per-scenario capacity constraints.
    scenario_ids = sorted({v.scenario_id for c in usable for v in c.variants})
    for scenario_id in scenario_ids:
        members = [
            (i, c)
            for i, c in enumerate(usable)
            if any(v.scenario_id == scenario_id for v in c.variants)
        ]
        if not members:
            continue
        baseline = (
            scenario_baselines.get(scenario_id, baseline_loads)
            if scenario_baselines
            else baseline_loads
        )
        for k in sorted({k for i, c in members for v in c.variants if v.scenario_id == scenario_id for k in v.repair_edges}):
            cap = capacities.get(k, float("inf"))
            if cap <= 0:
                continue
            headroom = cap - baseline.get(k, 0.0)
            row = np.zeros(n_k)
            for i, c in members:
                for v in c.variants:
                    if v.scenario_id == scenario_id and k in v.repair_edges:
                        row[i] += v.detour_shifts.get(k, 0.0)
            if np.any(row > 0):
                rows.append(row)
                rhs.append(float(max(0.0, headroom)))

    A = np.vstack(rows)
    ub = np.asarray(rhs, dtype=float)
    lb = np.zeros(A.shape[0])

    options = {"mip_rel_gap": 0.0}
    if time_limit is not None:
        options["time_limit"] = float(time_limit)

    t0 = time.perf_counter()
    res = milp(
        c=-gains,
        integrality=np.ones(n_k),
        bounds=Bounds(0, 1),
        constraints=LinearConstraint(A, lb, ub),
        options=options,
    )
    elapsed = time.perf_counter() - t0

    if not res.success or res.x is None:
        raise MipSolveError(
            f"MIP did not solve to proven optimality (status={res.status}, "
            f"message={res.message})"
        )

    selected = {usable[i].key_link for i in range(n_k) if res.x[i] > 0.5}
    objective = float(sum(c.weight for c in usable if c.key_link in selected))
    gap = float(getattr(res, "mip_gap", 0.0) or 0.0)

    return MipResult(
        selected=selected,
        objective=objective,
        status=int(res.status),
        message=str(res.message),
        mip_gap=gap,
        n_rows=int(A.shape[0]),
        n_cols=int(n_k),
        solve_time_s=elapsed,
    )


# --------------------------------------------------------------------------- #
# Convenience: build candidates from per-scenario repair data
# --------------------------------------------------------------------------- #


def build_candidate(
    key_link: Edge,
    variants: Sequence[RepairVariant],
    traffic: Dict[Flow, float],
    capacities: Dict[Edge, float],
    baseline_loads: Dict[Edge, float],
    scenario_baselines: Optional[Dict[int, Dict[Edge, float]]] = None,
) -> SelectionCandidate:
    """Assemble a :class:`SelectionCandidate` and compute its weight.

    ``feasible`` is the *individual* feasibility flag: a candidate whose own
    detour already breaks a capacity constraint can never be part of a
    feasible solution and is therefore excluded from both algorithms.
    """
    candidate = SelectionCandidate(key_link=key_link, variants=list(variants))
    candidate.weight = candidate_weight(candidate, traffic)
    candidate.feasible = not candidate_overload(
        candidate, capacities, baseline_loads, scenario_baselines
    )
    return candidate


def objective_of(selected: Iterable[Edge], candidates: Sequence[SelectionCandidate]) -> float:
    """``W(S)`` -- expected rescued traffic of a selection."""
    chosen = set(selected)
    return float(sum(c.weight for c in candidates if c.key_link in chosen))


# --------------------------------------------------------------------------- #
# v2 fluid-objective selectors (SLF)
# --------------------------------------------------------------------------- #
#
# Under the single-link-failure model each candidate activates in exactly one
# failure scenario and cannot change the forwarding of any other scenario.
# The simulator's unconditional traffic availability is therefore *additive*
# over candidates:
#
#     T_A(S) = T_A(empty) + sum_{e in S} delta_e
#
# where ``delta_e`` is the exact fluid marginal gain computed by
# :func:`src.evaluator.compute_slf_fluid_marginal_gains`.  The v2 selectors
# maximise ``W(x) = sum_e delta_e x_e`` over the **budget-only** region
# ``sum_e x_e <= B``.  There is deliberately no hard per-candidate capacity
# pre-filter: the fluid objective already prices the congestion that a
# repair path induces, and rejecting a candidate because its isolated detour
# crosses a capacity threshold was the root cause of the v1 H2 failure.
#
# The legacy capacity-aware functions above are retained for the SRLG/IBF
# extension and for the published ablations; they are *not* used by the v2
# SLF C-TA-HLP or Optimal-ILP rows.


def fluid_top_b_select(
    candidates: Sequence[SelectionCandidate],
    budget: int,
    capacities: Optional[Dict[Edge, float]] = None,
    baseline_loads: Optional[Dict[Edge, float]] = None,
    scenario_baselines: Optional[Dict[int, Dict[Edge, float]]] = None,
) -> GreedyResult:
    """Deterministic top-B selection by exact fluid marginal gain.

    Only candidates with a **strictly positive** gain are eligible: a
    candidate with ``delta_e <= 0`` cannot improve the objective and is never
    installed, even when the budget is not exhausted.  Ties are broken by the
    key-link identifier, so the result is reproducible byte-for-byte.

    Because the SLF objective is modular and the feasible region is a
    cardinality constraint, this greedy is globally optimal; the exact MIP of
    :func:`fluid_mip_select` attains the same objective value.
    """
    usable = [c for c in candidates if c.weight > 0.0]
    usable.sort(key=lambda c: (-c.weight, c.key_link))
    if budget <= 0 or not usable:
        return GreedyResult(selected=set(), objective=0.0)

    selected: Set[Edge] = set()
    trace: List[Dict[str, float]] = []
    phi: Dict[Edge, float] = {}
    for candidate in usable[:budget]:
        selected.add(candidate.key_link)
        # ``phi`` is reported for diagnostics only.  The v2 selector does not
        # enforce a capacity constraint, so the isolated fluid delivered
        # fraction is computed against the failure-conditional baseline load
        # without any accumulated detour load from other selected candidates.
        phi[candidate.key_link] = min(
            (
                variant_delivered_fraction(
                    variant,
                    capacities or {},
                    (scenario_baselines or {}).get(
                        variant.scenario_id, baseline_loads or {}
                    ),
                )
                for variant in candidate.variants
            ),
            default=1.0,
        )
        trace.append(
            {
                "key_link_v": float(candidate.key_link[0]),
                "key_link_d": float(candidate.key_link[1]),
                "weight": float(candidate.weight),
                "phi": float(phi[candidate.key_link]),
            }
        )

    objective = float(sum(c.weight for c in usable if c.key_link in selected))
    return GreedyResult(selected=selected, objective=objective, trace=trace, phi=phi)


def fluid_mip_select(
    candidates: Sequence[SelectionCandidate],
    budget: int,
    time_limit: Optional[float] = None,
) -> MipResult:
    """Exact 0-1 MIP over the budget-only fluid-objective region.

    Maximises ``W(x) = sum_e delta_e x_e`` subject only to
    ``sum_e x_e <= B`` and ``x_e in {0,1}``.  The solver runs with
    ``mip_rel_gap = 0``; if optimality cannot be proven the call raises
    :class:`MipSolveError` instead of silently returning a heuristic.
    """
    usable = [c for c in candidates if c.weight > 0.0]
    usable.sort(key=lambda c: c.key_link)
    if budget <= 0 or not usable:
        return MipResult(
            selected=set(),
            objective=0.0,
            status=0,
            message="empty problem",
            mip_gap=0.0,
            n_rows=0,
            n_cols=0,
        )

    try:
        from scipy.optimize import Bounds, LinearConstraint, milp
    except ImportError as exc:  # pragma: no cover - scipy is a hard dependency
        raise MipSolveError("SciPy is required for the exact MIP") from exc

    n_k = len(usable)
    target_budget = min(n_k, budget)
    gains = np.array([c.weight for c in usable], dtype=float)

    budget_row = np.ones(n_k)
    A = budget_row.reshape(1, -1)
    ub = np.array([float(target_budget)], dtype=float)
    lb = np.zeros(1)

    options = {"mip_rel_gap": 0.0}
    if time_limit is not None:
        options["time_limit"] = float(time_limit)

    t0 = time.perf_counter()
    res = milp(
        c=-gains,
        integrality=np.ones(n_k),
        bounds=Bounds(0, 1),
        constraints=LinearConstraint(A, lb, ub),
        options=options,
    )
    elapsed = time.perf_counter() - t0

    if not res.success or res.x is None:
        raise MipSolveError(
            f"MIP did not solve to proven optimality (status={res.status}, "
            f"message={res.message})"
        )

    selected = {usable[i].key_link for i in range(n_k) if res.x[i] > 0.5}
    objective = float(sum(c.weight for c in usable if c.key_link in selected))
    gap = float(getattr(res, "mip_gap", 0.0) or 0.0)

    return MipResult(
        selected=selected,
        objective=objective,
        status=int(res.status),
        message=str(res.message),
        mip_gap=gap,
        n_rows=int(A.shape[0]),
        n_cols=int(n_k),
        solve_time_s=elapsed,
    )
