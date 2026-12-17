"""Protection-scheme entry points built on the **unified selection core**.

This module is a thin adapter: every scheme it exposes is implemented by
:mod:`src.selection` (greedy + exact MIP) and by the candidate builder of
:mod:`src.evaluator`.  There is therefore **exactly one** implementation of
each algorithm in the repository:

======================  =========================================
Function here           Implementation
======================  =========================================
``compute_hlp``         :func:`src.evaluator.select_hlp_2020`
``compute_ta_hlp``      :func:`src.evaluator.select_cta_hlp`
``compute_max_traffic_hlp``  :func:`src.evaluator.select_max_traffic`
``compute_random_hlp``  :func:`src.evaluator.select_random`
``compute_optimal_milp`` :func:`src.evaluator.select_optimal_ilp`
======================  =========================================

The previous version of this module carried a *second* copy of the
traffic-weighted greedy (:mod:`src.ta_bpp`) and a *third* 0-1 MIP with a
different (probability-weighted, non-per-scenario) capacity model and a
silent fallback to the greedy ranking when the solver failed.  A row
labelled ``Optimal-ILP`` that was actually produced by a heuristic is a
false claim, and two greedy implementations with two different objectives
make every comparison in the paper ambiguous.  Both are gone.

**MNP-e.**  The next-hop sets are produced by
:func:`src.mnp_e.compute_mnp_e_reference`, which is an *output-equivalent
reference* implemented through the LFC condition (Theorem 8 of Geng et al.
2020) -- it is **not** i-SPF with edge-weight inversion.  See
:mod:`src.mnp_e`.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set, Tuple

import networkx as nx

from .mnp_e import compute_mnp_e_reference
from .utils import get_logger

log = get_logger("protection")


@dataclass
class ProtectionResult:
    """Holds everything a scheme produces about a topology."""

    method: str
    next_hops: Dict[int, Dict[int, Set]] = field(default_factory=dict)
    protected_links: List[Tuple[int, int]] = field(default_factory=list)
    compute_time_s: float = 0.0
    extra: Dict = field(default_factory=dict)


def _next_hops(graph: nx.Graph) -> Dict[int, Dict[int, Set]]:
    """MNP-e reference next-hop sets for every computing router."""
    return {c: compute_mnp_e_reference(graph, c) for c in graph.nodes()}


def compute_lfc_scheme(graph: nx.Graph) -> ProtectionResult:
    """Just LFC -- no BPP tunnel protection. Baseline for our experiments."""
    t0 = time.perf_counter()
    next_hops = {c: compute_mnp_e_reference(graph, c) for c in graph.nodes()}
    t1 = time.perf_counter()
    return ProtectionResult(
        method="LFC",
        next_hops=next_hops,
        protected_links=[],
        compute_time_s=t1 - t0,
    )


def compute_hlp(
    graph: nx.Graph,
    R: float = 0.999,
    max_links: Optional[int] = None,
    traffic: Optional[Dict[Tuple[int, int], float]] = None,
) -> ProtectionResult:
    """HLP (2020) baseline: topological marginal gain, budget-truncated.

    The base paper's HLP greedily protects key links in descending order of
    their marginal availability contribution until a *network-availability
    target* ``R`` is met.  ``R`` is an **operator-chosen input** that the
    base paper sweeps; 99.99 % is the top of the tested range, not a design
    target.  In this repository the comparison is normalised by the
    protection budget ``B``, so the stopping rule is the budget: the
    baseline protects the ``B`` key links with the largest topological
    marginal gain.  The paper states this explicitly.

    The ranking criterion is *topological*: every rescued
    origin-destination pair counts once, regardless of its demand volume.
    The baseline is therefore traffic-oblivious and capacity-oblivious,
    exactly as in the base paper.  It differs from the proposed method
    **only** in the ranking criterion and in the capacity check, because
    both use the same candidate pool.
    """
    from .evaluator import build_selection_context, select_hlp_2020

    t0 = time.perf_counter()
    next_hops = _next_hops(graph)
    budget = max_links if max_links is not None else graph.number_of_edges()
    if traffic is None:
        protected: Set[Tuple[int, int]] = set()
    else:
        _topology, _candidates = build_selection_context(graph, traffic)
        protected = select_hlp_2020(_topology, budget)
    t1 = time.perf_counter()
    return ProtectionResult(
        method="HLP",
        next_hops=next_hops,
        protected_links=sorted(protected),
        compute_time_s=t1 - t0,
        extra={"stopping_rule": "budget", "availability_target_R": R},
    )


def compute_ta_hlp(
    graph: nx.Graph,
    traffic: Dict[Tuple[int, int], float],
    R: Optional[float] = None,
    max_links: Optional[int] = None,
    capacity_constrained: bool = True,
    iterative: bool = True,
) -> ProtectionResult:
    """C-TA-HLP v2: deterministic top-B selection by exact fluid gain.

    The selector maximises the simulator's unconditional traffic availability
    over the budget-only region.  Every candidate carries its exact fluid
    marginal gain, and under SLF the objective is additive, so the top-B
    positive-gain selection is globally optimal and attains the exact MIP
    objective.  No hard per-candidate capacity pre-filter is applied.

    ``R``, ``capacity_constrained`` and ``iterative`` are accepted for API
    compatibility with the earlier implementation and are **ignored**: the
    v2 unified core always uses the fluid objective and always stops at the
    budget.
    """
    from .evaluator import build_selection_context, select_cta_hlp

    t0 = time.perf_counter()
    next_hops = _next_hops(graph)
    topology, _candidates = build_selection_context(graph, traffic)
    budget = max_links if max_links is not None else len(topology.candidate_tunnels)
    diagnostics: Dict = {}
    protected = select_cta_hlp(topology, budget, diagnostics=diagnostics)
    t1 = time.perf_counter()
    return ProtectionResult(
        method="TA-HLP",
        next_hops=next_hops,
        protected_links=sorted(protected),
        compute_time_s=t1 - t0,
        extra={
            "traffic_total": sum(traffic.values()),
            "greedy_objective": diagnostics.get("greedy_objective"),
        },
    )


def compute_max_traffic_hlp(
    graph: nx.Graph,
    traffic: Dict[Tuple[int, int], float],
    max_links: Optional[int] = None,
) -> ProtectionResult:
    """Max-Traffic ablation: rank by rescued volume, **ignore capacity**.

    The ablation that isolates the contribution of the capacity model: the
    ranking uses the expected rescued demand volume and neither checks nor
    models the per-scenario capacity constraints.
    """
    from .evaluator import build_selection_context, select_max_traffic

    t0 = time.perf_counter()
    next_hops = _next_hops(graph)
    topology, _candidates = build_selection_context(graph, traffic)
    budget = max_links if max_links is not None else len(topology.candidate_tunnels)
    protected = select_max_traffic(topology, budget)
    t1 = time.perf_counter()
    return ProtectionResult(
        method="Max-Traffic",
        next_hops=next_hops,
        protected_links=sorted(protected),
        compute_time_s=t1 - t0,
    )


def compute_random_hlp(
    graph: nx.Graph,
    max_links: Optional[int] = None,
    seed: int = 42,
    traffic: Optional[Dict[Tuple[int, int], float]] = None,
) -> ProtectionResult:
    """Random baseline: draw ``B`` protected key links uniformly at random.

    The sample is drawn from the whole candidate pool, so the baseline is
    neither traffic- nor capacity-aware.  It protects the same number of
    *key links* as every other scheme for the same budget.
    """
    import random

    from .evaluator import build_selection_context, select_random

    t0 = time.perf_counter()
    next_hops = _next_hops(graph)
    if traffic is None:
        protected: Set[Tuple[int, int]] = set()
    else:
        topology, _candidates = build_selection_context(graph, traffic)
        budget = max_links if max_links is not None else len(topology.candidate_tunnels)
        protected = select_random(topology, budget, seed)
    t1 = time.perf_counter()
    return ProtectionResult(
        method="Random",
        next_hops=next_hops,
        protected_links=sorted(protected),
        compute_time_s=t1 - t0,
        extra={"seed": seed},
    )


def compute_optimal_milp(
    graph: nx.Graph,
    traffic: Dict[Tuple[int, int], float],
    max_links: Optional[int] = None,
    capacity_constrained: bool = True,
) -> ProtectionResult:
    """Exact 0-1 MIP (SciPy HiGHS) over the v2 fluid-objective region.

    The MIP maximises the **same** exact fluid marginal-gain objective as
    :func:`compute_ta_hlp` subject only to the budget constraint, with
    ``mip_rel_gap = 0``.

    If the solver cannot prove optimality the call raises
    :class:`src.selection.MipSolveError`.  There is deliberately **no**
    fallback to the greedy ranking: a result labelled ``Optimal-ILP`` has
    to be an actual MIP optimum.
    """
    from .evaluator import build_selection_context, select_optimal_ilp

    t0 = time.perf_counter()
    next_hops = _next_hops(graph)
    topology, _candidates = build_selection_context(graph, traffic)
    budget = max_links if max_links is not None else len(topology.candidate_tunnels)
    diagnostics: Dict = {}
    protected = select_optimal_ilp(topology, budget, diagnostics=diagnostics)
    t1 = time.perf_counter()
    return ProtectionResult(
        method="Optimal-ILP",
        next_hops=next_hops,
        protected_links=sorted(protected),
        compute_time_s=t1 - t0,
        extra={
            "ilp_status": diagnostics.get("mip_status"),
            "ilp_obj": diagnostics.get("mip_objective"),
            "ilp_gap": diagnostics.get("mip_gap"),
            "ilp_rows": diagnostics.get("mip_rows"),
            "ilp_cols": diagnostics.get("mip_cols"),
        },
    )
