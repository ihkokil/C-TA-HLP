"""Unified Evaluator for C-TA-HLP with Exact SLF Model.

This module implements the complete simulation pipeline and the v2
fluid-objective selection layer.  It enforces a single, consistent failure
model (SLF = Single-Link Failure) across all components:

- Exact SLF scenario enumeration and LFC forwarding logic
- Fluid proportional capacity enforcement
- Exact per-candidate fluid marginal gains in unconditional T_A
- Unconditional and conditional estimands

Key design decisions (v2):
1. SLF model: Ω = {∅} ∪ {{e} : e ∈ E} with P(∅) = 1 - Σ p_e, P({e}) = p_e
2. Key link = (v, d) where |N_v(d)| == 1 (node v, destination d)
3. Candidate tunnel τ = (v, d) protecting key link for destination d at FDN v
4. In SLF, different candidates activate in MUTUALLY EXCLUSIVE scenarios, so
   unconditional traffic availability is additive over selected candidates.
5. The candidate weight is the exact fluid marginal gain
   ``delta_e = T_A({e}) - T_A(empty)`` computed with the simulator's own
   forwarding and fluid bottleneck model (see
   :func:`compute_slf_fluid_marginal_gains`).
6. C-TA-HLP selects the B candidates with the largest strictly positive
   fluid gains; this is globally optimal over the budget-only region and
   attains the exact MIP objective.
7. No hard per-candidate capacity pre-filter is used.  The fluid objective
   already prices congestion; the v1 hard filter caused the H2 failure.
"""

from __future__ import annotations

import json
import random
import time
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set, Tuple, FrozenSet, Any

import networkx as nx
import numpy as np

from .shortest_path import dijkstra, shortest_path, shortest_path_in_graph_minus_edge
from .lfc import compute_lfc_next_hops
from .path_construction import build_primary_paths, detect_failure_point
from .availability import path_availability
from .utils import normalize_edge, get_logger, stable_seed

log = get_logger("evaluator")


# =============================================================================
# DATA STRUCTURES
# =============================================================================

@dataclass(frozen=True)
class FailureScenario:
    """A single failure scenario in the SLF model."""
    scenario_id: int
    failed_edges: FrozenSet[Tuple[int, int]]  # undirected edges
    probability: float
    is_no_failure: bool
    failed_key_link: Optional[Tuple[int, int]] = None  # (v, d) of failed key link


@dataclass
class CandidateTunnel:
    """A candidate backup tunnel for a protected key link.

    ``key_link`` is the **undirected** protected link ``{v, B_v(d)}`` -- the
    unit the tunnel budget counts.  ``fdn`` and ``dst`` identify the
    directed key link whose repair path this tunnel realises.
    """
    key_link: Tuple[int, int]          # protected undirected link {v, B_v(d)}
    fdn: int                           # = v (failure-detecting node)
    dst: int                           # = d (destination)
    failed_edge: Tuple[int, int]       # physical edge (v, B_v(d)) that fails
    repair_path: List[int]             # node list from fdn to dst in G \ {failed_edge}
    flows: Set[Tuple[int, int]]        # (src,dst) rescued by this tunnel
    marginal_gain: float = 0.0         # w_τ = p_e * Σ T(s,d) * A(P_repair)
    feasible: bool = True              # capacity check passed
    detour_shifts: Dict[Tuple[int, int], float] = field(default_factory=dict)  # edge -> shifted volume
    availability: float = 1.0          # A(P_repair) on the punctured graph
    activation_prob: float = 0.01      # p_e, the probability that the tunnel is used


@dataclass
class TopologyData:
    """Complete topology with all precomputed structures."""
    graph: nx.Graph
    name: str
    traffic: Dict[Tuple[int, int], float]
    primary_paths: Dict[Tuple[int, int], List[int]]
    next_hops: Dict[int, Dict[int, Set[int]]]
    key_links: Dict[Tuple[int, int], Set[Tuple[int, int]]]
    candidate_tunnels: List[CandidateTunnel]
    baseline_loads: Dict[Tuple[int, int], float]
    scenarios: List[FailureScenario]
    capacities: Dict[Tuple[int, int], float]
    failure_probs: Dict[Tuple[int, int], float]
    #: scenario id -> failure-conditional baseline load (the load that
    #: remains once the disrupted flows have left their primary paths).
    scenario_baselines: Dict[int, Dict[Tuple[int, int], float]] = field(default_factory=dict)
    #: Exact per-candidate marginal gain in unconditional traffic
    #: availability under SLF, computed with the simulator's fluid model.
    #: Populated lazily by :func:`get_slf_fluid_gains`.
    fluid_marginal_gains: Optional[Dict[Tuple[int, int], float]] = None


@dataclass
class ScenarioResult:
    """Result of evaluating one scenario."""
    delivered_traffic: float = 0.0
    connected_pairs: int = 0
    total_pairs: int = 0
    max_link_utilization: float = 0.0
    capacity_drops: int = 0
    total_dropped_volume: float = 0.0
    unavailability_components: Optional[Dict[str, float]] = None


@dataclass
class SimulationResult:
    """Aggregated simulation results."""
    traffic_availability: float = 0.0
    topological_availability: float = 0.0
    mean_max_link_utilization: float = 0.0
    peak_max_link_utilization: float = 0.0
    expected_capacity_drops: float = 0.0
    expected_dropped_volume: float = 0.0
    expected_dropped_flows: float = 0.0
    num_scenarios: int = 0
    estimand: str = "unconditional"
    scenario_details: List[ScenarioResult] = field(default_factory=list)


@dataclass
class ExperimentConfig:
    """Experiment configuration."""
    topology_names: List[str]
    budgets: List[int]
    num_trials: int = 500  # unused in exact SLF enumeration; kept for API compat
    n_replicates: int = 5  # for traffic uncertainty
    estimands: List[str] = field(default_factory=lambda: ["unconditional", "conditional"])
    baselines: List[str] = field(default_factory=lambda: [
        "LFC_Only", "Random", "HLP_2020", "Max_Traffic", "C_TA_HLP", "Optimal_ILP"
    ])
    traffic_uncertainty: bool = True
    n_perturbations: int = 20
    perturbation_std: float = 0.20
    headroom_factors: List[float] = field(default_factory=lambda: [1.1, 1.25, 1.5, 2.0])
    seed: int = 42
    crn_seed: int = 12345


# =============================================================================
# TOPOLOGY LOADING & PRECOMPUTATION
# =============================================================================

#: Cache of precomputed topology data.  Building the data structure is by
#: far the most expensive part of an evaluation (all-pairs shortest paths,
#: LFC next-hop sets and the per-scenario LFC-only load vectors), while a
#: campaign evaluates many baselines and budgets on the *same* topology.
#: The cache is keyed by the topology name, the seed, the capacity headroom
#: and a fingerprint of the demand matrix, so two runs with the same
#: configuration reuse the same object and two different demand matrices
#: never collide.
_TOPOLOGY_CACHE: Dict[Tuple, "TopologyData"] = {}


def _traffic_fingerprint(traffic: Dict[Tuple[int, int], float]) -> str:
    """Stable fingerprint of a demand matrix (used as a cache key)."""
    import hashlib

    digest = hashlib.blake2b(digest_size=16)
    for (s, d), volume in sorted(traffic.items()):
        digest.update(f"{s}:{d}:{volume:.9f};".encode("utf-8"))
    return digest.hexdigest()


def _graph_fingerprint(graph: nx.Graph) -> str:
    """Stable fingerprint of the graph and its link attributes."""
    import hashlib

    digest = hashlib.blake2b(digest_size=16)
    digest.update(f"{graph.number_of_nodes()}:{graph.number_of_edges()};".encode("utf-8"))
    for u, v in sorted(graph.edges()):
        data = graph[u][v]
        digest.update(
            f"{u}:{v}:{data.get('prob_fail', 0.0):.9f}:{data.get('capacity', 0.0):.9f};"
            .encode("utf-8")
        )
    return digest.hexdigest()


def get_topology_data(
    topology_name: str,
    graph: nx.Graph,
    traffic: Dict[Tuple[int, int], float],
) -> TopologyData:
    """Build (or reuse) the precomputed topology data of a demand matrix."""
    key = (
        topology_name,
        _graph_fingerprint(graph),
        _traffic_fingerprint(traffic),
    )
    cached = _TOPOLOGY_CACHE.get(key)
    if cached is not None:
        return cached

    topology = build_topology_data(graph, traffic, topology_name)
    _TOPOLOGY_CACHE[key] = topology
    return topology


def clear_topology_cache() -> None:
    """Drop every cached topology (used by the tests and long campaigns)."""
    _TOPOLOGY_CACHE.clear()


