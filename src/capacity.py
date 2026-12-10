"""Link-capacity calibration model.

SNDlib publishes topologies and static origin-destination demand matrices but
**no bandwidth figures**, so every experiment in this repository has to
calibrate link capacities itself.  Because the calibration determines whether
the congestion mechanism can bind at all, it is stated explicitly here and
used by *every* loader (SNDlib and Internet Topology Zoo GML) instead of
being re-derived per call site.

Model
-----

Let ``L_0(e)`` be the load link ``e`` carries in the failure-free network,
i.e. the sum of the demands of all origin-destination pairs whose primary
shortest path uses ``e``.  Let

.. math::

    \\bar{L} = \\frac{1}{|E|}\\sum_{e \\in E} L_0(e)

be the *mean baseline link load* of the topology.  The provisioned capacity is

.. math::

    C_e(\\alpha) = \\alpha \\cdot \\max\\bigl(L_0(e),\\ \\bar{L}\\bigr)

where ``alpha >= 1`` is the **capacity headroom factor**.

Two properties matter for the evaluation and are the reason this form was
chosen over the earlier ``C_e = max(1000, alpha * L_0(e))``:

1. **Scale free.**  ``\\bar{L}`` is a per-topology quantity, so the model
   does not depend on the arbitrary units of the demand matrix.  The demand
   volumes of the four SNDlib benchmarks differ by three orders of
   magnitude, and the earlier absolute floor made the capacity constraint
   unreachable on two of the four topologies (every link pinned at the
   floor), which is exactly the "mechanism cannot bind" defect the audit
   documented.

2. **The failure-free network is always feasible, the failure states are
   not.**  ``L_0(e) <= C_e(alpha)/alpha`` for every link, so the peak
   failure-free utilisation is exactly ``1/alpha`` and congestion can only
   be caused by *post-failure rerouting* -- which is the object the paper
   studies.  A link that carries no primary traffic still has the network
   average capacity available for repair traffic, which is what makes a
   detour path physically plausible; a link that carries the average load
   has a headroom of ``(alpha - 1) * L_0(e)`` for repair traffic.

The headroom factor ``alpha`` is the single knob of the sensitivity sweep
(``alpha in {1.10, 1.25, 1.50, 2.00}``): at ``alpha = 1.10`` the repair
paths have very little room and the capacity constraint eliminates most
candidates; at ``alpha = 2.00`` capacity is essentially never binding.
"""
from __future__ import annotations

from typing import Dict, Iterable, List, Tuple

import networkx as nx

from .utils import normalize_edge

Edge = Tuple[int, int]


def compute_baseline_link_loads(
    graph: nx.Graph,
    primary_paths: Dict[Tuple[int, int], List[int]],
    traffic: Dict[Tuple[int, int], float],
) -> Dict[Edge, float]:
    """``L_0(e)`` -- the failure-free load of every link."""
    loads: Dict[Edge, float] = {normalize_edge(u, v): 0.0 for u, v in graph.edges()}
    for (s, d), path in primary_paths.items():
        volume = traffic.get((s, d), 0.0)
        if volume <= 0 or not path:
            continue
        for i in range(len(path) - 1):
            e = normalize_edge(path[i], path[i + 1])
            if e in loads:
                loads[e] += volume
    return loads


def mean_link_load(edge_loads: Dict[Edge, float]) -> float:
    """``L_bar`` -- the mean baseline link load of the topology."""
    if not edge_loads:
        return 0.0
    return float(sum(edge_loads.values()) / len(edge_loads))


def calibrate_capacities(
    graph: nx.Graph,
    edge_loads: Dict[Edge, float],
    headroom_factor: float = 1.5,
) -> float:
    """Set ``capacity`` on every edge from the model; return ``L_bar``.

    Parameters
    ----------
    graph : nx.Graph
        Graph whose edges receive the ``capacity`` attribute.
    edge_loads : dict
        ``L_0(e)`` per link.
    headroom_factor : float
        The headroom factor ``alpha`` (>= 1).

    Returns
    -------
    float
        The mean baseline link load ``L_bar`` used in the calibration.
    """
    if headroom_factor < 1.0:
        raise ValueError(
            f"headroom_factor must be >= 1.0, got {headroom_factor!r}"
        )
    mean_load = mean_link_load(edge_loads)
    for (u, v) in graph.edges():
        load = edge_loads.get(normalize_edge(u, v), 0.0)
        graph[u][v]["capacity"] = float(
            max(headroom_factor * max(load, mean_load), 1e-9)
        )
    return mean_load


def capacity_model_metadata(headroom_factor: float, mean_load: float) -> Dict[str, object]:
    """Machine-readable description of the capacity model (stored on the graph)."""
    return {
        "capacity_model": "synthetic_alpha_x_max(baseline_link_load, mean_link_load)",
        "capacity_headroom_factor": float(headroom_factor),
        "capacity_mean_link_load": float(mean_load),
        "capacity_formula": "C_e = alpha * max(L_0(e), mean_e(L_0))",
    }
