"""Tests for MIP solver determinism and objective correctness."""
from __future__ import annotations

import os
import sys
import networkx as nx
import pytest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.append(ROOT)

from src.selection import (
    SelectionCandidate,
    greedy_select,
    mip_select,
    objective_of,
)
from src.evaluator import build_topology_data, to_selection_candidates


def test_mip_deterministic_same_inputs():
    """MIP must return identical selected sets on repeated calls with same inputs."""
    G = nx.Graph()
    G.add_edge(0, 1, cost=1, capacity=1000, prob_fail=0.01)
    G.add_edge(1, 2, cost=1, capacity=1000, prob_fail=0.01)
    G.add_edge(2, 3, cost=1, capacity=1000, prob_fail=0.01)
    G.add_edge(0, 3, cost=5, capacity=1000, prob_fail=0.01)
    G.add_edge(1, 3, cost=2, capacity=1000, prob_fail=0.01)

    traffic = {
        (0, 3): 200.0, (3, 0): 200.0,
        (1, 3): 150.0, (3, 1): 150.0,
    }

    topology = build_topology_data(G, traffic, "mip_det_test")
    candidates = to_selection_candidates(topology)

    # Run MIP multiple times
    results = [mip_select(candidates, budget=2, capacities=topology.capacities, 
                          baseline_loads=topology.baseline_loads, traffic=traffic) for _ in range(5)]

    # All results must be identical
    for i in range(1, len(results)):
        assert results[i].selected == results[0].selected, (
            f"MIP non-deterministic: run 0={results[0].selected}, run {i}={results[i].selected}"
        )

    print("  MIP determinism test PASSED")


def test_mip_objective_matches_greedy_for_slf():
    """For SLF (modular objective), greedy must match MIP objective value.

    Note: This test uses fill_budget=False (default) to ensure greedy only
    selects feasible candidates, matching the MIP's feasible set.
    """
    G = nx.Graph()
    G.add_edge(0, 1, cost=1, capacity=1000, prob_fail=0.01)
    G.add_edge(1, 2, cost=1, capacity=1000, prob_fail=0.01)
    G.add_edge(2, 3, cost=1, capacity=1000, prob_fail=0.01)
    G.add_edge(0, 3, cost=5, capacity=1000, prob_fail=0.01)
    G.add_edge(1, 3, cost=2, capacity=1000, prob_fail=0.01)

    traffic = {
        (0, 3): 200.0, (3, 0): 200.0,
        (1, 3): 150.0, (3, 1): 150.0,
    }

    topology = build_topology_data(G, traffic, "slf_modular_test")
    candidates = to_selection_candidates(topology)

    for budget in [1, 2, 3]:
        # Use fill_budget=False (default) to match MIP's feasible-only selection
        greedy_result = greedy_select(candidates, budget, capacities=topology.capacities,
                                      baseline_loads=topology.baseline_loads, traffic=traffic,
                                      fill_budget=False)
        milp_result = mip_select(candidates, budget, capacities=topology.capacities,
                                 baseline_loads=topology.baseline_loads, traffic=traffic)

        greedy_obj = objective_of(greedy_result.selected, candidates)
        milp_obj = objective_of(milp_result.selected, candidates)

        # Greedy objective must equal MIP objective (modular = optimal)
        assert abs(greedy_obj - milp_obj) <= 1e-9 * max(1.0, abs(milp_obj)), (
            f"Budget {budget}: greedy_obj={greedy_obj} != milp_obj={milp_obj}"
        )

    print("  SLF modularity (greedy=MIP objective) test PASSED")


def test_mip_respects_budget():
    """MIP must never select more links than budget."""
    G = nx.Graph()
    G.add_edge(0, 1, cost=1, capacity=1000, prob_fail=0.01)
    G.add_edge(1, 2, cost=1, capacity=1000, prob_fail=0.01)
    G.add_edge(2, 3, cost=1, capacity=1000, prob_fail=0.01)
    G.add_edge(0, 3, cost=5, capacity=1000, prob_fail=0.01)

    traffic = {(0, 3): 100.0, (3, 0): 100.0}
    topology = build_topology_data(G, traffic, "budget_test")
    candidates = to_selection_candidates(topology)

    for budget in [1, 2, 3]:
        milp_result = mip_select(candidates, budget, capacities=topology.capacities,
                                 baseline_loads=topology.baseline_loads, traffic=traffic)
        assert len(milp_result.selected) <= budget, f"Budget {budget}: MIP selected {len(milp_result.selected)} links"

    print("  MIP budget constraint test PASSED")