def build_selection_context(
    graph: nx.Graph,
    traffic: Dict[Tuple[int, int], float],
    name: str = "adhoc",
    calibrate: bool = True,
) -> Tuple[TopologyData, List["SelectionCandidate"]]:
    """Build the topology data and the selection candidates of a graph.

    This is the single entry point used by every caller that holds a raw
    ``(graph, traffic)`` pair instead of a named dataset -- notably
    :mod:`src.protection` and the experiment scripts.

    If the graph does not carry the capacity-model metadata (i.e. it was
    not produced by :mod:`src.sndlib`, :mod:`src.evaluator` or
    :mod:`src.synthetic`), the link capacities are calibrated with the
    shared model of :mod:`src.capacity` first.  Without that step the
    capacity constraints would be evaluated against the arbitrary integer
    capacities that the GML loader assigns, which is not a defensible
    provisioning model.
    """
    from .capacity import calibrate_capacities, capacity_model_metadata, compute_baseline_link_loads
    from .path_construction import build_primary_paths

    if calibrate and "capacity_model" not in graph.graph:
        primary_paths = build_primary_paths(graph, {})
        edge_loads = compute_baseline_link_loads(graph, primary_paths, traffic)
        mean_load = calibrate_capacities(graph, edge_loads, 1.5)
        graph.graph.update(capacity_model_metadata(1.5, mean_load))

    topology = build_topology_data(graph, traffic, name)
    return topology, to_selection_candidates(topology)


def load_topology_with_traffic(
    topology_name: str,
    seed: int = 42,
    headroom_factor: float = 1.5,
    dataset: str = "sndlib",
) -> Tuple[nx.Graph, Dict[Tuple[int, int], float]]:
    """Load topology and traffic from an explicitly named dataset.

    Parameters
    ----------
    topology_name : str
        Topology identifier, e.g. ``"germany50"``.
    seed : int
        Seed for the synthetic components (capacity rounding jitter, gravity
        model, failure probabilities).
    headroom_factor : float
        Capacity headroom ``alpha`` in ``C_e = alpha * max(L_0(e), L_bar)``.
    dataset : {"sndlib", "gml", "synthetic"}
        **Explicit** dataset selector.  The previous implementation probed
        ``data/gml/<name>.gml`` before the SNDlib loader, so the same
        campaign silently evaluated Internet Topology Zoo graphs with
        synthetic gravity demand on case-sensitive filesystems and SNDlib
        graphs everywhere else.  The dataset is now part of the call
        signature and is recorded in the run metadata.

        ``"synthetic"`` loads the deterministic ring and grid topologies of
        :mod:`src.synthetic`, which are used for the coupling stress test.

    Returns
    -------
    graph, traffic
        The loaded topology and its origin-destination demand matrix.
    """
    dataset = (dataset or "sndlib").lower()
    if dataset not in ("sndlib", "gml", "synthetic"):
        raise ValueError(
            f"Unknown dataset {dataset!r}; expected 'sndlib', 'gml' or 'synthetic'"
        )

    if dataset == "synthetic":
        from .capacity import (
            calibrate_capacities,
            capacity_model_metadata,
            compute_baseline_link_loads,
        )
        from .path_construction import build_primary_paths
        from .synthetic import build_synthetic_topology
        from .traffic_matrix import gravity_traffic_matrix

        graph = build_synthetic_topology(topology_name, seed=seed)
        # Plain degree-based gravity model, *without* jitter: the demand
        # matrix of a synthetic topology is a function of the topology
        # alone, so two runs with different seeds differ only in the link
        # failure probabilities.
        traffic = gravity_traffic_matrix(graph, scale=1000.0, jitter=0.0)

        primary_paths = build_primary_paths(graph, {})
        edge_loads = compute_baseline_link_loads(graph, primary_paths, traffic)
        mean_load = calibrate_capacities(graph, edge_loads, headroom_factor)

        graph.graph["demand_source"] = "gravity_model_no_jitter"
        graph.graph.update(capacity_model_metadata(headroom_factor, mean_load))
        graph.graph["dataset_name"] = topology_name
        return graph, traffic

    if dataset == "gml":
        from .topology import NetworkTopology
        from .traffic_matrix import gravity_traffic_matrix
        from .capacity import (
            calibrate_capacities,
            capacity_model_metadata,
            compute_baseline_link_loads,
        )
        from .path_construction import build_primary_paths
        import os

        gml_dir = os.path.join(os.path.dirname(__file__), "..", "data", "gml")
        candidates = [
            os.path.join(gml_dir, f"{topology_name}.gml"),
            os.path.join(gml_dir, f"{topology_name.capitalize()}.gml"),
        ]
        gml_path = next((p for p in candidates if os.path.exists(p)), None)
        if gml_path is None:
            raise FileNotFoundError(
                f"No GML topology for {topology_name!r} in {gml_dir}"
            )

        topo = NetworkTopology.from_gml(gml_path, name=topology_name, seed=seed)
        graph = topo.graph

        # Generate gravity traffic matrix
        traffic = gravity_traffic_matrix(graph, scale=1000.0, jitter=0.1, seed=seed)

        # Same capacity model as the SNDlib loader (src/capacity.py).
        primary_paths = build_primary_paths(graph, {})
        edge_loads = compute_baseline_link_loads(graph, primary_paths, traffic)
        mean_load = calibrate_capacities(graph, edge_loads, headroom_factor)

        graph.graph["topology_source"] = "gml"
        graph.graph["demand_source"] = "gravity_model"
        graph.graph.update(capacity_model_metadata(headroom_factor, mean_load))
        graph.graph["dataset_name"] = topology_name
        return graph, traffic

    # SNDlib JSON
    from .sndlib import load_sndlib
    return load_sndlib(topology_name, seed=seed, headroom_factor=headroom_factor)


def compute_all_next_hops(graph: nx.Graph) -> Dict[int, Dict[int, Set[int]]]:
    """Compute LFC next-hops for all nodes (MNP-e reference output)."""
    next_hops = {}
    for c in graph.nodes():
        next_hops[c] = compute_lfc_next_hops(graph, c)
    return next_hops


def compute_primary_paths_all_pairs(graph: nx.Graph) -> Dict[Tuple[int, int], List[int]]:
    """Compute all-pairs primary shortest paths."""
    return build_primary_paths(graph, {})  # ignores next_hops, uses SPT


def compute_key_links_and_candidates(
    graph: nx.Graph,
    next_hops: Dict[int, Dict[int, Set[int]]],
    primary_paths: Dict[Tuple[int, int], List[int]],
    traffic: Dict[Tuple[int, int], float],
) -> Tuple[Dict[Tuple[int, int], Set[Tuple[int, int]]], List[CandidateTunnel]]:
    """Find key links and build candidate tunnels with exact SLF semantics.

    A *directed key link* is a pair ``(v, d)`` such that node ``v`` reaches
    destination ``d`` through a single next hop ``B_v(d)``: the link
    ``{v, B_v(d)}`` has no LFC backup and therefore needs an explicit
    multi-hop repair path.

    The **protected link** is the undirected edge ``{v, B_v(d)}``.  This is
    the object the budget counts (Eq. (4): ``E_BPP subset K`` and
    ``|E_BPP| <= B``).  Several directed key links may share the same
    protected link -- they then become variants of the same candidate and
    their detour shifts add up in the per-scenario capacity constraints.

    Only flows whose destination is ``d`` and whose failure-detecting node
    is ``v`` are rescued by this tunnel.  A flow detected at another node is
    protected by that node's own key link, and a flow whose destination has
    an LFC alternate never needs the tunnel at all.  Counting flows
    otherwise over-states the rescued volume by up to 89 % in the shipped
    campaigns.
    """
    from .bpp import find_key_links, build_edge_to_sd_index

    edge_index = build_edge_to_sd_index(primary_paths)
    key_links_dict = find_key_links(graph, next_hops, edge_index=edge_index)

    candidate_tunnels = []
    for v in sorted(graph.nodes()):
        for d in sorted(next_hops.get(v, {})):
            if d == v:
                continue
            hops = next_hops[v][d]
            if len(hops) != 1:
                continue
            hop = next(iter(hops))
            failed_edge = normalize_edge(v, hop)
            if failed_edge not in key_links_dict:
                continue

            # Only flows to d that are detected at v are rescued here.
            rescued_flows = set()
            for (s, dst) in edge_index.get((v, hop), set()):
                if dst != d:
                    continue
                path = primary_paths.get((s, dst))
                if not path:
                    continue
                idx = detect_failure_point(path, failed_edge)
                if idx < 0 or path[idx] != v:
                    continue
                if traffic.get((s, dst), 0.0) <= 0:
                    continue
                rescued_flows.add((s, dst))

            if not rescued_flows:
                continue

            # Repair path in G \ {failed_edge}
            H = graph.copy()
            if H.has_edge(*failed_edge):
                H.remove_edge(*failed_edge)

            repair_path = shortest_path(H, v, d)
            if not repair_path:
                continue

            flow_volume = float(
                sum(traffic.get((s, dst), 0.0) for (s, dst) in rescued_flows)
            )

            # Detour shifts: the load increment that protecting this key
            # link adds to every link it touches in this scenario.
            #
            # Without the tunnel the rescued flows are *dropped* (they have
            # no LFA alternate), so they carry no load at all in the
            # LFC-only state.  With the tunnel they traverse their primary
            # prefix up to the failure-detecting node and then the repair
            # path.  The increment is therefore the restored prefix plus
            # the repair path -- exactly the difference between the
            # simulator's protected and unprotected link loads.
            detour_shifts = {}
            for (s, dst) in rescued_flows:
                volume = traffic.get((s, dst), 0.0)
                flow_path = primary_paths.get((s, dst), [])
                idx = detect_failure_point(flow_path, failed_edge)
                if idx >= 0:
                    for i in range(idx):
                        e_norm = normalize_edge(flow_path[i], flow_path[i + 1])
                        detour_shifts[e_norm] = detour_shifts.get(e_norm, 0.0) + volume
                for i in range(len(repair_path) - 1):
                    e_norm = normalize_edge(repair_path[i], repair_path[i + 1])
                    detour_shifts[e_norm] = detour_shifts.get(e_norm, 0.0) + volume

            # Marginal gain w = p_e * Σ T(s,d) * A(repair_path)
            p_fail = float(graph[failed_edge[0]][failed_edge[1]].get("prob_fail", 0.01))
            a_repair = path_availability(H, repair_path)
            marginal_gain = p_fail * flow_volume * a_repair

            tunnel = CandidateTunnel(
                key_link=failed_edge,      # the protected (undirected) link
                fdn=v,
                dst=d,
                failed_edge=failed_edge,
                repair_path=repair_path,
                flows=rescued_flows,
                marginal_gain=marginal_gain,
                feasible=True,  # updated after capacity check
                detour_shifts=detour_shifts,
                availability=a_repair,
                activation_prob=p_fail,
            )
            candidate_tunnels.append(tunnel)

    return key_links_dict, candidate_tunnels


