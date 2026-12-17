"""Tests for the v2 exact fluid-objective selection layer."""
from __future__ import annotations

import os
import sys

import networkx as nx
import numpy as np
import pytest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.append(ROOT)

from src.evaluator import (
    build_topology_data,
    compute_estimands,
    compute_slf_fluid_marginal_gains,
    fluid_edge_survival,
    load_topology_with_traffic,
    select_cta_hlp,
    select_optimal_ilp,
    to_selection_candidates,
)
from src.selection import (
    SelectionCandidate,
    RepairVariant,
    fluid_mip_select,
    fluid_top_b_select,
    objective_of,
)
from src.utils import normalize_edge


def _triangle_topology():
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
    return build_topology_data(G, traffic, "fluid_test")


def test_fluid_edge_survival_zero_capacity():
    """A zero-capacity link carrying positive load delivers nothing."""
    loads = {(0, 1): 10.0, (1, 2): 0.0, (2, 3): 0.0}
    capacities = {(0, 1): 0.0, (1, 2): 10.0, (2, 3): -1.0}
    survival = fluid_edge_survival(loads, capacities)
    assert survival[(0, 1)] == 0.0
    assert survival[(1, 2)] == 1.0
    assert survival[(2, 3)] == 1.0  # zero load is unaffected by capacity


def test_fluid_gains_match_simulator_on_small_graph():
    """Every candidate's fluid gain equals the simulator's single-candidate delta."""
    topology = _triangle_topology()
    gains = compute_slf_fluid_marginal_gains(topology)
    baseline = compute_estimands(topology, set(), ["unconditional"])["unconditional"].traffic_availability

    candidates = to_selection_candidates(topology)
    assert len(candidates) == len(gains)
    for candidate in candidates:
        single = compute_estimands(
            topology, {candidate.key_link}, ["unconditional"]
        )["unconditional"].traffic_availability
        assert single - baseline == pytest.approx(gains[candidate.key_link], abs=1e-12)
        assert candidate.weight == pytest.approx(gains[candidate.key_link], abs=1e-15)


def test_fluid_gains_match_simulator_on_abilene():
    """The exact gain helper reproduces the simulator on a real SNDlib topology."""
    graph, traffic = load_topology_with_traffic("abilene", seed=42)
    topology = build_topology_data(graph, traffic, "abilene_fluid")
    gains = compute_slf_fluid_marginal_gains(topology)
    baseline = compute_estimands(topology, set(), ["unconditional"])["unconditional"].traffic_availability

    for key_link, gain in gains.items():
        single = compute_estimands(
            topology, {key_link}, ["unconditional"]
        )["unconditional"].traffic_availability
        assert single - baseline == pytest.approx(gain, abs=1e-12)


def test_top_b_is_deterministic_and_tie_broken_by_key_link():
    """Equal fluid gains are resolved by key-link identifier, not insertion order."""
    candidates = [
        SelectionCandidate(key_link=(2, 0), weight=0.5),
        SelectionCandidate(key_link=(0, 1), weight=0.5),
        SelectionCandidate(key_link=(1, 2), weight=0.1),
    ]
    first = fluid_top_b_select(candidates, 2)
    for _ in range(5):
        again = fluid_top_b_select(list(reversed(candidates)), 2)
        assert again.selected == first.selected
    assert first.selected == {(0, 1), (2, 0)}
    assert first.objective == pytest.approx(1.0)


def test_top_b_excludes_non_positive_gains():
    """Candidates with zero or negative fluid gain are never installed."""
    candidates = [
        SelectionCandidate(key_link=(0, 1), weight=0.4),
        SelectionCandidate(key_link=(1, 2), weight=0.0),
        SelectionCandidate(key_link=(2, 3), weight=-0.2),
    ]
    result = fluid_top_b_select(candidates, 3)
    assert result.selected == {(0, 1)}
    assert result.objective == pytest.approx(0.4)


def test_fluid_mip_matches_top_b_objective():
    """The exact MIP attains the same objective as the modular top-B greedy."""
    topology = _triangle_topology()
    candidates = to_selection_candidates(topology)
    for budget in [1, 2, 3]:
        greedy = fluid_top_b_select(candidates, budget)
        mip = fluid_mip_select(candidates, budget)
        assert mip.objective == pytest.approx(greedy.objective, abs=1e-12)
        assert len(mip.selected) <= budget
        assert objective_of(mip.selected, candidates) == pytest.approx(mip.objective, abs=1e-12)


def test_select_cta_hlp_writes_objective_and_matches_mip():
    """The v2 selector records its objective and agrees with the exact MIP."""
    topology = _triangle_topology()
    diag: dict = {}
    selected = select_cta_hlp(topology, 2, diagnostics=diag)
    assert diag["selection_method"] == "fluid_top_b"
    assert diag["greedy_objective"] > 0.0
    assert len(selected) <= 2

    mip_diag: dict = {}
    mip = select_optimal_ilp(topology, 2, diagnostics=mip_diag)
    assert mip_diag["mip_objective"] == pytest.approx(diag["greedy_objective"], abs=1e-12)

    baseline = compute_estimands(topology, set(), ["unconditional"])["unconditional"].traffic_availability
    actual = compute_estimands(topology, selected, ["unconditional"])["unconditional"].traffic_availability
    assert actual == pytest.approx(baseline + diag["greedy_objective"], abs=1e-12)


def test_no_lrg_fallback_in_slf_selector():
    """The v2 SLF selector does not evaluate or fall back to HLP_2020."""
    topology = _triangle_topology()
    diag: dict = {}
    select_cta_hlp(topology, 1, diagnostics=diag)
    assert "selection_method" in diag
    assert diag["selection_method"] == "fluid_top_b"
    assert "lrg_objective" not in diag
    assert "hlp_availability" not in diag
