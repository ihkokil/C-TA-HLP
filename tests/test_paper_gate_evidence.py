"""Tests for the strict evidence joins of the paper gate."""
from __future__ import annotations

import json
import os
import sys

import numpy as np
import pandas as pd
import pytest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.append(ROOT)

import scripts.evaluate_paper_gate as gate


def _freeze(topologies=("abilene",), budgets=(2,), seeds=(101, 102)):
    return {
        "format_version": 2,
        "preregistration_version": "2.0",
        "confirmatory_seed_set_id": "test-v2",
        "confirmatory_seed_set_seeds": list(seeds),
        "cells": {
            "topologies": list(topologies),
            "budgets": list(budgets),
            "failure_models": ["SLF"],
            "primary_failure_model": "SLF",
        },
        "statistical_protocol": {"alpha": 0.05, "non_inferiority_margin": 0.001},
        "h3_opt_ratio_threshold": 99.999,
    }


def _canonical_rows(*, seeds=(101, 102), hlp_values=(0.90, 0.91), cta_values=(0.92, 0.93)):
    rows = []
    for i, seed in enumerate(seeds):
        hlp = hlp_values[i % len(hlp_values)]
        cta = cta_values[i % len(cta_values)]
        for baseline, value in (("HLP_2020", hlp), ("C_TA_HLP", cta)):
            rows.append({
                "campaign": "main",
                "failure_model": "SLF",
                "is_canonical": True,
                "baseline": baseline,
                "topology": "abilene",
                "budget": 2,
                "base_seed": seed,
                "unconditional_traffic_availability": value,
            })
    return pd.DataFrame(rows)


def test_paired_frame_exact_join(tmp_path):
    path = tmp_path / "canonical_summary.csv"
    _canonical_rows().to_csv(path, index=False)
    canonical = gate._canonical_frame(path)
    paired = gate._paired_canonical_frame(canonical, gate._freeze_values(_freeze()))
    assert len(paired) == 1
    assert paired.iloc[0]["n_seeds"] == 2
    assert np.allclose(paired.iloc[0]["diff"], (0.02, 0.02))


def test_missing_seed_is_evidence_failure(tmp_path):
    path = tmp_path / "canonical_summary.csv"
    _canonical_rows(seeds=(101,)).to_csv(path, index=False)
    canonical = gate._canonical_frame(path)
    with pytest.raises(gate.GateEvidenceError, match="Missing"):
        gate._paired_canonical_frame(canonical, gate._freeze_values(_freeze()))


def test_duplicate_seed_is_evidence_failure(tmp_path):
    path = tmp_path / "canonical_summary.csv"
    frame = _canonical_rows()
    frame = pd.concat([frame, frame[frame["baseline"] == "HLP_2020"]], ignore_index=True)
    frame.to_csv(path, index=False)
    canonical = gate._canonical_frame(path)
    with pytest.raises(gate.GateEvidenceError, match="Duplicate"):
        gate._paired_canonical_frame(canonical, gate._freeze_values(_freeze()))


def test_unpaired_extra_seed_is_evidence_failure(tmp_path):
    path = tmp_path / "canonical_summary.csv"
    _canonical_rows(seeds=(101, 102, 103)).to_csv(path, index=False)
    canonical = gate._canonical_frame(path)
    with pytest.raises(gate.GateEvidenceError, match="Unexpected"):
        gate._paired_canonical_frame(canonical, gate._freeze_values(_freeze()))


def test_h3_objective_consistency(tmp_path):
    results = tmp_path / "results"
    results.mkdir()
    canonical = _canonical_rows()
    canonical.to_csv(results / "canonical_summary.csv", index=False)

    raw_rows = []
    for seed, lfc, cta, mip in ((101, 0.88, 0.92, 0.04), (102, 0.89, 0.93, 0.04)):
        common = {
            "campaign": "main",
            "failure_model": "SLF",
            "is_canonical": True,
            "topology": "abilene",
            "budget": 2,
            "base_seed": seed,
            "unconditional_traffic_availability": None,
            "opt_ratio_pct": 100.0,
        }
        raw_rows.append({**common, "baseline": "LFC_Only",
                         "unconditional_traffic_availability": lfc,
                         "protected_links": ""})
        raw_rows.append({**common, "baseline": "C_TA_HLP",
                         "unconditional_traffic_availability": cta,
                         "greedy_objective": cta - lfc,
                         "mip_objective": None,
                         "protected_links": "1-2"})
        raw_rows.append({**common, "baseline": "Optimal_ILP",
                         "unconditional_traffic_availability": cta,
                         "greedy_objective": None,
                         "mip_objective": mip,
                         "protected_links": "1-2"})
    pd.DataFrame(raw_rows).to_csv(results / "raw_results.csv", index=False)

    result = gate.evaluate_h3(results / "canonical_summary.csv", _freeze())
    assert result["h3_supported"] is True
    assert result["n_cells"] == 2
    assert result["max_prediction_error"] < 1e-12
    assert result["max_objective_gap"] < 1e-12


def test_evaluate_h1_on_synthetic_data(tmp_path):
    path = tmp_path / "canonical_summary.csv"
    _canonical_rows(
        hlp_values=(0.90, 0.91),
        cta_values=(0.95, 0.96),
    ).to_csv(path, index=False)
    result = gate.evaluate_h1(path, _freeze())
    assert result["h1_supported"] is True
    assert result["significant_bonferroni"] == 1
    assert result["comparisons"][0]["n_seeds"] == 2


def test_evaluate_h2_on_synthetic_data(tmp_path):
    path = tmp_path / "canonical_summary.csv"
    _canonical_rows(
        hlp_values=(0.90, 0.91),
        cta_values=(0.8995, 0.9095),  # inside the -0.001 margin
    ).to_csv(path, index=False)
    result = gate.evaluate_h2(path, _freeze())
    assert result["h2_supported"] is True
    assert result["comparisons"][0]["min_delta"] == pytest.approx(-0.0005)


def test_h3_rejects_stale_ratio(tmp_path):
    results = tmp_path / "results"
    results.mkdir()
    _canonical_rows().to_csv(results / "canonical_summary.csv", index=False)
    raw_rows = []
    for seed, lfc, cta in ((101, 0.88, 0.92), (102, 0.89, 0.93)):
        common = {
            "campaign": "main",
            "failure_model": "SLF",
            "is_canonical": True,
            "topology": "abilene",
            "budget": 2,
            "base_seed": seed,
            "opt_ratio_pct": 100.0,
        }
        raw_rows.append({**common, "baseline": "LFC_Only",
                         "unconditional_traffic_availability": lfc,
                         "protected_links": ""})
        raw_rows.append({**common, "baseline": "C_TA_HLP",
                         "unconditional_traffic_availability": cta,
                         "greedy_objective": 0.5,  # hand-edited / stale
                         "mip_objective": None,
                         "protected_links": "1-2"})
        raw_rows.append({**common, "baseline": "Optimal_ILP",
                         "unconditional_traffic_availability": cta,
                         "greedy_objective": None,
                         "mip_objective": 0.04,
                         "protected_links": "1-2"})
    pd.DataFrame(raw_rows).to_csv(results / "raw_results.csv", index=False)

    result = gate.evaluate_h3(results / "canonical_summary.csv", _freeze())
    assert result["h3_supported"] is False
    assert result["objective_consistent"] is False