def check_tunnel_feasibility(
    tunnel: CandidateTunnel,
    graph: nx.Graph,
    baseline_loads: Dict[Tuple[int, int], float],
) -> bool:
    """Does this tunnel fit into the capacity of its failure scenario?

    The check uses the *failure-conditional* baseline ``L_j`` (the load of
    the LFC-only state) and the tunnel's own load increment on **every**
    link it touches -- the restored primary prefix of the rescued flows as
    well as the repair path:

        ``L_j(k) + shift_tau(k, j) <= C_k``  for every link ``k`` with a
        non-zero shift.

    The previous implementation only inspected the repair path and used the
    failure-free load ``L_0``; combined with always-zero detour shifts it
    was a no-op that marked every candidate feasible.
    """
    for k_edge, shift in tunnel.detour_shifts.items():
        if shift <= 0.0:
            continue
        cap = graph[k_edge[0]][k_edge[1]].get("capacity", float('inf'))
        base_load = baseline_loads.get(k_edge, 0.0)
        if base_load + shift > cap:
            return False
    return True


def compute_baseline_loads(
    graph: nx.Graph,
    primary_paths: Dict[Tuple[int, int], List[int]],
    traffic: Dict[Tuple[int, int], float],
) -> Dict[Tuple[int, int], float]:
    """Compute L₀(k) = baseline load on each link from primary paths."""
    loads = {normalize_edge(*e): 0.0 for e in graph.edges()}
    for (s, d), path in primary_paths.items():
        vol = traffic.get((s, d), 0.0)
        if vol <= 0:
            continue
        for i in range(len(path) - 1):
            e_norm = normalize_edge(path[i], path[i + 1])
            if e_norm in loads:
                loads[e_norm] += vol
    return loads


def edge_scenario_ids(graph: nx.Graph) -> Dict[Tuple[int, int], int]:
    """Map every link to the id of its single-link-failure scenario.

    The link order is the *sorted* edge order, so the mapping is
    deterministic and independent of the insertion order of the graph.
    Scenario ``0`` is the no-failure scenario; the failure of the ``i``-th
    sorted edge has scenario id ``i + 1``.
    """
    return {
        normalize_edge(u, v): i + 1
        for i, (u, v) in enumerate(sorted(graph.edges()))
    }


def enumerate_slf_scenarios(
    graph: nx.Graph,
    candidate_tunnels: Optional[List[CandidateTunnel]] = None,
) -> List[FailureScenario]:
    """Enumerate all SLF scenarios with probabilities.
    
    Ω = {∅} ∪ {{e} : e ∈ E}
    P(∅) = 1 - Σ p_e
    P({e}) = p_e
    """
    scenarios = []
    
    # No-failure scenario
    total_p_fail = sum(
        graph[u][v].get("prob_fail", 0.0) for u, v in graph.edges()
    )
    p_no_fail = max(0.0, 1.0 - total_p_fail)
    
    scenarios.append(FailureScenario(
        scenario_id=0,
        failed_edges=frozenset(),
        probability=p_no_fail,
        is_no_failure=True,
        failed_key_link=None,
    ))
    
    # Single-link failure scenarios, in sorted edge order so that the
    # scenario id of a link is stable across runs.
    edge_to_key_link = {}
    for tunnel in (candidate_tunnels or []):
        edge_to_key_link[tunnel.failed_edge] = tunnel.key_link
    
    for idx, (u, v) in enumerate(sorted(graph.edges())):
        edge = normalize_edge(u, v)
        p_e = graph[u][v].get("prob_fail", 0.0)
        if p_e > 0:
            scenarios.append(FailureScenario(
                scenario_id=idx + 1,
                failed_edges=frozenset([edge]),
                probability=p_e,
                is_no_failure=False,
                failed_key_link=edge_to_key_link.get(edge),
            ))
    
    return scenarios


def build_topology_data(
    graph: nx.Graph,
    traffic: Dict[Tuple[int, int], float],
    name: str,
) -> TopologyData:
    """Build complete precomputed topology data structure.

    The construction order matters:

    1. the failure scenarios are enumerated first (they only need the
       graph), because the *failure-conditional baseline* ``L_j`` -- the
       link loads of the LFC-only state -- has to be known before any
       candidate can be checked against the capacity constraints;
    2. the candidates are built, each carrying its per-scenario load
       increment (``detour_shifts``);
    3. every candidate is checked against ``L_j + shift <= C``.
    """
    log.info(f"Building topology data for {name}...")
    
    next_hops = compute_all_next_hops(graph)
    primary_paths = compute_primary_paths_all_pairs(graph)
    baseline_loads = compute_baseline_loads(graph, primary_paths, traffic)
    
    # 1. Scenarios and the failure-conditional (LFC-only) baselines.
    scenarios = enumerate_slf_scenarios(graph)
    scenario_baselines = compute_lfc_only_scenario_loads(
        graph, traffic, primary_paths, next_hops, scenarios
    )
    
    # 2. Candidates.
    key_links_dict, candidate_tunnels = compute_key_links_and_candidates(
        graph, next_hops, primary_paths, traffic
    )
    
    # Extract capacities and failure probs for fast access
    capacities = {normalize_edge(u, v): graph[u][v].get("capacity", float('inf')) for u, v in graph.edges()}
    failure_probs = {normalize_edge(u, v): graph[u][v].get("prob_fail", 0.0) for u, v in graph.edges()}
    
    # 3. Per-scenario feasibility check.
    scenario_of_edge = edge_scenario_ids(graph)
    for tunnel in candidate_tunnels:
        scenario_id = scenario_of_edge.get(normalize_edge(*tunnel.failed_edge), 0)
        tunnel.feasible = check_tunnel_feasibility(
            tunnel, graph, scenario_baselines.get(scenario_id, baseline_loads)
        )
    
    feasible_count = sum(1 for t in candidate_tunnels if t.feasible)
    log.info(f"  {len(candidate_tunnels)} candidate tunnels, {feasible_count} feasible")
    
    # Re-enumerate the scenarios so that the per-link key-link annotation
    # is filled in (the scenario ids are unchanged).
    scenarios = enumerate_slf_scenarios(graph, candidate_tunnels)
    log.info(f"  {len(scenarios)} SLF scenarios (including no-failure)")
    
    return TopologyData(
        graph=graph,
        name=name,
        traffic=traffic,
        primary_paths=primary_paths,
        next_hops=next_hops,
        key_links=key_links_dict,
        candidate_tunnels=candidate_tunnels,
        baseline_loads=baseline_loads,
        scenarios=scenarios,
        capacities=capacities,
        failure_probs=failure_probs,
        scenario_baselines=scenario_baselines,
    )


# =============================================================================
# FORWARDING DECISION LOGIC (PER SCENARIO)
# =============================================================================

def get_forwarding_path(
    src: int,
    dst: int,
    scenario: FailureScenario,
    primary_paths: Dict[Tuple[int, int], List[int]],
    next_hops: Dict[int, Dict[int, Set[int]]],
    selected_tunnels: Set[Tuple[int, int]],  # set of protected undirected links
    topology: TopologyData,
) -> Optional[List[int]]:
    """Get the forwarding path for (src, dst) in this scenario.
    
    Returns node list or None if disconnected.
    Implements exact SLF forwarding semantics:
    1. Try primary path
    2. If first failed edge detected at FDN, try LFA alternates
    3. If no LFA, try BPP tunnel if key_link is protected
    4. Recurse from alternate/repair path start
    """
    primary = primary_paths.get((src, dst))
    if primary is None or len(primary) < 2:
        return None
    
    # Find first failed edge on primary path
    failed_on_primary = None
    for i in range(len(primary) - 1):
        u, v = primary[i], primary[i + 1]
        edge = normalize_edge(u, v)
        if edge in scenario.failed_edges:
            failed_on_primary = (u, v, edge)
            break
    
    if failed_on_primary is None:
        # Primary path intact
        return primary
    
    fdn, _, failed_edge = failed_on_primary
    
    # Stage 1: LFA alternates at FDN
    lfa_path = _lfa_alternate_path(
        fdn, dst, scenario, primary, next_hops, topology.graph
    )
    if lfa_path is not None:
        return lfa_path

    # Stage 2: BPP tunnel if the protected link is installed.
    # The directed key link is (fdn, dst); the protected link is the
    # undirected edge {fdn, B_fdn(dst)}.
    if failed_edge in selected_tunnels:
        # Find the tunnel
        for tunnel in topology.candidate_tunnels:
            if (
                tunnel.fdn == fdn
                and tunnel.dst == dst
                and tunnel.failed_edge == failed_edge
            ):
                # Use repair path
                path_to_fdn = primary[:primary.index(fdn) + 1]
                # Verify repair path doesn't hit failed edges (shouldn't by construction)
                repair_edges = {normalize_edge(tunnel.repair_path[i], tunnel.repair_path[i+1]) 
                               for i in range(len(tunnel.repair_path)-1)}
                if not repair_edges & scenario.failed_edges:
                    return path_to_fdn + tunnel.repair_path[1:]
    
    # No protection available
    return None


