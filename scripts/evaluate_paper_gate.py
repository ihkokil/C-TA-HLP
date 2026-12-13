"""Evaluate confirmatory evidence against preregistered hypotheses (Phase 5 paper gate)."""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.claims import load_claims, evaluate_claim


def load_preregistration(freeze_path: Path) -> dict:
    """Load the preregistration freeze JSON."""
    with open(freeze_path, encoding="utf-8") as f:
        return json.load(f)


def evaluate_h1(canonical_path: Path, freeze: dict) -> dict:
    """Evaluate H1: C-TA-HLP improves unconditional traffic availability over HLP_2020 on SNDlib under SLF.

    Test: Paired two-sided t-test over 5 canonical base seeds.
    Family: 4 topologies x 4 budgets = 16 comparisons.
    Corrections: Bonferroni, Holm, Benjamini-Hochberg.
    """
    # Load canonical summary
    canonical = pd.read_csv(canonical_path)
    canonical["is_canonical"] = canonical["is_canonical"].astype(bool)

    # Filter for SLF canonical rows
    slf_canonical = canonical[
        (canonical["campaign"] == "main")
        & (canonical["failure_model"] == "SLF")
        & (canonical["is_canonical"])
    ].copy()

    # Pivot to get HLP_2020 and C_TA_HLP per topology/budget/seed
    hlp = slf_canonical[slf_canonical["baseline"] == "HLP_2020"].sort_values(
        ["topology", "budget", "base_seed"]
    )
    cta = slf_canonical[slf_canonical["baseline"] == "C_TA_HLP"].sort_values(
        ["topology", "budget", "base_seed"]
    )

    results = []
    for topo in ["abilene", "geant", "germany50", "nobel-eu"]:
        for budget in [2, 4, 6, 8]:
            hlp_sub = hlp[(hlp["topology"] == topo) & (hlp["budget"] == budget)]
            cta_sub = cta[(cta["topology"] == topo) & (cta["budget"] == budget)]

            if len(hlp_sub) == 0 or len(cta_sub) == 0:
                continue

            # Align by base_seed
            hlp_sorted = hlp_sub.sort_values("base_seed")
            cta_sorted = cta_sub.sort_values("base_seed")

            n = min(len(hlp_sorted), len(cta_sorted))
            if n < 2:
                continue

            hlp_vals = hlp_sorted.head(n)["unconditional_traffic_availability"].values
            cta_vals = cta_sorted.head(n)["unconditional_traffic_availability"].values
            diff = cta_vals - hlp_vals

            # Paired t-test
            from scipy import stats
            if np.allclose(diff, 0.0):
                t_stat, p_val = float("nan"), 1.0
            else:
                t_stat, p_val = stats.ttest_rel(cta_vals, hlp_vals, alternative="two-sided")

            # Effect size
            std = float(np.std(diff, ddof=1)) if n > 1 else 0.0
            cohens_d = float(np.mean(diff) / std) if std > 0 else float("nan")

            results.append({
                "topology": topo,
                "budget": budget,
                "n_seeds": n,
                "mean_hlp": float(np.mean(hlp_vals)),
                "mean_cta": float(np.mean(cta_vals)),
                "mean_delta": float(np.mean(diff)),
                "std_delta": float(np.std(diff, ddof=1)) if n > 1 else 0.0,
                "t_statistic": float(t_stat),
                "p_value": float(p_val),
                "cohens_d": cohens_d,
            })

    df = pd.DataFrame(results)
    if df.empty:
        return {"h1_supported": False, "reason": "No valid comparisons"}

    # Apply multiplicity corrections
    p_values = df["p_value"].values
    df["p_value_bonferroni"] = np.minimum(1.0, p_values * len(p_values))
    # Holm
    sorted_idx = np.argsort(p_values)
    m = len(p_values)
    holm = np.zeros(m)
    running = 0.0
    for rank, idx in enumerate(sorted_idx):
        running = max(running, (m - rank) * p_values[idx])
        holm[idx] = min(1.0, running)
    df["p_value_holm"] = holm
    # BH
    bh = np.zeros(m)
    running = 1.0
    for rank in range(m - 1, -1, -1):
        idx = sorted_idx[rank]
        running = min(running, m * p_values[idx] / (rank + 1))
        bh[idx] = min(1.0, running)
    df["p_value_bh"] = bh

    # H1 supported if any comparison is significant after Bonferroni
    h1_supported = bool((df["p_value_bonferroni"] < 0.05).any())

    return {
        "h1_supported": h1_supported,
        "comparisons": df.to_dict("records"),
        "significant_bonferroni": int((df["p_value_bonferroni"] < 0.05).sum()),
        "significant_holm": int((df["p_value_holm"] < 0.05).sum()),
        "significant_bh": int((df["p_value_bh"] < 0.05).sum()),
    }


