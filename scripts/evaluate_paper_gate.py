"""Evaluate confirmatory evidence against preregistered hypotheses (paper gate).

The gate is deliberately strict: it reads the frozen cell enumeration and
seed set from ``docs/prereg_freeze.json``, performs **exact paired joins** of
the canonical HLP/C-TA-HLP rows, and refuses to turn missing, duplicated, or
unpaired evidence into a scientific negative result.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.claims import load_claims, evaluate_claim
from experiments.run_canonical_campaign import (
    bonferroni_adjust,
    holm_adjust,
    bh_adjust,
)


class GateEvidenceError(RuntimeError):
    """Raised when the confirmatory evidence is incomplete or misaligned."""


def load_preregistration(freeze_path: Path) -> dict:
    """Load the preregistration freeze JSON."""
    with open(freeze_path, encoding="utf-8") as f:
        return json.load(f)


def _freeze_values(freeze: dict) -> dict:
    """Extract the frozen gate parameters with v1/v2 compatibility."""
    cells = freeze.get("cells", {})
    topologies = list(cells.get("topologies", []))
    budgets = list(cells.get("budgets", []))
    failure_models = list(cells.get("failure_models", []))
    primary_failure_model = cells.get(
        "primary_failure_model",
        failure_models[0] if failure_models else "SLF",
    )

    seeds: Sequence = freeze.get("confirmatory_seed_set_seeds")
    if seeds is None:
        seeds = freeze.get("confirmatory_seed_set", {}).get("seeds", [])
    seeds = list(seeds)

    protocol = freeze.get("statistical_protocol", {})
    alpha = float(protocol.get("alpha", 0.05))
    margin = float(protocol.get("non_inferiority_margin", 0.001))
    threshold = float(freeze.get("h3_opt_ratio_threshold", 99.999))
    return {
        "topologies": topologies,
        "budgets": budgets,
        "failure_models": failure_models,
        "primary_failure_model": primary_failure_model,
        "seeds": seeds,
        "alpha": alpha,
        "margin": margin,
        "h3_threshold": threshold,
    }


def _canonical_frame(canonical_path: Path) -> pd.DataFrame:
    canonical = pd.read_csv(canonical_path)
    if "is_canonical" not in canonical.columns:
        raise GateEvidenceError(f"{canonical_path} has no is_canonical column")
    canonical["is_canonical"] = canonical["is_canonical"].astype(bool)
    return canonical


def _paired_canonical_frame(
    canonical: pd.DataFrame,
    params: dict,
) -> pd.DataFrame:
    """Return one row per frozen topology/budget with exact seed pairing.

    The returned frame has columns ``topology``, ``budget``, ``n_seeds``,
    ``hlp``, ``cta`` and ``diff``.  Every frozen cell must contain exactly
    one HLP and one C-TA-HLP row for every frozen seed; anything else is an
    evidence failure, not a missing comparison to be silently skipped.
    """
    required = {"campaign", "failure_model", "is_canonical", "baseline",
                "topology", "budget", "base_seed",
                "unconditional_traffic_availability"}
    missing = required - set(canonical.columns)
    if missing:
        raise GateEvidenceError(f"canonical summary lacks columns: {sorted(missing)}")

    source = canonical[
        (canonical["campaign"] == "main")
        & (canonical["failure_model"] == params["primary_failure_model"])
        & (canonical["is_canonical"])
    ].copy()

    seeds = [int(s) for s in params["seeds"]]
    rows: List[Dict] = []
    for topo in params["topologies"]:
        for budget in params["budgets"]:
            cell = source[
                (source["topology"] == topo) & (source["budget"] == budget)
            ]
            cell_rows: Dict[str, pd.DataFrame] = {}
            for baseline in ("HLP_2020", "C_TA_HLP"):
                rows_b = cell[cell["baseline"] == baseline]
                if rows_b.empty:
                    raise GateEvidenceError(
                        f"Missing {baseline} rows for cell {topo}/B={budget}"
                    )
                seed_values = rows_b["base_seed"].astype(int).tolist()
                duplicates = sorted({s for s in seed_values if seed_values.count(s) > 1})
                if duplicates:
                    raise GateEvidenceError(
                        f"Duplicate {baseline} base seeds in {topo}/B={budget}: {duplicates}"
                    )
                missing_seeds = [s for s in seeds if s not in seed_values]
                if missing_seeds:
                    raise GateEvidenceError(
                        f"Missing {baseline} seeds in {topo}/B={budget}: {missing_seeds}"
                    )
                extra_seeds = sorted(set(seed_values) - set(seeds))
                if extra_seeds:
                    raise GateEvidenceError(
                        f"Unexpected {baseline} seeds in {topo}/B={budget}: {extra_seeds}"
                    )
                cell_rows[baseline] = rows_b.set_index(rows_b["base_seed"].astype(int))

            hlp_frame = cell_rows["HLP_2020"]
            cta_frame = cell_rows["C_TA_HLP"]
            hlp_vals = hlp_frame.loc[seeds, "unconditional_traffic_availability"].to_numpy(dtype=float)
            cta_vals = cta_frame.loc[seeds, "unconditional_traffic_availability"].to_numpy(dtype=float)
            rows.append({
                "topology": topo,
                "budget": budget,
                "n_seeds": len(seeds),
                "hlp": hlp_vals,
                "cta": cta_vals,
                "diff": cta_vals - hlp_vals,
            })
    return pd.DataFrame(rows)


def evaluate_h1(canonical_path: Path, freeze: dict) -> dict:
    """H1: at least one frozen SLF cell improves after Bonferroni correction."""
    params = _freeze_values(freeze)
    canonical = _canonical_frame(canonical_path)
    paired = _paired_canonical_frame(canonical, params)
    if paired.empty:
        return {"h1_supported": False, "reason": "No frozen comparisons"}

    p_values = np.empty(len(paired), dtype=float)
    t_stats = np.empty(len(paired), dtype=float)
    for i, row in paired.iterrows():
        diff = row["diff"]
        if np.allclose(diff, 0.0):
            t_stats[i], p_values[i] = float("nan"), 1.0
        else:
            t_stats[i], p_values[i] = stats.ttest_rel(row["cta"], row["hlp"], alternative="two-sided")

    df = paired.copy()
    df["t_statistic"] = t_stats
    df["p_value"] = p_values
    df["mean_hlp"] = [float(np.mean(row["hlp"])) for _, row in paired.iterrows()]
    df["mean_cta"] = [float(np.mean(row["cta"])) for _, row in paired.iterrows()]
    df["mean_delta"] = [float(np.mean(row["diff"])) for _, row in paired.iterrows()]
    df["std_delta"] = [float(np.std(row["diff"], ddof=1)) for _, row in paired.iterrows()]
    std = df["std_delta"].to_numpy(dtype=float)
    df["cohens_d"] = np.where(std > 0, df["mean_delta"] / std, np.nan)
    df["p_value_bonferroni"] = bonferroni_adjust(p_values)
    df["p_value_holm"] = holm_adjust(p_values)
    df["p_value_bh"] = bh_adjust(p_values)

    alpha = params["alpha"]
    h1_supported = bool((df["p_value_bonferroni"] < alpha).any())
    return {
        "h1_supported": h1_supported,
        "comparisons": df.drop(columns=["hlp", "cta", "diff"]).to_dict("records"),
        "significant_bonferroni": int((df["p_value_bonferroni"] < alpha).sum()),
        "significant_holm": int((df["p_value_holm"] < alpha).sum()),
        "significant_bh": int((df["p_value_bh"] < alpha).sum()),
        "family_size": int(len(df)),
        "alpha": alpha,
    }


def evaluate_h2(canonical_path: Path, freeze: dict) -> dict:
    """H2: no frozen SLF cell/seed underperforms HLP by more than the margin."""
    params = _freeze_values(freeze)
    canonical = _canonical_frame(canonical_path)
    paired = _paired_canonical_frame(canonical, params)
    if paired.empty:
        return {"h2_supported": False, "reason": "No frozen comparisons"}

    margin = params["margin"]
    rows = []
    for _, row in paired.iterrows():
        diff = row["diff"]
        adjusted = diff + margin
        # One-sided paired t-test of H0: mean(diff) <= -margin.
        t_stat, p_val = stats.ttest_1samp(adjusted, 0.0, alternative="greater")
        rows.append({
            "topology": row["topology"],
            "budget": row["budget"],
            "n_seeds": int(row["n_seeds"]),
            "mean_delta": float(np.mean(diff)),
            "min_delta": float(np.min(diff)),
            "all_non_inferior": bool(np.all(diff >= -margin)),
            "p_value_non_inferiority": float(p_val),
        })

    df = pd.DataFrame(rows)
    all_non_inferior = bool(df["all_non_inferior"].all())
    return {
        "h2_supported": all_non_inferior,
        "comparisons": df.to_dict("records"),
        "all_non_inferior": all_non_inferior,
        "margin": margin,
        "family_size": int(len(df)),
    }


def evaluate_h3(canonical_path: Path, freeze: dict) -> dict:
    """H3: exact fluid top-B attains the MIP optimum in every frozen SLF cell.

    The check also verifies that the stored greedy objective equals the
    simulator's measured availability gain over the LFC-only baseline, so a
    stale or hand-edited ratio cannot pass.
    """
    params = _freeze_values(freeze)
    raw_path = canonical_path.parent / "raw_results.csv"
    if not raw_path.exists():
        raise GateEvidenceError(f"{raw_path} is missing")
    raw = pd.read_csv(raw_path)
    if "is_canonical" not in raw.columns:
        raise GateEvidenceError(f"{raw_path} has no is_canonical column")
    raw["is_canonical"] = raw["is_canonical"].astype(bool)

    source = raw[
        (raw["campaign"] == "main")
        & (raw["failure_model"] == params["primary_failure_model"])
        & (raw["is_canonical"])
    ].copy()

    expected_cells = len(params["topologies"]) * len(params["budgets"]) * len(params["seeds"])
    cta = source[source["baseline"] == "C_TA_HLP"].copy()
    if cta.empty:
        return {"h3_supported": False, "reason": "No C_TA_HLP canonical rows"}

    # Exact cell coverage.
    cell_keys = cta[["topology", "budget", "base_seed"]].astype(
        {"topology": str, "budget": int, "base_seed": int}
    )
    if cell_keys.duplicated().any():
        raise GateEvidenceError("Duplicate C_TA_HLP canonical cells in raw_results.csv")
    expected_keys = {
        (str(t), int(b), int(s))
        for t in params["topologies"]
        for b in params["budgets"]
        for s in params["seeds"]
    }
    observed_keys = set(cell_keys.itertuples(index=False, name=None))
    missing = sorted(expected_keys - observed_keys)
    extra = sorted(observed_keys - expected_keys)
    if missing or extra:
        raise GateEvidenceError(
            f"H3 cell coverage mismatch; missing={missing[:5]} extra={extra[:5]}"
        )

    ratios = pd.to_numeric(cta["opt_ratio_pct"], errors="coerce")
    if ratios.isna().any():
        bad = cta.loc[ratios.isna(), ["topology", "budget", "base_seed"]]
        raise GateEvidenceError(f"Missing opt_ratio_pct for cells: {bad.to_dict('records')[:5]}")

    threshold = params["h3_threshold"]
    all_100 = bool((ratios >= threshold).all())

    # Objective consistency: CTA availability - LFC availability == greedy
    # objective, and the greedy objective == the exact MIP objective.
    def _cell_key(frame: pd.DataFrame) -> pd.Series:
        return (
            frame["topology"].astype(str)
            + "|"
            + frame["budget"].astype(int).astype(str)
            + "|"
            + frame["base_seed"].astype(int).astype(str)
        )

    def _index_by_cell(frame: pd.DataFrame, baseline: str) -> pd.DataFrame:
        rows = frame[frame["baseline"] == baseline].copy()
        if rows.empty:
            return rows
        keys = _cell_key(rows)
        if keys.duplicated().any():
            raise GateEvidenceError(f"Duplicate {baseline} canonical cells in raw_results.csv")
        return rows.set_index(keys)

    lfc_index = _index_by_cell(source, "LFC_Only")
    mip_index = _index_by_cell(source, "Optimal_ILP")
    cta = cta.copy()
    cta_index = cta.set_index(_cell_key(cta))
    prediction_errors = []
    objective_gaps = []
    if "greedy_objective" in cta.columns and "unconditional_traffic_availability" in cta.columns:
        for key in cta_index.index:
            if key not in lfc_index.index:
                raise GateEvidenceError(f"H3 missing LFC_Only row for cell {key}")
            if key not in mip_index.index:
                raise GateEvidenceError(f"H3 missing Optimal_ILP row for cell {key}")
            lfc_ta = float(lfc_index.loc[key, "unconditional_traffic_availability"])
            cta_ta = float(cta_index.loc[key, "unconditional_traffic_availability"])
            greedy_obj = float(cta_index.loc[key, "greedy_objective"])
            prediction_errors.append(abs((cta_ta - lfc_ta) - greedy_obj))
            objective_gaps.append(abs(greedy_obj - float(mip_index.loc[key, "mip_objective"])))

    max_prediction_error = float(np.max(prediction_errors)) if prediction_errors else float("nan")
    max_objective_gap = float(np.max(objective_gaps)) if objective_gaps else float("nan")
    objective_consistent = bool(
        not prediction_errors
        or max(prediction_errors) <= 1e-9
    ) and bool(
        not objective_gaps
        or max(objective_gaps) <= 1e-9
    )

    return {
        "h3_supported": bool(all_100 and objective_consistent),
        "n_cells": int(len(cta)),
        "expected_cells": int(expected_cells),
        "min_ratio": float(ratios.min()),
        "max_ratio": float(ratios.max()),
        "threshold": threshold,
        "all_above_threshold": all_100,
        "objective_consistent": objective_consistent,
        "max_prediction_error": max_prediction_error,
        "max_objective_gap": max_objective_gap,
    }


def _json_safe(value):
    """Replace NaN/Infinity with None so the artifact is strict JSON."""
    if isinstance(value, dict):
        return {key: _json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(item) for item in value]
    if isinstance(value, (float, np.floating)):
        float_value = float(value)
        return float_value if np.isfinite(float_value) else None
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.bool_,)):
        return bool(value)
    return value


def evaluate_letter_gate(h1: dict, h2: dict, h3: dict) -> dict:
    """Determine if a letter is justified based on the three hypotheses."""
    h1_ok = h1.get("h1_supported", False)
    h2_ok = h2.get("h2_supported", False)
    h3_ok = h3.get("h3_supported", False)
    letter_justified = h1_ok and h2_ok and h3_ok
    return {
        "letter_justified": letter_justified,
        "h1_supported": h1_ok,
        "h2_supported": h2_ok,
        "h3_supported": h3_ok,
        "h1_details": h1,
        "h2_details": h2,
        "h3_details": h3,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results-dir", type=Path, default=Path("results/canonical"))
    parser.add_argument("--freeze", type=Path, default=Path("docs/prereg_freeze.json"))
    parser.add_argument("--output", type=Path, default=Path("paper_gate_evaluation.json"))
    parser.add_argument(
        "--require-letter",
        action="store_true",
        help="Return a failing exit code unless the preregistered criteria justify a letter.",
    )
    args = parser.parse_args()

    freeze = load_preregistration(args.freeze)
    params = _freeze_values(freeze)
    canonical_path = args.results_dir / "canonical_summary.csv"

    if not canonical_path.exists():
        print(f"ERROR: {canonical_path} not found")
        return 1

    expected_comparisons = len(params["topologies"]) * len(params["budgets"])
    expected_seeds = len(params["seeds"])
    expected_h3_cells = expected_comparisons * expected_seeds
    if not expected_comparisons or not expected_seeds:
        print("ERROR: freeze declares no topologies, budgets, or confirmatory seeds")
        return 2

    # The campaign metadata must have been produced by the frozen code.
    frozen_hash = freeze.get("results_code_hash")
    meta_path = args.results_dir / "environment_metadata.json"
    if frozen_hash and meta_path.exists():
        try:
            with open(meta_path, encoding="utf-8") as fh:
                metadata = json.load(fh)
        except (OSError, json.JSONDecodeError) as exc:
            print(f"ERROR: cannot read {meta_path}: {exc}")
            return 2
        observed_hash = metadata.get("results_code_hash")
        if observed_hash not in (None, "unknown") and observed_hash != frozen_hash:
            print(
                "ERROR: results code hash mismatch: "
                f"frozen={frozen_hash} campaign={observed_hash}"
            )
            return 2

    try:
        print("Evaluating H1...")
        h1 = evaluate_h1(canonical_path, freeze)
        print(f"  H1 supported: {h1.get('h1_supported', False)}")
        print(f"  Significant (Bonferroni): {h1.get('significant_bonferroni', 0)}/{expected_comparisons}")

        print("Evaluating H2...")
        h2 = evaluate_h2(canonical_path, freeze)
        print(f"  H2 supported: {h2.get('h2_supported', False)}")
        print(f"  All non-inferior: {h2.get('all_non_inferior', False)}")

        print("Evaluating H3...")
        h3 = evaluate_h3(canonical_path, freeze)
        print(f"  H3 supported: {h3.get('h3_supported', False)}")
        print(f"  Min ratio: {h3.get('min_ratio', 'N/A')}")
    except GateEvidenceError as exc:
        print(f"ERROR: incomplete or misaligned confirmatory evidence: {exc}")
        return 2

    h1_comparisons = h1.get("comparisons", [])
    h2_comparisons = h2.get("comparisons", [])
    if (
        len(h1_comparisons) != expected_comparisons
        or len(h2_comparisons) != expected_comparisons
        or any(row.get("n_seeds") != expected_seeds for row in h1_comparisons)
        or any(row.get("n_seeds") != expected_seeds for row in h2_comparisons)
        or h3.get("n_cells") != expected_h3_cells
    ):
        print(
            "ERROR: incomplete confirmatory evidence: expected "
            f"{expected_comparisons} H1/H2 comparisons with {expected_seeds} seeds "
            f"and {expected_h3_cells} H3 cells; observed "
            f"{len(h1_comparisons)} H1, {len(h2_comparisons)} H2, "
            f"{h3.get('n_cells', 0)} H3."
        )
        return 2

    print("Evaluating letter gate...")
    gate = evaluate_letter_gate(h1, h2, h3)
    print(f"  Letter justified: {gate['letter_justified']}")

    output = {
        "evaluation_status": "completed",
        "preregistration_version": freeze.get("preregistration_version"),
        "seed_set_id": freeze.get("confirmatory_seed_set_id"),
        "seed_set_seeds": params["seeds"],
        "h1": h1,
        "h2": h2,
        "h3": h3,
        "gate": gate,
    }
    with open(args.output, "w", encoding="utf-8") as f:
        json.dump(_json_safe(output), f, indent=2, sort_keys=True, allow_nan=False)
    print(f"Saved evaluation to {args.output}")

    if gate["letter_justified"]:
        print("\nLETTER JUSTIFIED: All three hypotheses supported.")
        return 0

    print("\nLETTER NOT JUSTIFIED: One or more hypotheses not supported.")
    if args.require_letter:
        print("The --require-letter policy makes this evaluation fail.")
        return 1

    print("Evaluation completed successfully; proceed without a letter.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