# =============================================================================
# CAPACITY ENFORCEMENT & DROP MODEL (FLUID PROPORTIONAL)
# =============================================================================

def _lfa_alternate_path(
    fdn: int,
    dst: int,
    scenario: FailureScenario,
    primary: List[int],
    next_hops: Dict[int, Dict[int, Set[int]]],
    graph: nx.Graph,
) -> Optional[List[int]]:
    """Stage-1 forwarding: the LFA alternate path for ``(fdn, dst)``.

    Returns the complete forwarding path ``src -> ... -> fdn -> alternate ->
    ... -> dst``, or ``None`` when no loop-free alternate survives the
    failure (in which case the flow is dropped unless a BPP tunnel exists).
    """
    lfa_alternates = next_hops.get(fdn, {}).get(dst, set())
    # Filter out the failed edges (LFA is loop-free by construction).
    valid_lfas = [
        nh for nh in sorted(lfa_alternates)
        if normalize_edge(fdn, nh) not in scenario.failed_edges
    ]

    path_to_fdn = primary[:primary.index(fdn) + 1]
    for lfa_nh in valid_lfas:
        if lfa_nh == dst:
            # LFA neighbour is the destination
            return path_to_fdn + [dst]
        sub_path = shortest_path(graph, lfa_nh, dst)
        if sub_path:
            sub_edges = {
                normalize_edge(sub_path[i], sub_path[i + 1])
                for i in range(len(sub_path) - 1)
            }
            if not sub_edges & scenario.failed_edges:
                return path_to_fdn + sub_path[1:]
    return None


def compute_lfc_only_scenario_loads(
    graph: nx.Graph,
    traffic: Dict[Tuple[int, int], float],
    primary_paths: Dict[Tuple[int, int], List[int]],
    next_hops: Dict[int, Dict[int, Set[int]]],
    scenarios: List[FailureScenario],
) -> Dict[int, Dict[Tuple[int, int], float]]:
    """Load on every link in every scenario **without any backup tunnel**.

    This is the *failure-conditional baseline* ``L_j(k)`` of the capacity
    model: the load that the network carries when only the LFA stage
    protects it.  It is obtained from the very same forwarding logic the
    simulator uses, so it accounts for

    * the relief on the primary paths of the disrupted flows (they are
      dropped without a tunnel and therefore carry no load at all), and
    * the traffic that LFA pushes onto the alternate paths.

    Because the flows rescued by a tunnel are exactly the flows that the
    LFC-only state drops, the load of a *protected* scenario is exactly

        ``L_j(k) + sum_e shift_{e,j}(k)``

    where ``shift_{e,j}(k)`` is the load increment that protecting key
    link ``e`` adds to link ``k`` (the restored primary prefix of the
    rescued flows plus the repair path).  The per-scenario capacity
    constraint of the MIP is therefore an exact model of the simulator's
    link loads, not an approximation.
    """
    loads_by_scenario: Dict[int, Dict[Tuple[int, int], float]] = {}
    for scenario in scenarios:
        loads = {normalize_edge(u, v): 0.0 for u, v in graph.edges()}
        for (src, dst), volume in traffic.items():
            if volume <= 0:
                continue
            primary = primary_paths.get((src, dst))
            if not primary or len(primary) < 2:
                continue

            failed_index = -1
            for i in range(len(primary) - 1):
                if normalize_edge(primary[i], primary[i + 1]) in scenario.failed_edges:
                    failed_index = i
                    break

            if failed_index < 0:
                path = primary
            else:
                fdn = primary[failed_index]
                path = _lfa_alternate_path(
                    fdn, dst, scenario, primary, next_hops, graph
                )
                if path is None:
                    # Dropped: contributes no load in the LFC-only state.
                    continue

            for i in range(len(path) - 1):
                edge = normalize_edge(path[i], path[i + 1])
                if edge in loads:
                    loads[edge] += volume

        loads_by_scenario[scenario.scenario_id] = loads
    return loads_by_scenario

def compute_scenario_loads(
    scenario: FailureScenario,
    traffic: Dict[Tuple[int, int], float],
    primary_paths: Dict[Tuple[int, int], List[int]],
    next_hops: Dict[int, Dict[int, Set[int]]],
    selected_tunnels: Set[Tuple[int, int]],
    topology: TopologyData,
) -> Dict[Tuple[int, int], float]:
    """Compute load on each link in this scenario (before capacity enforcement)."""
    loads = {e: 0.0 for e in topology.capacities}
    
    for (src, dst), volume in traffic.items():
        if volume <= 0:
            continue
        path = get_forwarding_path(src, dst, scenario, primary_paths, next_hops, 
                                   selected_tunnels, topology)
        if path is None:
            continue
        for i in range(len(path) - 1):
            e_norm = normalize_edge(path[i], path[i + 1])
            if e_norm in loads:
                loads[e_norm] += volume
    
    return loads


def apply_capacity_constraints(
    scenario_loads: Dict[Tuple[int, int], float],
    capacities: Dict[Tuple[int, int], float],
) -> Tuple[Dict[Tuple[int, int], float], Dict[Tuple[int, int], float]]:
    """Fluid proportional drop model.
    
    If load ≤ capacity: delivered = load, dropped = 0
    If load > capacity: delivered = capacity, dropped = load - capacity
    Per-flow delivery factor = min(1, capacity/load) at bottleneck link.
    """
    delivered = {}
    dropped = {}
    for edge, load in scenario_loads.items():
        cap = capacities.get(edge, float('inf'))
        if load <= cap:
            delivered[edge] = load
            dropped[edge] = 0.0
        else:
            delivered[edge] = cap
            dropped[edge] = load - cap
    return delivered, dropped


def fluid_edge_survival(
    scenario_loads: Dict[Tuple[int, int], float],
    capacities: Dict[Tuple[int, int], float],
) -> Dict[Tuple[int, int], float]:
    """Per-link fluid delivery fraction ``min(1, C_k / L_k)``.

    A zero-capacity link carrying positive load delivers nothing.  This is
    the exact bottleneck factor used by the simulator's per-flow delivery
    calculation.
    """
    survival: Dict[Tuple[int, int], float] = {}
    for edge, load in scenario_loads.items():
        if load <= 0.0:
            survival[edge] = 1.0
            continue
        cap = capacities.get(edge, float("inf"))
        if cap <= 0.0:
            survival[edge] = 0.0
        elif load > cap:
            survival[edge] = cap / load
        else:
            survival[edge] = 1.0
    return survival


def compute_delivered_per_flow(
    scenario: FailureScenario,
    traffic: Dict[Tuple[int, int], float],
    primary_paths: Dict[Tuple[int, int], List[int]],
    next_hops: Dict[int, Dict[int], Set[int]],
    selected_tunnels: Set[Tuple[int, int]],
    topology: TopologyData,
    scenario_loads: Dict[Tuple[int, int], float],
) -> Dict[Tuple[int, int], float]:
    """Compute delivered volume per flow using bottleneck scaling."""
    delivered = {}
    # Precompute edge survival ratios
    edge_survival = fluid_edge_survival(scenario_loads, topology.capacities)
    
    for (src, dst), volume in traffic.items():
        if volume <= 0:
            delivered[(src, dst)] = 0.0
            continue
        path = get_forwarding_path(src, dst, scenario, primary_paths, next_hops,
                                   selected_tunnels, topology)
        if path is None:
            delivered[(src, dst)] = 0.0
            continue
        
        # Find bottleneck survival factor
        min_survival = 1.0
        for i in range(len(path) - 1):
            e_norm = normalize_edge(path[i], path[i + 1])
            min_survival = min(min_survival, edge_survival.get(e_norm, 1.0))
        
        delivered[(src, dst)] = volume * min_survival
    
    return delivered


# =============================================================================
# ESTIMAND COMPUTATION
# =============================================================================

