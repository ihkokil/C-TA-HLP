"""Synthetic topologies for the coupling stress test.

The SNDlib backbones used in the main evaluation are *meshed*: when a
conduit fails, the repair paths find a wide bypass and several protected
key links can usually be repaired at the same time.  The per-scenario
capacity coupling therefore rarely binds, and the capacity-aware greedy
attains the exact MIP optimum in every cell.

To quantify the approximation quality of the greedy where the coupling
*does* bind, the evaluation uses two families of synthetic topologies with
a deliberately narrow bypass structure:

``ring-N``
    A cycle of ``N`` routers with uniform metrics.  Removing two
    consecutive links turns the ring into a single path, so every flow
    that crosses the cut has to share the same remaining arc.  Because the
    Loop-Free Criterion only accepts the neighbour that lies on the
    shorter arc, most (node, destination) pairs have exactly one LFC
    next hop and are therefore *key links*: the candidate pool is large
    and every candidate in the cut shares the same bottleneck.

``grid-RxC``
    An ``R x C`` router grid with uniform metrics.  A cut removes the
    links of one conduit; the traffic that has to cross the cut is funnelled
    through the grid's narrow corridors, which couples the repair paths of
    the key links inside the conduit.

Both families are generated deterministically from a seed, and the demand
matrix is the plain degree-based gravity model **without** jitter, so that
the demand matrix of a synthetic topology is a function of the topology
alone.
"""
from __future__ import annotations

import random
from typing import Dict, List, Tuple

import networkx as nx
import numpy as np

from .utils import get_logger

log = get_logger("synthetic")


def ring_graph(n: int = 20, seed: int = 42) -> nx.Graph:
    """A cycle of ``n`` routers with uniform metrics."""
    G = nx.cycle_graph(n)
    _attach_attributes(G, seed)
    G.graph["topology_source"] = "synthetic_ring"
    G.graph["dataset_name"] = f"ring{n}"
    return G


def grid_graph(rows: int = 5, cols: int = 5, seed: int = 42) -> nx.Graph:
    """An ``rows x cols`` router grid with uniform metrics."""
    G = nx.grid_2d_graph(rows, cols)
    G = nx.convert_node_labels_to_integers(G)
    _attach_attributes(G, seed)
    G.graph["topology_source"] = "synthetic_grid"
    G.graph["dataset_name"] = f"grid{rows}x{cols}"
    return G


def _attach_attributes(graph: nx.Graph, seed: int) -> None:
    """Give every link a metric, a failure probability and a placeholder capacity."""
    rng = random.Random(seed)
    np_rng = np.random.default_rng(seed)
    for u, v in graph.edges():
        graph[u][v]["cost"] = 1.0
        graph[u][v]["prob_fail"] = float(np_rng.uniform(0.001, 0.02))
        # The capacity is overwritten by the shared calibration model
        # (src/capacity.py); the value here only keeps the attribute present.
        graph[u][v]["capacity"] = float(rng.randint(100, 1000))
    graph.graph["failure_probability_model"] = "uniform_random_[0.001,0.02]"


def build_synthetic_topology(
    name: str,
    seed: int = 42,
) -> nx.Graph:
    """Build one of the synthetic topologies by name.

    Recognised names: ``ring12``, ``ring20``, ``ring30``, ``grid4x4``,
    ``grid5x5``, ``grid6x6``.
    """
    name = name.lower()
    if name.startswith("ring"):
        n = int(name[4:])
        return ring_graph(n, seed=seed)
    if name.startswith("grid"):
        rows, cols = (int(x) for x in name[4:].split("x"))
        return grid_graph(rows, cols, seed=seed)
    raise ValueError(f"Unknown synthetic topology {name!r}")


def synthetic_topology_names() -> List[str]:
    """The canonical list of synthetic stress-test topologies."""
    return ["ring20", "ring30", "grid5x5"]
