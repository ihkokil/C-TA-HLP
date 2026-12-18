"""Bind the manuscript's non-claim literals to the committed evidence.

The claim registry resolves the numbers that can be expressed as CSV queries.
A few numbers in the prose cannot (paired t-test p-values, effect sizes,
cross-column comparisons): they come from the paper-gate evaluation or from
cross-column facts about the canonical CSVs. This test binds every such
literal to its committed source so the prose cannot drift from the evidence:

* ``results/evidence/paper_gate_evaluation.json`` (the confirmatory gate run),
* ``results/canonical/coupling_stress_test.csv``.

It also enforces the marker/claim bijection for the submission manuscript and
cross-checks the H1 table's CSV-derived columns against the gate's own
computation from the raw results.
"""
from __future__ import annotations

import json
import os
import re
import sys

import numpy as np
import pandas as pd
import pytest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.append(ROOT)

from scripts.claims import load_claims, evaluate_claim, format_value

MANUSCRIPT = os.path.join(ROOT, "submission", "C_TA_HLP_Manuscript", "bare_jrnl.tex")
RESOLVED = os.path.join(ROOT, "submission", "C_TA_HLP_Manuscript", "bare_jrnl_resolved.tex")
GATE_JSON = os.path.join(ROOT, "results", "evidence", "paper_gate_evaluation.json")
RESULTS_DIR = os.path.join(ROOT, "results", "canonical")

MARKER_PATTERN = re.compile(r"%%CLAIM:([A-Za-z0-9_.-]+)%%")

# Topology label as printed in the H1 table, mapped to the CSV topology id.
H1_ROWS = [
    ("Abilene", "abilene", 2), ("Abilene", "abilene", 4),
    ("Abilene", "abilene", 6), ("Abilene", "abilene", 8),
    ("G{\\'E}ANT", "geant", 2), ("G{\\'E}ANT", "geant", 4),
    ("G{\\'E}ANT", "geant", 6), ("G{\\'E}ANT", "geant", 8),
    ("Germany50", "germany50", 2), ("Germany50", "germany50", 4),
    ("Germany50", "germany50", 6), ("Germany50", "germany50", 8),
    ("Nobel-EU", "nobel-eu", 2), ("Nobel-EU", "nobel-eu", 4),
    ("Nobel-EU", "nobel-eu", 6), ("Nobel-EU", "nobel-eu", 8),
]


def _read(path: str) -> str:
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def _gate() -> dict:
    with open(GATE_JSON, encoding="utf-8") as fh:
        return json.load(fh)


def _pvalue(v: float) -> str:
    # Same convention as scripts.claims.format_value("pvalue").
    return "<0.001" if v < 0.001 else f"{v:.3f}"


@pytest.fixture(scope="module")
def resolved_text() -> str:
    assert os.path.exists(RESOLVED), (
        "bare_jrnl_resolved.tex missing -- run scripts/resolve_claims.py"
    )
    return _read(RESOLVED)


def test_marker_claim_bijection():
    """Every marker in the source is declared and every claim is used."""
    source = _read(MANUSCRIPT)
    claims = load_claims()
    declared = {c["name"] for c in claims}
    used = set(MARKER_PATTERN.findall(source))
    assert used == declared, (
        f"marker/claim mismatch: undeclared={sorted(used - declared)}, "
        f"unused={sorted(declared - used)}"
    )
    assert len(declared) >= 60, "claim registry shrank unexpectedly"


def test_all_claims_evaluate(resolved_text):
    """Every declared claim evaluates and its formatted value is in the prose."""
    claims = load_claims()
    cache: dict = {}
    for claim in claims:
        value = evaluate_claim(claim, cache, RESULTS_DIR)
        assert not np.isnan(value), f"claim {claim['name']!r} is NaN"
        rendered = format_value(claim, value)
        assert rendered in resolved_text, (
            f"claim {claim['name']!r} rendered as {rendered!r} not found in prose"
        )