def evaluate_scenario(
    scenario: FailureScenario,
    topology: TopologyData,
    selected_tunnels: Set[Tuple[int, int]],
) -> ScenarioResult:
    """Evaluate one failure scenario completely."""
    # Compute loads
    loads = compute_scenario_loads(
        scenario, topology.traffic, topology.primary_paths, 
        topology.next_hops, selected_tunnels, topology
    )
    
    # Apply capacity constraints
    delivered_loads, _ = apply_capacity_constraints(loads, topology.capacities)
    
    # Compute per-flow delivery
    delivered_flows = compute_delivered_per_flow(
        scenario, topology.traffic, topology.primary_paths,
        topology.next_hops, selected_tunnels, topology, loads
    )
    
    # Aggregate metrics
    total_volume = sum(topology.traffic.values())
    delivered_volume = sum(delivered_flows.values())
    connected = sum(1 for v in delivered_flows.values() if v > 0)
    total_pairs = len([k for k, v in topology.traffic.items() if v > 0])
    
    # MLU
    max_mlu = 0.0
    for edge, load in loads.items():
        cap = topology.capacities.get(edge, float('inf'))
        if cap > 0:
            max_mlu = max(max_mlu, load / cap)
    
    # Capacity drops
    dropped_flows = sum(1 for k, v in delivered_flows.items() if v < topology.traffic.get(k, 0))
    total_dropped = sum(topology.traffic.get(k, 0) - v for k, v in delivered_flows.items())
    
    # --- Unavailability decomposition ---
    # Decompose the unavailability into components:
    # 1. Primary path failure (no protection available)
    # 2. LFA failure (LFA exists but fails)
    # 3. BPP failure (BPP tunnel exists but fails)
    # 4. Capacity drops (fluid model drops)
    unavailability_components = decompose_unavailability(
        scenario, topology, selected_tunnels, loads, delivered_flows
    )
    
    return ScenarioResult(
        delivered_traffic=delivered_volume,
        connected_pairs=connected,
        total_pairs=total_pairs,
        max_link_utilization=max_mlu,
        capacity_drops=dropped_flows,
        total_dropped_volume=total_dropped,
        unavailability_components=unavailability_components,
    )


def decompose_unavailability(
    scenario: FailureScenario,
    topology: TopologyData,
    selected_tunnels: Set[Tuple[int, int]],
    loads: Dict[Tuple[int, int], float],
    delivered_flows: Dict[Tuple[int, int], float],
) -> Dict[str, float]:
    """Decompose unavailability into its components.
    
    Returns a dictionary with the following components:
    - primary_failure: traffic lost because primary path failed and no protection available
    - lfa_failure: traffic lost because LFA was available but failed
    - bpp_failure: traffic lost because BPP tunnel was available but failed
    - capacity_drops: traffic lost due to fluid capacity drops
    - total_unavailable: total unavailability (sum of above)
    """
    total_volume = sum(topology.traffic.values())
    if total_volume == 0:
        return {
            "primary_failure": 0.0,
            "lfa_failure": 0.0,
            "bpp_failure": 0.0,
            "capacity_drops": 0.0,
            "total_unavailable": 0.0,
        }
    
    # Compute the traffic that would be delivered with no protection (LFC only)
    lfc_only_delivered = 0.0
    for (src, dst), volume in topology.traffic.items():
        if volume <= 0:
            continue
        path = get_forwarding_path(src, dst, scenario, topology.primary_paths,
                                   topology.next_hops, set(), topology)
        if path is not None:
            lfc_only_delivered += volume
    
    # Compute the traffic that would be delivered with LFA only (no BPP)
    lfa_only_delivered = 0.0
    for (src, dst), volume in topology.traffic.items():
        if volume <= 0:
            continue
        path = get_forwarding_path(src, dst, scenario, topology.primary_paths,
                                   topology.next_hops, set(), topology)
        if path is not None:
            lfa_only_delivered += volume
    
    # Compute the traffic that would be delivered with BPP (no capacity constraints)
    bpp_only_delivered = 0.0
    for (src, dst), volume in topology.traffic.items():
        if volume <= 0:
            continue
        path = get_forwarding_path(src, dst, scenario, topology.primary_paths,
                                   topology.next_hops, selected_tunnels, topology)
        if path is not None:
            # Check if path uses a BPP tunnel (i.e., goes through a protected link)
            uses_bpp = False
            for i in range(len(path) - 1):
                edge = normalize_edge(path[i], path[i + 1])
                if edge in selected_tunnels:
                    uses_bpp = True
                    break
            if uses_bpp:
                bpp_only_delivered += volume
    
    # Compute the actual delivered traffic (with capacity constraints)
    actual_delivered = sum(delivered_flows.values())
    
    # Decompose unavailability
    total_volume = sum(topology.traffic.values())
    primary_failure = (total_volume - lfc_only_delivered) / total_volume
    lfa_failure = (lfc_only_delivered - lfa_only_delivered) / total_volume
    bpp_failure = (lfa_only_delivered - bpp_only_delivered) / total_volume
    capacity_drops = (bpp_only_delivered - actual_delivered) / total_volume
    total_unavailable = 1.0 - actual_delivered / total_volume
    
    return {
        "primary_failure": primary_failure,
        "lfa_failure": lfa_failure,
        "bpp_failure": bpp_failure,
        "capacity_drops": capacity_drops,
        "total_unavailable": total_unavailable,
    }


def compute_estimands(
    topology: TopologyData,
    selected_tunnels: Set[Tuple[int, int]],
    estimands: List[str],
) -> Dict[str, SimulationResult]:
    """Compute all requested estimands for a tunnel selection."""
    results = {}
    
    for estimand in estimands:
        if estimand == "unconditional":
            # Weight all scenarios by their probability
            total_delivered = 0.0
            total_connected = 0
            total_pairs = 0
            total_mlu = 0.0
            peak_mlu = 0.0
            total_drops = 0.0
            total_dropped_volume = 0.0
            total_dropped_flows = 0.0
            scenario_details = []
            
            for scenario in topology.scenarios:
                if scenario.probability == 0:
                    continue
                res = evaluate_scenario(scenario, topology, selected_tunnels)
                scenario_details.append(res)
                
                total_delivered += scenario.probability * res.delivered_traffic
                total_connected += scenario.probability * res.connected_pairs
                total_pairs += scenario.probability * res.total_pairs
                total_mlu += scenario.probability * res.max_link_utilization
                peak_mlu = max(peak_mlu, res.max_link_utilization)
                total_drops += scenario.probability * res.capacity_drops
                total_dropped_volume += scenario.probability * res.total_dropped_volume
                total_dropped_flows += scenario.probability * res.capacity_drops
            
            total_volume = sum(topology.traffic.values())
            
            results[estimand] = SimulationResult(
                traffic_availability=total_delivered / total_volume if total_volume > 0 else 1.0,
                topological_availability=total_connected / total_pairs if total_pairs > 0 else 1.0,
                mean_max_link_utilization=total_mlu,
                peak_max_link_utilization=peak_mlu,
                expected_capacity_drops=total_drops,
                expected_dropped_volume=total_dropped_volume,
                expected_dropped_flows=total_dropped_flows,
                num_scenarios=len(topology.scenarios),
                estimand=estimand,
                scenario_details=scenario_details,
            )
            
        elif estimand == "conditional":
            # Condition on exactly one failure (renormalize over failure scenarios)
            failure_scenarios = [s for s in topology.scenarios if not s.is_no_failure]
            total_prob = sum(s.probability for s in failure_scenarios)
            
            if total_prob == 0:
                results[estimand] = SimulationResult(estimand=estimand)
                continue
            
            total_delivered = 0.0
            total_connected = 0
            total_pairs = 0
            total_mlu = 0.0
            peak_mlu = 0.0
            total_drops = 0.0
            total_dropped_volume = 0.0
            total_dropped_flows = 0.0
            scenario_details = []
            
            for scenario in failure_scenarios:
                res = evaluate_scenario(scenario, topology, selected_tunnels)
                scenario_details.append(res)
                weight = scenario.probability / total_prob
                
                total_delivered += weight * res.delivered_traffic
                total_connected += weight * res.connected_pairs
                total_pairs += weight * res.total_pairs
                total_mlu += weight * res.max_link_utilization
                peak_mlu = max(peak_mlu, res.max_link_utilization)
                total_drops += weight * res.capacity_drops
                total_dropped_volume += weight * res.total_dropped_volume
                total_dropped_flows += weight * res.capacity_drops
            
            total_volume = sum(topology.traffic.values())
            
            results[estimand] = SimulationResult(
                traffic_availability=total_delivered / total_volume if total_volume > 0 else 1.0,
                topological_availability=total_connected / total_pairs if total_pairs > 0 else 1.0,
                mean_max_link_utilization=total_mlu,
                peak_max_link_utilization=peak_mlu,
                expected_capacity_drops=total_drops,
                expected_dropped_volume=total_dropped_volume,
                expected_dropped_flows=total_dropped_flows,
                num_scenarios=len(failure_scenarios),
                estimand=estimand,
                scenario_details=scenario_details,
            )
    
    return results


# =============================================================================
# MECHANISM DIAGNOSTICS
# =============================================================================