def evaluate_h2(canonical_path: Path, freeze: dict) -> dict:
    """Evaluate H2: C-TA-HLP never underperforms HLP_2020 on any cell.

    Test: One-sided paired test H0: delta <= -0.001 vs H1: delta > -0.001.
    """
    canonical = pd.read_csv(canonical_path)
    canonical["is_canonical"] = canonical["is_canonical"].astype(bool)

    slf_canonical = canonical[
        (canonical["campaign"] == "main")
        & (canonical["failure_model"] == "SLF")
        & (canonical["is_canonical"])
    ].copy()

    hlp = slf_canonical[slf_canonical["baseline"] == "HLP_2020"].sort_values(
        ["topology", "budget", "base_seed"]
    )
    cta = slf_canonical[slf_canonical["baseline"] == "C_TA_HLP"].sort_values(
        ["topology", "budget", "base_seed"]
    )

    results = []
    for topo in ["abilene", "geant", "germany50", "nobel-eu"]:
        for budget in [2, 4, 6, 8]:
            hlp_sub = hlp[(hlp["topology"] == topo) & (hlp["budget"] == budget)]
            cta_sub = cta[(cta["topology"] == topo) & (cta["budget"] == budget)]

            if len(hlp_sub) == 0 or len(cta_sub) == 0:
                continue

            hlp_sorted = hlp_sub.sort_values("base_seed")
            cta_sorted = cta_sub.sort_values("base_seed")

            n = min(len(hlp_sorted), len(cta_sorted))
            if n < 2:
                continue

            hlp_vals = hlp_sorted.head(n)["unconditional_traffic_availability"].values
            cta_vals = cta_sorted.head(n)["unconditional_traffic_availability"].values
            diff = cta_vals - hlp_vals

            # One-sided test: H0: mean(diff) <= -0.001 vs H1: mean(diff) > -0.001
            from scipy import stats
            margin = 0.001
            adjusted_diff = diff + margin
            t_stat, p_val = stats.ttest_1samp(adjusted_diff, 0.0, alternative="greater")

            # Also check if all individual deltas are >= -margin
            all_non_inferior = bool(np.all(diff >= -0.001))

            results.append({
                "topology": topo,
                "budget": budget,
                "n_seeds": n,
                "mean_delta": float(np.mean(diff)),
                "min_delta": float(np.min(diff)),
                "all_non_inferior": all_non_inferior,
                "p_value_non_inferiority": float(p_val),
            })

    df = pd.DataFrame(results)
    if df.empty:
        return {"h2_supported": False, "reason": "No valid comparisons"}

    # H2 supported if all cells are non-inferior
    h2_supported = bool(df["all_non_inferior"].all())

    return {
        "h2_supported": h2_supported,
        "comparisons": df.to_dict("records"),
        "all_non_inferior": bool(df["all_non_inferior"].all()),
    }


def evaluate_h3(canonical_path: Path, freeze: dict) -> dict:
    """Evaluate H3: Optimality ratio is 100% on all SNDlib cells under SLF."""
    raw = pd.read_csv(canonical_path.parent / "raw_results.csv")
    raw["is_canonical"] = raw["is_canonical"].astype(bool)

    slf_main = raw[
        (raw["campaign"] == "main")
        & (raw["failure_model"] == "SLF")
        & (raw["is_canonical"])
        & (raw["baseline"] == "C_TA_HLP")
    ].copy()

    if slf_main.empty:
        return {"h3_supported": False, "reason": "No C_TA_HLP canonical rows"}

    ratios = pd.to_numeric(slf_main["opt_ratio_pct"], errors="coerce").dropna()
    if ratios.empty:
        return {"h3_supported": False, "reason": "No valid opt_ratio_pct values"}

    all_100 = bool((ratios >= 99.999).all())
    min_ratio = float(ratios.min())
    max_ratio = float(ratios.max())
    n_cells = len(ratios)

    return {
        "h3_supported": all_100,
        "n_cells": int(n_cells),
        "min_ratio": float(min_ratio),
        "max_ratio": float(max_ratio),
        "all_100": all_100,
    }