def test_h1_table_matches_gate(resolved_text):
    """The H1 family table's p/p_bonf/d literals equal the gate's values."""
    gate = _gate()["gate"]
    comps = {(c["topology"], int(c["budget"])): c for c in gate["h1_details"]["comparisons"]}
    assert len(comps) == 16
    lines = resolved_text.splitlines()
    for label, topo, budget in H1_ROWS:
        row = next(
            (ln for ln in lines if ln.startswith(label + f" & {budget} &")),
            None,
        )
        assert row is not None, f"H1 table row missing for {topo} B={budget}"
        cells = [c.strip() for c in row.split("&")]
        # label, B, delta, dmin, p, p_bonf, d, bonf-significant
        assert len(cells) == 8, f"unexpected H1 row shape: {row!r}"
        comp = comps[(topo, budget)]
        assert cells[4] == _pvalue(comp["p_value"]), (topo, budget, cells[4])
        assert cells[5] == f"{comp['p_value_bonferroni']:.3f}", (topo, budget, cells[5])
        assert cells[6] == f"{comp['cohens_d']:.2f}", (topo, budget, cells[6])


def test_h1_table_deltas_match_gate(resolved_text):
    """The CSV-derived H1 columns agree with the gate's raw-data computation."""
    gate = _gate()["gate"]
    comps = {(c["topology"], int(c["budget"])): c for c in gate["h1_details"]["comparisons"]}
    claims = {c["name"]: c for c in load_claims()}
    cache: dict = {}
    for label, topo, budget in H1_ROWS:
        comp = comps[(topo, budget)]
        key = topo.replace("-", "_")
        for suffix, gate_value in (
            ("delta", comp["mean_delta"]),
            ("dmin", None),
        ):
            name = f"h1_{key}_b{budget}_{suffix}"
            value = evaluate_claim(claims[name], cache, RESULTS_DIR)
            if gate_value is not None:
                assert abs(value - gate_value * 100.0) < 5e-5, (name, value, gate_value)
    # min-delta column: cross-check against the H2 gate details.
    h2 = {(c["topology"], int(c["budget"])): c for c in gate["h2_details"]["comparisons"]}
    for label, topo, budget in H1_ROWS:
        key = topo.replace("-", "_")
        value = evaluate_claim(claims[f"h1_{key}_b{budget}_dmin"], cache, RESULTS_DIR)
        assert abs(value - h2[(topo, budget)]["min_delta"] * 100.0) < 5e-5


def test_h1_significance_counts(resolved_text):
    """The significance counts quoted in the prose equal the gate's counts."""
    gate = _gate()["gate"]["h1_details"]
    assert gate["significant_bonferroni"] == 3
    assert gate["significant_holm"] == 3
    assert gate["significant_bh"] == 14
    assert "Three of 16 cells are significant after Bonferroni" in resolved_text
    assert "three of 16 remain significant under Holm" in resolved_text
    assert "14 of 16 are significant under Benjamini--Hochberg" in resolved_text


def test_h2_one_sided_p_bound(resolved_text):
    """The quoted one-sided non-inferiority p bound holds for every cell."""
    comps = _gate()["gate"]["h2_details"]["comparisons"]
    assert len(comps) == 16
    worst = max(c["p_value_non_inferiority"] for c in comps)
    assert worst <= 0.007, f"H2 one-sided p bound violated: max {worst}"
    assert "all $p \\le 0.007$" in resolved_text


def test_gate_verdicts_support_prose(resolved_text):
    """The manuscript's hypothesis verdicts match the gate evaluation."""
    gate = _gate()["gate"]
    assert gate["h1_supported"] is True
    assert gate["h2_details"]["all_non_inferior"] is True
    assert _gate()["evaluation_status"] == "completed"
    for phrase in ("\\textbf{H1 is supported.}", "\\textbf{H2 is supported.}",
                   "\\textbf{H3 is supported}"):
        assert phrase in resolved_text


def test_stress_literals(resolved_text):
    """The stress-test literals are recomputed from the canonical CSV."""
    stress = pd.read_csv(os.path.join(RESULTS_DIR, "coupling_stress_test.csv"))
    delta = stress["greedy_traffic_availability"] - stress["mip_traffic_availability"]
    below = int((delta < 0).sum())
    n = len(stress)
    assert n == 48
    assert below == 26, f"stress cells where greedy trails MIP changed: {below}"
    assert f"{below} of {n} cells" in resolved_text
    # Worst shortfall quoted as ~0.009.
    assert abs(delta.min() + 0.009) < 5e-4, f"worst shortfall {delta.min()}"
    assert int(stress["same_set"].sum()) == 6
    assert "6 of 48 cells" in resolved_text