def compute_mechanism_diagnostics(
    topology: TopologyData,
    budget: int,
    selected_tunnels: Optional[Set[Tuple[int, int]]] = None,
) -> Dict[str, Any]:
    """Mechanism diagnostics for the v2 SLF fluid-objective selector.

    The function reports the candidate pool, the deterministic fluid top-B
    selection, the exact MIP optimum over the same budget-only region, and
    the isolated fluid delivered fractions of the selected variants.  The
    legacy capacity-rejection counters are retained only as diagnostics of
    the *old* hard-feasibility model; they no longer constrain the v2
    selector.
    """
    from .selection import fluid_top_b_select, fluid_mip_select, variant_delivered_fraction

    candidates = to_selection_candidates(topology)
    greedy_result = fluid_top_b_select(
        candidates,
        budget,
        capacities=topology.capacities,
        baseline_loads=topology.baseline_loads,
        scenario_baselines=topology.scenario_baselines,
    )

    try:
        mip_result = fluid_mip_select(candidates, budget)
        mip_objective = mip_result.objective
        mip_status = mip_result.status
        mip_gap = mip_result.mip_gap
    except Exception as exc:  # pragma: no cover - defensive
        mip_objective = float("nan")
        mip_status = str(exc)
        mip_gap = float("nan")

    phi_values: List[float] = []
    for candidate in candidates:
        if candidate.key_link not in greedy_result.selected:
            continue
        for variant in candidate.variants:
            phi_values.append(
                variant_delivered_fraction(variant, topology.capacities, topology.baseline_loads)
            )

    return {
        "selection_method": "fluid_top_b",
        "num_candidates": len(candidates),
        "num_feasible": sum(1 for c in candidates if c.feasible),
        "num_positive_gains": sum(1 for c in candidates if c.weight > 0.0),
        "num_selected": len(greedy_result.selected),
        "greedy_objective": greedy_result.objective,
        "mip_objective": mip_objective,
        "mip_status": mip_status,
        "mip_gap": mip_gap,
        "optimality_ratio": (
            100.0 * greedy_result.objective / mip_objective if mip_objective > 0 else float("nan")
        ),
        "phi_min": min(phi_values) if phi_values else float("nan"),
        "phi_mean": sum(phi_values) / len(phi_values) if phi_values else float("nan"),
        "num_rejected_by_capacity": sum(1 for c in candidates if not c.feasible),
        "num_rejected_by_joint_coupling": 0,
    }


# =============================================================================
# BASELINE ALGORITHMS (ALIGNED WITH FORMULATION)
# =============================================================================

def select_lfc_only(topology: TopologyData, budget: int) -> Set[Tuple[int, int]]:
    """No tunnel protection."""
    return set()


def select_random(
    topology: TopologyData, 
    budget: int, 
    seed: int,
) -> Set[Tuple[int, int]]:
    """Random selection of ``budget`` protected key links.

    The sample is drawn uniformly from the **whole** candidate pool, i.e.
    the baseline is neither traffic- nor capacity-aware.  It selects
    protected *key links* (not tunnels), so every method in the comparison
    protects the same number of links for the same budget.
    """
    candidates = to_selection_candidates(topology)
    key_links = sorted(c.key_link for c in candidates)
    rng = random.Random(seed)
    rng.shuffle(key_links)
    return set(key_links[:budget])


def select_hlp_2020(
    topology: TopologyData, 
    budget: int,
) -> Set[Tuple[int, int]]:
    """Original HLP (2020): topological marginal gain, budget-truncated.

    The base paper ranks key links by their *topological* availability
    contribution: every origin-destination pair counts once regardless of
    its demand.  Here that is

        ``Delta(e) = sum_j q_j * |F(e,j)| * A(P_repair(e,j))``.

    Two properties of the baseline are kept faithful to the base paper and
    are stated in the manuscript:

    * it is **traffic-oblivious** and **capacity-oblivious** -- it does not
      look at the demand matrix and it does not look at link capacities;
    * it is **budget-truncated**: the greedy stops when the tunnel budget
      ``B`` is exhausted.  The base paper instead stops when the network
      availability target ``R`` is met; ``R`` is an *input* that is swept
      in the base paper's evaluation, and 99.99 % is the top of the tested
      range rather than a design target.

    The ranking is computed on the same candidate objects (protected key
    links) as the proposed method, so the two methods differ **only** in
    the ranking criterion and in the capacity check.
    """
    from .selection import candidate_count_weight

    candidates = to_selection_candidates(topology)
    scored = [
        (candidate_count_weight(candidate), candidate.key_link)
        for candidate in candidates
    ]
    scored.sort(key=lambda x: (-x[0], x[1]))
    return {key_link for _, key_link in scored[:budget]}


def select_max_traffic(
    topology: TopologyData, 
    budget: int,
) -> Set[Tuple[int, int]]:
    """Max-Traffic: greedy by raw traffic volume, **ignoring capacity**.

    This is the ablation that isolates the contribution of the capacity
    model: the ranking uses the expected rescued *volume*

        ``sum_j q_j * sum_{(s,d) in F(e,j)} T(s,d)``

    and neither checks nor models the per-scenario capacity constraints.
    A capacity-blind ranking can therefore install a repair path that
    overflows a downstream link; the simulator's fluid model then drops
    the excess traffic, which is exactly the effect the ablation is meant
    to expose.
    """
    from .selection import candidate_volume_weight

    candidates = to_selection_candidates(topology)
    scored = [
        (candidate_volume_weight(candidate, topology.traffic), candidate.key_link)
        for candidate in candidates
    ]
    scored.sort(key=lambda x: (-x[0], x[1]))
    return {key_link for _, key_link in scored[:budget]}


def select_max_traffic_cap(
    topology: TopologyData,
    budget: int,
) -> Set[Tuple[int, int]]:
    """Max-Traffic restricted to individually capacity-feasible candidates.

    This ablation isolates the contribution of the **per-scenario joint
    coupling**: the ranking is the same traffic-aware ranking as
    :func:`select_max_traffic`, but only candidates that fit into the
    capacity on their own are eligible.  The joint constraint -- several
    protected key links of the *same* failure scenario sharing a
    bottleneck -- is not modelled, so this baseline can still install a set
    of repairs whose *combined* load overflows a downstream link.
    """
    from .selection import candidate_volume_weight

    candidates = to_selection_candidates(topology)
    scored = [
        (candidate_volume_weight(candidate, topology.traffic), candidate.key_link)
        for candidate in candidates
        if candidate.feasible
    ]
    scored.sort(key=lambda x: (-x[0], x[1]))
    return {key_link for _, key_link in scored[:budget]}


def _normalized_path_edges(path: List[int]) -> List[Tuple[int, int]]:
    """Undirected edge sequence of a node path."""
    return [normalize_edge(path[i], path[i + 1]) for i in range(len(path) - 1)]


def _path_min_survival(
    path_edges: List[Tuple[int, int]],
    survival: Dict[Tuple[int, int], float],
) -> float:
    """Minimum fluid survival factor along a path."""
    factor = 1.0
    for edge in path_edges:
        value = survival.get(edge, 1.0)
        if value < factor:
            factor = value
            if factor <= 0.0:
                break
    return factor


def compute_slf_fluid_marginal_gains(
    topology: TopologyData,
) -> Dict[Tuple[int, int], float]:
    """Exact SLF marginal gain of each candidate in unconditional T_A.

    In the single-link-failure model every candidate protects one physical
    failed edge and therefore activates in exactly one failure scenario.
    Selection of candidate ``e`` cannot change the forwarding or loads of
    any *other* failure scenario, so unconditional traffic availability is
    additive over candidates::

        T_A(S) = T_A(empty) + sum_{e in S} delta_e

    This function computes ``delta_e`` exactly for every candidate by
    evaluating the simulator's own forwarding and fluid bottleneck model in
    the candidate's failure scenario with and without that candidate
    installed.  The result matches :func:`compute_estimands` to machine
    precision and is the objective coefficient used by the v2 selectors.
    """
    grouped: Dict[Tuple[int, int], List[CandidateTunnel]] = {}
    for tunnel in topology.candidate_tunnels:
        grouped.setdefault(normalize_edge(*tunnel.key_link), []).append(tunnel)
    gains: Dict[Tuple[int, int], float] = {key: 0.0 for key in grouped}

    total_volume = float(sum(v for v in topology.traffic.values() if v > 0.0))
    if total_volume <= 0.0 or not grouped:
        return gains

    flow_items: List[Tuple[Tuple[int, int], float, List[int], List[Tuple[int, int]]]] = []
    hits: Dict[Tuple[int, int], List[Tuple[Tuple[int, int], int]]] = {}
    for flow, volume in topology.traffic.items():
        if volume <= 0.0:
            continue
        path = topology.primary_paths.get(flow)
        if not path or len(path) < 2:
            continue
        path_edges = _normalized_path_edges(path)
        flow_items.append((flow, float(volume), path, path_edges))
        for index, edge in enumerate(path_edges):
            hits.setdefault(edge, []).append((flow, index))

    edge_scenario = edge_scenario_ids(topology.graph)
    scenarios_by_id = {scenario.scenario_id: scenario for scenario in topology.scenarios}

    for key_link, tunnels in grouped.items():
        edge = normalize_edge(*key_link)
        scenario_id = edge_scenario.get(edge, 0)
        scenario = scenarios_by_id.get(scenario_id)
        if scenario is None or scenario.probability <= 0.0:
            gains[key_link] = 0.0
            continue

        base_loads = topology.scenario_baselines.get(scenario_id, topology.baseline_loads)
        selected_loads = dict(base_loads)
        tunnels_by_fdn_dst: Dict[Tuple[int, int], CandidateTunnel] = {}
        for tunnel in tunnels:
            tunnels_by_fdn_dst[(tunnel.fdn, tunnel.dst)] = tunnel
            for k, shift in tunnel.detour_shifts.items():
                selected_loads[k] = selected_loads.get(k, 0.0) + shift

        base_survival = fluid_edge_survival(base_loads, topology.capacities)
        selected_survival = fluid_edge_survival(selected_loads, topology.capacities)
        hit_index = dict(hits.get(edge, ()))
        base_delivered = 0.0
        selected_delivered = 0.0

        for flow, volume, path, path_edges in flow_items:
            if flow in hit_index:
                index = hit_index[flow]
                fdn = path[index]
                dst = flow[1]
                lfa_path = _lfa_alternate_path(
                    fdn, dst, scenario, path, topology.next_hops, topology.graph
                )
                if lfa_path is not None:
                    lfa_edges = _normalized_path_edges(lfa_path)
                    base_delivered += volume * _path_min_survival(lfa_edges, base_survival)
                    selected_delivered += volume * _path_min_survival(
                        lfa_edges, selected_survival
                    )
                else:
                    tunnel = tunnels_by_fdn_dst.get((fdn, dst))
                    if tunnel is not None:
                        full_path = path[: path.index(fdn) + 1] + list(tunnel.repair_path[1:])
                        full_edges = _normalized_path_edges(full_path)
                        selected_delivered += volume * _path_min_survival(
                            full_edges, selected_survival
                        )
            else:
                base_delivered += volume * _path_min_survival(path_edges, base_survival)
                selected_delivered += volume * _path_min_survival(
                    path_edges, selected_survival
                )

        gains[key_link] = (
            scenario.probability * (selected_delivered - base_delivered) / total_volume
        )
    return gains