def evaluate_letter_gate(h1: dict, h2: dict, h3: dict) -> dict:
    """Determine if a letter is justified based on the three hypotheses.

    Letter criteria (from preregistration):
    - H1 must be supported (significant improvement on at least one cell after correction)
    - H2 must be supported (never underperforms on any cell)
    - H3 must be supported (100% optimality ratio on all SNDlib cells)

    All three must pass for a letter to be justified.
    """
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
    canonical_path = args.results_dir / "canonical_summary.csv"

    if not canonical_path.exists():
        print(f"ERROR: {canonical_path} not found")
        return 1

    print("Evaluating H1...")
    h1 = evaluate_h1(canonical_path, freeze)
    print(f"  H1 supported: {h1.get('h1_supported', False)}")
    print(f"  Significant (Bonferroni): {h1.get('significant_bonferroni', 0)}/16")

    print("Evaluating H2...")
    h2 = evaluate_h2(canonical_path, freeze)
    print(f"  H2 supported: {h2.get('h2_supported', False)}")
    print(f"  All non-inferior: {h2.get('all_non_inferior', False)}")

    print("Evaluating H3...")
    h3 = evaluate_h3(canonical_path, freeze)
    print(f"  H3 supported: {h3.get('h3_supported', False)}")
    print(f"  Min ratio: {h3.get('min_ratio', 'N/A')}")

    # A completed evaluation must include the full frozen family and every
    # confirmatory seed. Missing inputs are an execution/data failure; they
    # must not be mistaken for a valid negative paper-path decision.
    cells = freeze.get("cells", {})
    expected_comparisons = len(cells.get("topologies", [])) * len(cells.get("budgets", []))
    expected_seeds = freeze.get("confirmatory_seed_set_seeds", [])
    expected_h3_cells = expected_comparisons * len(expected_seeds)
    h1_comparisons = h1.get("comparisons", [])
    h2_comparisons = h2.get("comparisons", [])
    if (
        not expected_comparisons
        or not expected_seeds
        or len(h1_comparisons) != expected_comparisons
        or len(h2_comparisons) != expected_comparisons
        or any(row.get("n_seeds") != len(expected_seeds) for row in h1_comparisons)
        or any(row.get("n_seeds") != len(expected_seeds) for row in h2_comparisons)
        or h3.get("n_cells") != expected_h3_cells
    ):
        print(
            "ERROR: incomplete confirmatory evidence: expected "
            f"{expected_comparisons} H1/H2 comparisons with {len(expected_seeds)} seeds "
            f"and {expected_h3_cells} H3 cells; observed "
            f"{len(h1_comparisons)} H1, {len(h2_comparisons)} H2, "
            f"{h3.get('n_cells', 0)} H3."
        )
        return 2

    print("Evaluating letter gate...")
    gate = evaluate_letter_gate(h1, h2, h3)
    print(f"  Letter justified: {gate['letter_justified']}")

    # Save evaluation
    output = {
        "evaluation_status": "completed",
        "h1": h1,
        "h2": h2,
        "h3": h3,
        "gate": gate,
    }
    with open(args.output, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2, sort_keys=True)
    print(f"Saved evaluation to {args.output}")

    if gate["letter_justified"]:
        print("\n✓ LETTER JUSTIFIED: All three hypotheses supported.")
        return 0

    print("\n✗ LETTER NOT JUSTIFIED: One or more hypotheses not supported.")
    if args.require_letter:
        print("The --require-letter policy makes this evaluation fail.")
        return 1

    # A negative scientific decision is a valid evaluation, not a software
    # failure. The preregistered paper-path plan explicitly permits proceeding
    # without a letter when its thresholds are not met.
    print("Evaluation completed successfully; proceed without a letter.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