def test_mip_respects_feasibility():
    """MIP must only select feasible candidates."""
    G = nx.Graph()
    G.add_edge(0, 1, cost=1, capacity=50, prob_fail=0.01)  # Low capacity
    G.add_edge(1, 2, cost=1, capacity=1000, prob_fail=0.01)
    G.add_edge(0, 2, cost=3, capacity=1000, prob_fail=0.01)

    traffic = {(0, 2): 150.0, (2, 0): 150.0}  # Exceeds capacity on 0-1
    topology = build_topology_data(G, traffic, "feasibility_test")
    candidates = to_selection_candidates(topology)

    # Find infeasible candidates
    infeasible = {c.key_link for c in candidates if not c.feasible}
    feasible = {c.key_link for c in candidates if c.feasible}

    milp_result = mip_select(candidates, budget=2, capacities=topology.capacities,
                             baseline_loads=topology.baseline_loads, traffic=traffic)

    # MIP must not select infeasible candidates
    for link in milp_result.selected:
        assert link in feasible, f"MIP selected infeasible link {link}"
        assert link not in infeasible, f"MIP selected infeasible link {link}"

    print("  MIP feasibility constraint test PASSED")


def test_greedy_deterministic():
    """Greedy must be deterministic with same inputs."""
    G = nx.Graph()
    G.add_edge(0, 1, cost=1, capacity=1000, prob_fail=0.01)
    G.add_edge(1, 2, cost=1, capacity=1000, prob_fail=0.01)
    G.add_edge(2, 3, cost=1, capacity=1000, prob_fail=0.01)
    G.add_edge(0, 3, cost=5, capacity=1000, prob_fail=0.01)

    traffic = {(0, 3): 100.0, (3, 0): 100.0}
    topology = build_topology_data(G, traffic, "greedy_det_test")
    candidates = to_selection_candidates(topology)

    results = [greedy_select(candidates, budget=2, capacities=topology.capacities,
                             baseline_loads=topology.baseline_loads, traffic=traffic) for _ in range(5)]

    for i in range(1, len(results)):
        assert results[i].selected == results[0].selected, (
            f"Greedy non-deterministic: run 0={results[0].selected}, run {i}={results[i].selected}"
        )

    print("  Greedy determinism test PASSED")


def test_objective_of_consistency():
    """objective_of must match sum of marginal gains for selected set."""
    G = nx.Graph()
    G.add_edge(0, 1, cost=1, capacity=1000, prob_fail=0.01)
    G.add_edge(1, 2, cost=1, capacity=1000, prob_fail=0.01)
    G.add_edge(2, 3, cost=1, capacity=1000, prob_fail=0.01)
    G.add_edge(0, 3, cost=5, capacity=1000, prob_fail=0.01)

    traffic = {(0, 3): 100.0, (3, 0): 100.0}
    topology = build_topology_data(G, traffic, "obj_test")
    candidates = to_selection_candidates(topology)

    greedy_result = greedy_select(candidates, budget=2, capacities=topology.capacities,
                                  baseline_loads=topology.baseline_loads, traffic=traffic)
    obj = objective_of(greedy_result.selected, candidates)

    # Sum of weights of selected candidates
    sum_weights = sum(c.weight for c in candidates if c.key_link in greedy_result.selected)

    assert abs(obj - sum_weights) <= 1e-9, (
        f"objective_of={obj} != sum of weights={sum_weights}"
    )

    print("  objective_of consistency test PASSED")


def run_all_tests():
    print("=" * 60)
    print("RUNNING MIP DETERMINISM AND OBJECTIVE TESTS")
    print("=" * 60)

    test_mip_deterministic_same_inputs()
    print()
    test_mip_objective_matches_greedy_for_slf()
    print()
    test_mip_respects_budget()
    print()
    test_mip_respects_feasibility()
    print()
    test_greedy_deterministic()
    print()
    test_objective_of_consistency()
    print()

    print("=" * 60)
    print("ALL MIP TESTS PASSED")
    print("=" * 60)


if __name__ == "__main__":
    run_all_tests()