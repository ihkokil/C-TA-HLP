"""Hybrid Link Protection research prototype (HLP + C-TA-HLP).

Modules:
    topology            -- load/generate network topologies
    shortest_path       -- Dijkstra, path reconstruction
    lfc                 -- Loop-Free Criterion baseline (Algorithm 1 in paper)
    mnp_e               -- MNP-e output-equivalent reference (not i-SPF)
    path_construction   -- Forwarding paths from next-hop sets
    traffic_matrix      -- Gravity-model traffic matrix
    availability        -- End-to-end and network availability metrics
    bpp                 -- Backup Path Protection (Algorithm 3 in paper)
    ta_bpp              -- Legacy standalone TA-BPP (see note below)
    capacity            -- Shared link-capacity calibration model
    selection           -- **Unified** key-link selection core (greedy + exact MIP)
    evaluator           -- SLF evaluator (scenarios, estimands, baselines)
    evaluator_srlg      -- SRLG / IBF evaluator
    synthetic           -- Deterministic ring / grid topologies for stress tests
    protection          -- Adapter that exposes the schemes of ``src.selection``
    simulator           -- Monte Carlo failure simulator
    metrics             -- Overhead, CPU time, path stretch
    utils               -- Logging, helpers

Note on ``ta_bpp``: the module is retained because the unit tests exercise
its marginal-gain semantics directly, but it is **not** the implementation
of the paper's method any more.  The paper's method is the capacity-aware
greedy of :mod:`src.selection`, which shares its objective and its
per-scenario capacity constraints with the exact MIP.
"""

__all__ = [
    "topology",
    "shortest_path",
    "lfc",
    "mnp_e",
    "path_construction",
    "traffic_matrix",
    "availability",
    "bpp",
    "ta_bpp",
    "capacity",
    "selection",
    "evaluator",
    "evaluator_srlg",
    "synthetic",
    "protection",
    "simulator",
    "metrics",
    "utils",
]