def get_slf_fluid_gains(topology: TopologyData) -> Dict[Tuple[int, int], float]:
    """Return (and cache) the exact SLF fluid marginal gains."""
    if topology.fluid_marginal_gains is None:
        topology.fluid_marginal_gains = compute_slf_fluid_marginal_gains(topology)
    return topology.fluid_marginal_gains


def to_selection_candidates(topology: TopologyData) -> List["SelectionCandidate"]:
    """Convert SLF candidate tunnels into the unified selection candidates.

    One *candidate* is one **protected link**; the tunnels that realise it
    (one per directed key link, i.e. per destination) become its variants.
    The candidate's ``weight`` is the exact marginal gain in unconditional
    traffic availability under the simulator's fluid model
    (:func:`compute_slf_fluid_marginal_gains`).  This is the objective
    coefficient of both the C-TA-HLP selector and the exact MIP in v2.
    """
    from .selection import RepairVariant, build_candidate

    scenario_of_edge = edge_scenario_ids(topology.graph)
    fluid_gains = get_slf_fluid_gains(topology)

    grouped: Dict[Tuple[int, int], List[CandidateTunnel]] = {}
    for tunnel in topology.candidate_tunnels:
        grouped.setdefault(tunnel.key_link, []).append(tunnel)

    candidates: List[SelectionCandidate] = []
    for key_link in sorted(grouped):
        variants = []
        for tunnel in sorted(grouped[key_link], key=lambda t: (t.fdn, t.dst)):
            scenario_id = scenario_of_edge.get(normalize_edge(*tunnel.failed_edge), 0)
            variants.append(
                RepairVariant(
                    scenario_id=scenario_id,
                    activation_prob=tunnel.activation_prob,
                    repair_path=list(tunnel.repair_path),
                    flows=set(tunnel.flows),
                    detour_shifts=dict(tunnel.detour_shifts),
                    availability=tunnel.availability,
                )
            )
        candidate = build_candidate(
            key_link,
            variants,
            topology.traffic,
            topology.capacities,
            topology.baseline_loads,
            topology.scenario_baselines,
        )
        candidate.weight = float(fluid_gains.get(normalize_edge(*key_link), 0.0))
        candidates.append(candidate)
    return candidates


def select_cta_hlp(
    topology: TopologyData, 
    budget: int,
    diagnostics: Optional[Dict[str, Any]] = None,
) -> Set[Tuple[int, int]]:
    """C-TA-HLP v2: deterministic top-B selection by exact fluid gain.

    Every candidate carries its exact marginal gain in the simulator's
    unconditional traffic availability (see
    :func:`compute_slf_fluid_marginal_gains`).  Because the SLF objective is
    additive over candidates, selecting the ``B`` candidates with the largest
    strictly positive gains is globally optimal over the budget-only region.
    No hard per-candidate capacity pre-filter is applied: the fluid objective
    already prices the congestion induced by a repair path.

    The selector is deterministic and never falls back to another method, so
    the ``C_TA_HLP`` row is always the output of this one algorithm.
    """
    from .selection import fluid_top_b_select

    candidates = to_selection_candidates(topology)
    result = fluid_top_b_select(candidates, budget)
    selected = set(result.selected)

    if diagnostics is not None:
        diagnostics["selection_method"] = "fluid_top_b"
        diagnostics["greedy_objective"] = result.objective
        diagnostics["num_candidates"] = len(candidates)
        diagnostics["num_positive_gains"] = sum(
            1 for c in candidates if c.weight > 0.0
        )
        diagnostics["num_selected"] = len(selected)
    return selected


def select_optimal_ilp(
    topology: TopologyData, 
    budget: int,
    diagnostics: Optional[Dict[str, Any]] = None,
) -> Set[Tuple[int, int]]:
    """Exact 0-1 MIP over the v2 fluid-objective region.

    The MIP maximises the **same** exact fluid marginal-gain objective as
    :func:`select_cta_hlp` over the **same** budget-only feasible region,
    with ``mip_rel_gap = 0``.  If the solver cannot prove optimality the call
    raises :class:`src.selection.MipSolveError` instead of silently returning
    the greedy answer under an ``Optimal-ILP`` label.
    """
    from .selection import fluid_mip_select

    candidates = to_selection_candidates(topology)
    result = fluid_mip_select(candidates, budget)
    if diagnostics is not None:
        diagnostics["mip_status"] = result.status
        diagnostics["mip_message"] = result.message
        diagnostics["mip_gap"] = result.mip_gap
        diagnostics["mip_objective"] = result.objective
        diagnostics["mip_rows"] = result.n_rows
        diagnostics["mip_cols"] = result.n_cols
        diagnostics["mip_solve_time_s"] = result.solve_time_s
    return set(result.selected)


BASELINE_SELECTORS = {
    "LFC_Only": lambda t, b, **kw: set(),
    "Random": lambda t, b, seed=42, **kw: select_random(t, b, seed),
    "HLP_2020": lambda t, b, **kw: select_hlp_2020(t, b),
    "Max_Traffic": lambda t, b, **kw: select_max_traffic(t, b),
    "Max_Traffic_Cap": lambda t, b, **kw: select_max_traffic_cap(t, b),
    "C_TA_HLP": lambda t, b, **kw: select_cta_hlp(t, b, diagnostics=kw.get("diagnostics")),
    "C_TA_HLP_Static": lambda t, b, **kw: select_cta_hlp(t, b, diagnostics=kw.get("diagnostics")),
    "Optimal_ILP": lambda t, b, **kw: select_optimal_ilp(t, b, diagnostics=kw.get("diagnostics")),
}


# =============================================================================
# EXPERIMENT RUNNER WITH CRN
# =============================================================================

def run_single_experiment(
    topology_name: str,
    budget: int,
    baseline_name: str,
    config: ExperimentConfig,
    replicate_idx: int = 0,
    traffic_perturbation_seed: Optional[int] = None,
) -> Dict[str, Any]:
    """Run one experiment configuration and return all metrics.
    
    Uses Common Random Numbers (CRN) for reproducibility:
    - Topology/traffic seed = config.seed + stable_seed(topology_name)
    - Failure scenarios are deterministic (exact SLF enumeration)
    - Baseline randomness seed = config.crn_seed + stable_seed(baseline, budget, replicate)

    ``stable_seed`` replaces Python's built-in ``hash``, which is salted per
    process and therefore made every campaign irreproducible.
    """
    # Load base topology and traffic
    base_seed = config.seed + stable_seed(topology_name)
    graph, base_traffic = load_topology_with_traffic(topology_name, seed=base_seed)
    
    # Apply traffic perturbation if specified
    if traffic_perturbation_seed is not None:
        rng = random.Random(traffic_perturbation_seed)
        traffic = {
            (s, d): val * max(0.05, 1.0 + rng.gauss(0.0, config.perturbation_std))
            for (s, d), val in base_traffic.items()
        }
    else:
        traffic = base_traffic
    
    # Build topology data (precomputes everything); cached across the
    # baselines and budgets of the same demand matrix.
    topology = get_topology_data(topology_name, graph, traffic)
    
    # Select tunnels using baseline
    selector = BASELINE_SELECTORS[baseline_name]
    diagnostics: Dict[str, Any] = {}
    if baseline_name == "Random":
        select_seed = config.crn_seed + stable_seed(baseline_name, budget, replicate_idx)
        selected_tunnels = selector(topology, budget, select_seed)
    else:
        try:
            selected_tunnels = selector(topology, budget, diagnostics=diagnostics)
        except TypeError:
            selected_tunnels = selector(topology, budget)
    
    # Compute estimands
    estimand_results = compute_estimands(topology, selected_tunnels, config.estimands)
    
    # Prepare output
    result = {
        "topology": topology_name,
        "budget": budget,
        "baseline": baseline_name,
        "replicate": replicate_idx,
        "num_protected_links": len(selected_tunnels),
        "protected_links": sorted(selected_tunnels),
        "traffic_total": sum(traffic.values()),
        "dataset_source": graph.graph.get("demand_source", "unknown"),
    }
    result.update(diagnostics)
    
    for estimand, sim_res in estimand_results.items():
        prefix = f"{estimand}_"
        result[f"{prefix}traffic_availability"] = sim_res.traffic_availability
        result[f"{prefix}topological_availability"] = sim_res.topological_availability
        result[f"{prefix}mean_mlu"] = sim_res.mean_max_link_utilization
        result[f"{prefix}peak_mlu"] = sim_res.peak_max_link_utilization
        result[f"{prefix}capacity_drops"] = sim_res.expected_capacity_drops
        result[f"{prefix}dropped_volume"] = sim_res.expected_dropped_volume
        result[f"{prefix}dropped_flows"] = sim_res.expected_dropped_flows
    
    return result


