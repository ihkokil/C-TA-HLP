"""SNDlib topology and static demand-matrix loader.

The SNDlib JSON files bundled with this repository contain the *static*
origin-destination demand matrices published with the SNDlib benchmark
release (Orlowski & Wrochna, 2010).  They are **not** NetFlow captures and
the loader never claims otherwise: ``G.graph["demand_source"]`` records the
provenance explicitly so that the manuscript and the artefacts cannot drift
apart.
"""
from __future__ import annotations

import json
import os
import random
from typing import Dict, Optional, Tuple

import networkx as nx
import numpy as np

from .topology import NetworkTopology
from .utils import get_logger

log = get_logger("sndlib")

DATA_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "data", "sndlib"))


def load_sndlib(
    name: str,
    data_dir: Optional[str] = None,
    seed: int = 42,
    headroom_factor: float = 1.5,
) -> Tuple[nx.Graph, Dict[Tuple[int, int], float]]:
    """Load an authentic SNDlib network and its static OD demand matrix.

    Returns
    -------
    graph : nx.Graph
        Undirected graph with consecutive integer nodes and edge attributes:
        'cost', 'capacity', 'prob_fail'.
    traffic_matrix : Dict[Tuple[int, int], float]
        Origin-Destination traffic demand mapping (s, d) -> flow volume.
    """
    data_dir = data_dir or DATA_DIR
    json_path = os.path.join(data_dir, f"{name.lower()}.json")
    if not os.path.exists(json_path):
        raise FileNotFoundError(f"SNDlib dataset not found: {json_path}")

    with open(json_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    # 1. Build Graph
    G = nx.Graph()
    rng = random.Random(seed)
    np_rng = np.random.default_rng(seed)

    for edge in data.get("edges", []):
        u = int(edge["source"])
        v = int(edge["target"])
        if u != v:
            # Use distance or default metric as integer cost
            cost = float(max(1.0, round(edge.get("dist", rng.randint(1, 10)) / 100.0)))
            capacity = float(edge.get("capacity", rng.randint(1000, 10000)))
            prob_fail = float(np_rng.uniform(0.001, 0.02))
            G.add_edge(u, v, cost=cost, capacity=capacity, prob_fail=prob_fail)

    # Re-label to consecutive integers 0..n-1
    mapping = {old: new for new, old in enumerate(sorted(G.nodes()))}
    G = nx.relabel_nodes(G, mapping)

    # 2. Extract the static SNDlib demand matrix
    raw_demands = data.get("graph", {}).get("demands", {})
    traffic_matrix: Dict[Tuple[int, int], float] = {}

    for src_str, targets in raw_demands.items():
        src_old = int(src_str)
        if src_old not in mapping:
            continue
        s = mapping[src_old]
        for dst_str, demand_val in targets.items():
            dst_old = int(dst_str)
            if dst_old not in mapping or src_old == dst_old:
                continue
            d = mapping[dst_old]
            traffic_matrix[(s, d)] = float(demand_val)

    # 3. Calibrate link capacities with the shared capacity model
    #    (see src/capacity.py):  C_e = alpha * max(L_0(e), mean_e(L_0)).
    #    The model is scale free, so it behaves identically on topologies
    #    whose demand volumes differ by three orders of magnitude.
    from .capacity import calibrate_capacities, capacity_model_metadata, compute_baseline_link_loads
    from .path_construction import build_primary_paths

    primary_paths = build_primary_paths(G, {})
    edge_loads = compute_baseline_link_loads(G, primary_paths, traffic_matrix)
    mean_load = calibrate_capacities(G, edge_loads, headroom_factor)

    G.graph["topology_source"] = "sndlib"
    G.graph["demand_source"] = "sndlib_static_demand_matrix"
    G.graph.update(capacity_model_metadata(headroom_factor, mean_load))
    G.graph["failure_probability_model"] = "uniform_random_[0.001,0.02]"
    G.graph["dataset_name"] = name

    log.info(
        "Loaded SNDlib '%s': |V|=%d, |E|=%d, demands=%d, total_traffic=%.1f",
        name,
        G.number_of_nodes(),
        G.number_of_edges(),
        len(traffic_matrix),
        sum(traffic_matrix.values()),
    )
    return G, traffic_matrix
