"""CLI contract tests for the paper-path evaluation exit status."""
from __future__ import annotations

import json
from pathlib import Path

import scripts.evaluate_paper_gate as paper_gate


def _stub_evaluation(monkeypatch, *, letter_justified: bool) -> None:
    paired_cells = [{"n_seeds": 5} for _ in range(16)]
    monkeypatch.setattr(
        paper_gate,
        "evaluate_h1",
        lambda *_: {
            "h1_supported": True,
            "significant_bonferroni": 1,
            "comparisons": paired_cells,
        },
    )
    h2_result = {
        "h2_supported": letter_justified,
        "all_non_inferior": letter_justified,
        "comparisons": paired_cells,
    }
    monkeypatch.setattr(paper_gate, "evaluate_h2", lambda *_: h2_result)
    monkeypatch.setattr(
        paper_gate,
        "evaluate_h3",
        lambda *_: {"h3_supported": True, "min_ratio": 100.0, "n_cells": 80},
    )


def _invoke_main(monkeypatch, tmp_path: Path, *, require_letter: bool = False) -> Path:
    results_dir = tmp_path / "results"
    results_dir.mkdir()
    (results_dir / "canonical_summary.csv").write_text("stub\n", encoding="utf-8")
    (results_dir / "raw_results.csv").write_text("stub\n", encoding="utf-8")
    freeze = tmp_path / "freeze.json"
    freeze.write_text(
        json.dumps(
            {
                "format_version": 1,
                "confirmatory_seed_set_seeds": [100, 101, 102, 103, 104],
                "cells": {
                    "topologies": ["abilene", "geant", "germany50", "nobel-eu"],
                    "budgets": [2, 4, 6, 8],
                },
            }
        ),
        encoding="utf-8",
    )
    output = tmp_path / "evaluation.json"
    argv = [
        "evaluate_paper_gate",
        "--results-dir",
        str(results_dir),
        "--freeze",
        str(freeze),
        "--output",
        str(output),
    ]
    if require_letter:
        argv.append("--require-letter")
    monkeypatch.setattr("sys.argv", argv)
    return output


def test_non_justified_letter_is_a_successful_evaluation(monkeypatch, tmp_path):
    _stub_evaluation(monkeypatch, letter_justified=False)
    output = _invoke_main(monkeypatch, tmp_path)

    assert paper_gate.main() == 0
    result = json.loads(output.read_text(encoding="utf-8"))
    assert result["evaluation_status"] == "completed"
    assert result["gate"]["letter_justified"] is False


def test_require_letter_option_fails_only_the_letter_policy(monkeypatch, tmp_path):
    _stub_evaluation(monkeypatch, letter_justified=False)
    output = _invoke_main(monkeypatch, tmp_path, require_letter=True)

    assert paper_gate.main() == 1
    result = json.loads(output.read_text(encoding="utf-8"))
    assert result["evaluation_status"] == "completed"
    assert result["gate"]["letter_justified"] is False


def test_supported_letter_evaluation_succeeds(monkeypatch, tmp_path):
    _stub_evaluation(monkeypatch, letter_justified=True)
    _invoke_main(monkeypatch, tmp_path, require_letter=True)

    assert paper_gate.main() == 0