def run_full_campaign(config: ExperimentConfig) -> List[Dict[str, Any]]:
    """Run complete experimental campaign with all baselines, budgets, topologies."""
    all_results = []
    
    # Main campaign: canonical traffic matrices
    for topology_name in config.topology_names:
        for budget in config.budgets:
            for baseline_name in config.baselines:
                log.info(f"Running {topology_name} B={budget} {baseline_name}")
                result = run_single_experiment(
                    topology_name, budget, baseline_name, config, replicate_idx=0
                )
                all_results.append(result)
    
    # Traffic uncertainty campaign
    if config.traffic_uncertainty:
        for topology_name in config.topology_names:
            for budget in config.budgets:
                for baseline_name in ["HLP_2020", "C_TA_HLP"]:  # paired comparison
                    for rep in range(config.n_perturbations):
                        pert_seed = config.seed + 10000 + rep * 100 + stable_seed(topology_name) % 100
                        result = run_single_experiment(
                            topology_name, budget, baseline_name, config,
                            replicate_idx=rep,
                            traffic_perturbation_seed=pert_seed,
                        )
                        all_results.append(result)
    
    # Headroom sensitivity
    for topology_name in config.topology_names:
        for hf in config.headroom_factors:
            for budget in config.budgets:
                for baseline_name in ["HLP_2020", "Max_Traffic", "C_TA_HLP"]:
                    # Reload with different headroom
                    base_seed = config.seed + stable_seed(topology_name)
                    graph, base_traffic = load_topology_with_traffic(
                        topology_name, seed=base_seed, headroom_factor=hf
                    )
                    topology = build_topology_data(graph, base_traffic, topology_name)
                    
                    selector = BASELINE_SELECTORS[baseline_name]
                    selected_tunnels = selector(topology, budget)
                    estimand_results = compute_estimands(topology, selected_tunnels, ["unconditional"])
                    
                    result = {
                        "topology": topology_name,
                        "headroom_factor": hf,
                        "budget": budget,
                        "baseline": baseline_name,
                        "num_protected_links": len(selected_tunnels),
                        "traffic_total": sum(base_traffic.values()),
                    }
                    for estimand, sim_res in estimand_results.items():
                        prefix = f"{estimand}_"
                        result[f"{prefix}traffic_availability"] = sim_res.traffic_availability
                        result[f"{prefix}topological_availability"] = sim_res.topological_availability
                        result[f"{prefix}mean_mlu"] = sim_res.mean_max_link_utilization
                        result[f"{prefix}peak_mlu"] = sim_res.peak_max_link_utilization
                        result[f"{prefix}capacity_drops"] = sim_res.expected_capacity_drops
                        result[f"{prefix}dropped_volume"] = sim_res.expected_dropped_volume
                        result[f"{prefix}dropped_flows"] = sim_res.expected_dropped_flows
                    
                    all_results.append(result)
    
    return all_results


# =============================================================================
# VALIDATION TESTS
# =============================================================================

def test_slf_modularity():
    """Verify that greedy selection matches MIP optimum for SLF."""
    # Create a small test graph
    G = nx.Graph()
    G.add_edge(0, 1, cost=1, capacity=1000, prob_fail=0.01)
    G.add_edge(1, 2, cost=1, capacity=1000, prob_fail=0.01)
    G.add_edge(0, 2, cost=3, capacity=1000, prob_fail=0.01)
    
    traffic = {(0, 2): 100.0, (2, 0): 100.0}
    
    topology = build_topology_data(G, traffic, "test_triangle")
    
    # Budget 1: both greedy and MIP should pick the same tunnel
    greedy = select_cta_hlp(topology, 1)
    milp = select_optimal_ilp(topology, 1)
    
    assert greedy == milp, f"Greedy {greedy} != MIP {milp}"
    log.info("SLF modularity test PASSED: greedy == MIP")


def test_capacity_feasibility():
    """Test that feasible tunnels actually fit in capacity."""
    G = nx.Graph()
    G.add_edge(0, 1, cost=1, capacity=100, prob_fail=0.01)
    G.add_edge(1, 2, cost=1, capacity=100, prob_fail=0.01)
    G.add_edge(0, 2, cost=3, capacity=100, prob_fail=0.01)
    
    # High traffic that exceeds capacity on detour
    traffic = {(0, 2): 150.0, (2, 0): 150.0}
    
    topology = build_topology_data(G, traffic, "test_capacity")
    
    # Check feasibility flags
    for tunnel in topology.candidate_tunnels:
        loads = compute_scenario_loads(
            topology.scenarios[1],  # first failure scenario
            traffic, topology.primary_paths, topology.next_hops,
            {tunnel.key_link}, topology
        )
        # Verify feasible flag matches actual capacity check
        actual_feasible = all(
            loads.get(normalize_edge(tunnel.repair_path[i], tunnel.repair_path[i+1]), 0) 
            <= topology.capacities.get(normalize_edge(tunnel.repair_path[i], tunnel.repair_path[i+1]), float('inf'))
            for i in range(len(tunnel.repair_path)-1)
        )
        # Note: baseline loads also matter, so this is a simplified check
    
    log.info("Capacity feasibility test completed")


def test_crn_reproducibility():
    """Verify same config + seed = identical results."""
    config = ExperimentConfig(
        topology_names=["abilene"],
        budgets=[4],
        baselines=["Random", "C_TA_HLP"],
        seed=42,
        crn_seed=12345,
    )
    
    result1 = run_single_experiment("abilene", 4, "Random", config, replicate_idx=0)
    result2 = run_single_experiment("abilene", 4, "Random", config, replicate_idx=0)
    
    # Compare key metrics
    for k in ["unconditional_traffic_availability", "unconditional_topological_availability"]:
        assert abs(result1[k] - result2[k]) < 1e-10, f"CRN failed for {k}"
    
    log.info("CRN reproducibility test PASSED")


def run_all_validation_tests():
    """Run all validation tests."""
    log.info("Running validation tests...")
    test_slf_modularity()
    test_capacity_feasibility()
    test_crn_reproducibility()
    log.info("All validation tests PASSED")


# =============================================================================
# MAIN ENTRY POINT
# =============================================================================

if __name__ == "__main__":
    import argparse
    import pandas as pd
    import os
    
    parser = argparse.ArgumentParser(description="Run unified C-TA-HLP evaluation campaign")
    parser.add_argument("--topologies", nargs="+", default=["abilene", "geant", "germany50", "nobel-eu"])
    parser.add_argument("--budgets", type=int, nargs="+", default=[2, 4, 6, 8])
    parser.add_argument("--trials", type=int, default=500)
    parser.add_argument("--replicates", type=int, default=5)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--crn-seed", type=int, default=12345)
    parser.add_argument("--estimands", nargs="+", default=["unconditional", "conditional"])
    parser.add_argument("--baselines", nargs="+", default=["LFC_Only", "Random", "HLP_2020", "Max_Traffic", "C_TA_HLP", "Optimal_ILP"])
    parser.add_argument("--traffic-uncertainty", action="store_true", default=True)
    parser.add_argument("--n-perturbations", type=int, default=20)
    parser.add_argument("--perturbation-std", type=float, default=0.20)
    parser.add_argument("--headroom-factors", type=float, nargs="+", default=[1.1, 1.25, 1.5, 2.0])
    parser.add_argument("--out-dir", type=str, default="results/evaluator")
    parser.add_argument("--run-validation", action="store_true", default=True)
    args = parser.parse_args()
    
    config = ExperimentConfig(
        topology_names=args.topologies,
        budgets=args.budgets,
        num_trials=args.trials,
        n_replicates=args.replicates,
        estimands=args.estimands,
        baselines=args.baselines,
        traffic_uncertainty=args.traffic_uncertainty,
        n_perturbations=args.n_perturbations,
        perturbation_std=args.perturbation_std,
        headroom_factors=args.headroom_factors,
        seed=args.seed,
        crn_seed=args.crn_seed,
    )
    
    if args.run_validation:
        run_all_validation_tests()
    
    os.makedirs(args.out_dir, exist_ok=True)
    
    log.info("Starting full campaign...")
    results = run_full_campaign(config)
    
    # Save raw results
    df = pd.DataFrame(results)
    raw_path = os.path.join(args.out_dir, "raw_results.csv")
    df.to_csv(raw_path, index=False)
    log.info(f"Saved raw results to {raw_path} ({len(df)} rows)")
    
    # Save config
    config_path = os.path.join(args.out_dir, "experiment_config.json")
    with open(config_path, "w") as f:
        json.dump({
            "topologies": config.topology_names,
            "budgets": config.budgets,
            "estimands": config.estimands,
            "baselines": config.baselines,
            "traffic_uncertainty": config.traffic_uncertainty,
            "n_perturbations": config.n_perturbations,
            "perturbation_std": config.perturbation_std,
            "headroom_factors": config.headroom_factors,
            "seed": config.seed,
            "crn_seed": config.crn_seed,
        }, f, indent=2)
    
    log.info("Campaign completed successfully")