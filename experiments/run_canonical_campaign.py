"""Canonical evaluation campaign for C-TA-HLP.

This is the **single** campaign whose outputs back every number in the
manuscript.  It replaces the three overlapping, mutually inconsistent
campaigns that previously existed (``run_comprehensive_campaign.py``,
``run_statistical_experiments.py`` and ``run_evaluator_campaign.py``) and
fixes the provenance defects the Q1-readiness audit documented:

* the failure model is recorded in **every** row (``SLF`` / ``SRLG``), so a
  table can no longer be captioned with a failure model it was not
  produced under;
* every row carries the ``traffic_perturbation_seed`` that produced it and
  an ``is_canonical`` flag, so the canonical (unperturbed) run can never be
  contaminated with a perturbed replicate;
* every row carries the MIP provenance (``mip_status``, ``mip_gap``,
  ``mip_objective``) and the greedy objective, so the optimality ratio is
  recomputable from the raw file;
* the optimality ratio is ``100 * W(greedy) / W(MIP)`` over the *same*
  objective and the *same* per-scenario capacity constraints, and it is
  therefore a real bound (never above 100 %).

The evaluation itself is **exact**: the SLF model enumerates all
``|E| + 1`` scenarios and the SRLG model enumerates all ``g + 1``
conduit-failure scenarios, so there is no Monte-Carlo variance in the
canonical rows.  The statistical claims are made on the *traffic
uncertainty* campaign, where the independent replicates are independent
demand matrices (not Monte-Carlo trials of the same matrix), and the
reported p-values are Bonferroni / Holm / Benjamini--Hochberg corrected
over the stated family.

Usage
-----
::

    python experiments/run_canonical_campaign.py --out-dir results/canonical

Outputs (all under ``--out-dir``)::

    raw_results.csv                  every row of every experiment
    canonical_summary.csv            the canonical (unperturbed) rows
    traffic_uncertainty_stats.csv    paired statistics with corrected p
    headroom_sensitivity.csv         capacity-headroom sweep
    coupling_stress_test.csv         synthetic topologies: greedy vs MIP
    statistical_comparisons.csv      canonical HLP vs C-TA-HLP rows
    environment_metadata.json        command line, versions, platform, seeds
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import random
import subprocess
import sys
import time
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd
from scipy import stats

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.append(ROOT)

from src.evaluator import (
    BASELINE_SELECTORS,
    ExperimentConfig,
    build_topology_data,
    compute_estimands,
    load_topology_with_traffic,
    select_cta_hlp,
    select_optimal_ilp,
    to_selection_candidates,
)
from src.evaluator_srlg import (
    SRLG_BASELINE_SELECTORS,
    build_srlg_topology_data,
    compute_estimands_srlg,
    generate_synthetic_srlgs,
    to_selection_candidates_srlg,
)
from src.selection import candidate_weight
from src.utils import ensure_dir, get_logger, stable_seed
from experiments.cli_support import add_execution_arguments, require_ci_execution, select_topologies

log = get_logger("canonical_campaign")

#: Canonical demand matrices are *not* perturbed; the sentinel seed marks
#: them unambiguously in the raw file.
CANONICAL_SEED = -1

#: The methods compared in the paper.  ``Max_Traffic_Cap`` is the ablation
#: that isolates the contribution of the *per-scenario joint coupling*:
#: it uses the traffic-aware ranking but only checks the capacity of each
#: candidate in isolation.
MAIN_BASELINES = [
    "LFC_Only",
    "Random",
    "HLP_2020",
    "Max_Traffic",
    "Max_Traffic_Cap",
    "C_TA_HLP",
    "Optimal_ILP",
]

#: The stress-test topologies: synthetic ring and grid graphs with a
#: deliberately narrow bypass structure, where the per-scenario capacity
#: coupling actually binds (see ``src/synthetic.py``).
STRESS_TOPOLOGIES = ["ring20", "ring30", "grid5x5"]


# --------------------------------------------------------------------------- #
# Multiplicity correction
# --------------------------------------------------------------------------- #

def bonferroni_adjust(p_values: Sequence[float]) -> np.ndarray:
    """Bonferroni step-up adjusted p-values (NaN entries stay NaN)."""
    p = np.asarray(p_values, dtype=float)
    finite = np.isfinite(p)
    out = np.full(p.shape, np.nan)
    m = int(finite.sum())
    if m == 0:
        return out
    out[finite] = np.minimum(1.0, p[finite] * m)
    return out


def holm_adjust(p_values: Sequence[float]) -> np.ndarray:
    """Holm--Bonferroni step-down adjusted p-values (NaN entries stay NaN)."""
    p = np.asarray(p_values, dtype=float)
    finite = np.isfinite(p)
    out = np.full(p.shape, np.nan)
    m = int(finite.sum())
    if m == 0:
        return out
    idx = np.flatnonzero(finite)
    order = idx[np.argsort(p[idx])]
    running = 0.0
    for rank, i in enumerate(order):
        running = max(running, (m - rank) * p[i])
        out[i] = min(1.0, running)
    return out


def bh_adjust(p_values: Sequence[float]) -> np.ndarray:
    """Benjamini--Hochberg adjusted p-values.

    NaN p-values are **excluded from the ranking** and stay NaN in the
    output.  The previous implementation ranked NaN as if it were the
    smallest value, which produced adjusted p-values that were *smaller*
    than the raw ones -- an impossibility that silently manufactured
    significance.
    """
    p = np.asarray(p_values, dtype=float)
    finite = np.isfinite(p)
    out = np.full(p.shape, np.nan)
    m = int(finite.sum())
    if m == 0:
        return out
    idx = np.flatnonzero(finite)
    order = idx[np.argsort(p[idx])]
    running = 1.0
    for rank in range(m - 1, -1, -1):
        i = order[rank]
        running = min(running, m * p[i] / (rank + 1))
        out[i] = min(1.0, running)
    return out


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #

def perturb_traffic(
    traffic: Dict[Tuple[int, int], float],
    seed: int,
    std: float,
) -> Dict[Tuple[int, int], float]:
    """Multiplicative Gaussian perturbation of a demand matrix."""
    rng = random.Random(seed)
    return {
        (s, d): value * max(0.05, 1.0 + rng.gauss(0.0, std))
        for (s, d), value in traffic.items()
    }


def _indexed_by_replicate(group: pd.DataFrame, baseline: str, key) -> pd.DataFrame:
    """Return one baseline's rows indexed by replicate, rejecting duplicates."""
    rows = group[group["baseline"] == baseline]
    if rows.empty:
        return pd.DataFrame()
    if rows["replicate"].duplicated().any():
        duplicates = sorted(rows.loc[rows["replicate"].duplicated(), "replicate"].tolist())
        raise ValueError(
            f"Duplicate {baseline} replicates in cell {key}: {duplicates}"
        )
    return rows.set_index("replicate")


def _load_seed_sets(seed_sets: Dict) -> Dict[str, Dict]:
    """Normalise ``config/seed_sets.json`` across format versions.

    Format 2 declares a ``seed_sets`` mapping keyed by seed-set ID.  Format 1
    used top-level ``exploratory`` / ``confirmatory`` entries.  Both are
    accepted so that historical configurations remain readable, but the v2
    file is the only one that may declare fresh confirmatory seeds.
    """
    if seed_sets.get("format_version", 1) >= 2:
        raw = seed_sets.get("seed_sets", {})
        out: Dict[str, Dict] = {}
        for seed_set_id, entry in raw.items():
            seeds = list(entry.get("seeds", []))
            if not seeds:
                raise ValueError(f"Seed set {seed_set_id!r} has no seeds")
            out[seed_set_id] = {"id": seed_set_id, "seeds": seeds, "entry": entry}
        return out

    out = {}
    for name in ("exploratory", "confirmatory"):
        entry = seed_sets.get(name)
        if not entry:
            continue
        seed_set_id = entry["id"]
        out[seed_set_id] = {"id": seed_set_id, "seeds": list(entry["seeds"]), "entry": entry}
    return out


def _indexed_by_base_seed(group: pd.DataFrame, baseline: str, key) -> pd.DataFrame:
    """Return one baseline's canonical rows indexed by base seed."""
    rows = group[group["baseline"] == baseline]
    if rows.empty:
        return pd.DataFrame()
    if rows["base_seed"].duplicated().any():
        duplicates = sorted(rows.loc[rows["base_seed"].duplicated(), "base_seed"].tolist())
        raise ValueError(
            f"Duplicate {baseline} base seeds in cell {key}: {duplicates}"
        )
    return rows.set_index("base_seed")


def run_cell_slf(
    topology,
    budget: int,
    baseline: str,
    traffic: Dict[Tuple[int, int], float],
    traffic_perturbation_seed: int,
    replicate_idx: int,
    crn_seed: int,
    estimands: Sequence[str],
) -> Dict:
    """Run one cell of the **single-link-failure** model."""
    diagnostics: Dict = {}
    if baseline == "Random":
        select_seed = crn_seed + stable_seed(baseline, budget, replicate_idx)
        selected = BASELINE_SELECTORS[baseline](topology, budget, seed=select_seed)
    else:
        selected = BASELINE_SELECTORS[baseline](topology, budget, diagnostics=diagnostics)

    estimand_results = compute_estimands(topology, selected, list(estimands))

    row: Dict = {
        "campaign": "main",
        "failure_model": "SLF",
        "budget": budget,
        "baseline": baseline,
        "replicate": replicate_idx,
        "traffic_perturbation_seed": traffic_perturbation_seed,
        "is_canonical": traffic_perturbation_seed == CANONICAL_SEED,
        "num_protected_links": len(selected),
        "protected_links": ";".join(f"{u}-{v}" for u, v in sorted(selected)),
        "traffic_total": sum(topology.traffic.values()),
        "num_scenarios": len(topology.scenarios),
    }
    row.update(diagnostics)
    for estimand, sim_res in estimand_results.items():
        prefix = f"{estimand}_"
        row[f"{prefix}traffic_availability"] = sim_res.traffic_availability
        row[f"{prefix}topological_availability"] = sim_res.topological_availability
        row[f"{prefix}mean_mlu"] = sim_res.mean_max_link_utilization
        row[f"{prefix}peak_mlu"] = sim_res.peak_max_link_utilization
        row[f"{prefix}capacity_drops"] = sim_res.expected_capacity_drops
        row[f"{prefix}dropped_volume"] = sim_res.expected_dropped_volume
        row[f"{prefix}dropped_flows"] = sim_res.expected_dropped_flows
    return row


def run_cell_srlg(
    topology,
    budget: int,
    baseline: str,
    traffic: Dict[Tuple[int, int], float],
    traffic_perturbation_seed: int,
    replicate_idx: int,
    crn_seed: int,
    estimands: Sequence[str],
) -> Dict:
    """Run one cell of the **SRLG** model."""
    diagnostics: Dict = {}
    if baseline == "Random":
        select_seed = crn_seed + stable_seed(baseline, budget, replicate_idx)
        selected = SRLG_BASELINE_SELECTORS[baseline](topology, budget, seed=select_seed)
    else:
        selected = SRLG_BASELINE_SELECTORS[baseline](topology, budget, diagnostics=diagnostics)

    estimand_results = compute_estimands_srlg(topology, selected, list(estimands))

    row: Dict = {
        "campaign": "main",
        "failure_model": "SRLG",
        "budget": budget,
        "baseline": baseline,
        "replicate": replicate_idx,
        "traffic_perturbation_seed": traffic_perturbation_seed,
        "is_canonical": traffic_perturbation_seed == CANONICAL_SEED,
        "num_protected_links": len(selected),
        "protected_links": ";".join(f"{u}-{v}" for u, v in sorted(selected)),
        "traffic_total": sum(topology.traffic.values()),
        "num_scenarios": len(topology.srlg_scenarios),
    }
    row.update(diagnostics)
    for estimand, sim_res in estimand_results.items():
        prefix = f"{estimand}_"
        row[f"{prefix}traffic_availability"] = sim_res.traffic_availability
        row[f"{prefix}topological_availability"] = sim_res.topological_availability
        row[f"{prefix}mean_mlu"] = sim_res.mean_max_link_utilization
        row[f"{prefix}peak_mlu"] = sim_res.peak_max_link_utilization
        row[f"{prefix}capacity_drops"] = sim_res.expected_capacity_drops
        row[f"{prefix}dropped_volume"] = sim_res.expected_dropped_volume
        row[f"{prefix}dropped_flows"] = sim_res.expected_dropped_flows
    return row


def optimality_ratio(greedy_row: Dict, mip_row: Dict) -> float:
    """``100 * W(greedy) / W(MIP)`` -- a real upper-bound ratio.

    The greedy and the MIP optimise the *same* objective over the *same*
    per-scenario feasible region, so the ratio never exceeds 100 %.  It is
    ``NaN`` when the cell has no feasible candidate at all (both
    objectives are zero), which is reported as ``n/a`` rather than as a
    misleading 0 %.
    """
    greedy = greedy_row.get("greedy_objective")
    mip = mip_row.get("mip_objective")
    if greedy is None or mip is None:
        return float("nan")
    greedy = float(greedy)
    mip = float(mip)
    if np.isnan(greedy) or np.isnan(mip):
        return float("nan")
    if mip <= 0.0:
        return float("nan")
    return 100.0 * greedy / mip


def _cell_key(row: Dict) -> Tuple:
    """Key that identifies the *cell* a row belongs to.

    ``NaN`` is not equal to itself, so a float headroom factor that is
    missing would split one cell into two.  The key therefore uses the
    string ``"na"`` for a missing headroom factor.

    The key contains the **base seed**.  The canonical campaign evaluates
    every topology under several base seeds; the seed fixes the per-link
    failure-probability draw, so two seeds are two different experiments
    and each of them has its own optimality ratio.  Without the seed in the
    key the ratio of all but the last seed was silently dropped, which made
    the shipped raw file report a ratio for a quarter of the cells it
    contains.
    """
    headroom = row.get("headroom_factor")
    headroom = "na" if headroom is None or (isinstance(headroom, float) and np.isnan(headroom)) else headroom
    return (
        row.get("topology"),
        row.get("failure_model"),
        row.get("campaign"),
        headroom,
        row.get("budget"),
        row.get("traffic_perturbation_seed"),
        row.get("base_seed"),
    )


def attach_optimality_ratio(rows: List[Dict]) -> None:
    """Attach the optimality ratio to the C-TA-HLP row of every cell.

    The greedy and the MIP are two *different* rows of the raw file (they
    are two different methods); the ratio belongs to the cell, so it is
    written into both rows to make the cell self-contained.
    """
    cells: Dict[Tuple, Dict[str, Dict]] = {}
    for row in rows:
        cells.setdefault(_cell_key(row), {})[row["baseline"]] = row

    for _key, group in cells.items():
        greedy_row = group.get("C_TA_HLP")
        mip_row = group.get("Optimal_ILP")
        if greedy_row is None or mip_row is None:
            continue
        ratio = optimality_ratio(greedy_row, mip_row)
        greedy_row["opt_ratio_pct"] = ratio
        mip_row["opt_ratio_pct"] = ratio
        greedy_row["opt_ratio_same_set"] = int(
            greedy_row.get("protected_links") == mip_row.get("protected_links")
        )


def recompute_optimality_ratio(raw: pd.DataFrame) -> pd.DataFrame:
    """Recompute the ``opt_ratio_pct`` / ``opt_ratio_same_set`` columns.

    The ratio is a *derived* quantity: it is computed from the greedy and
    the MIP objective of the same cell, both of which are stored in the raw
    file.  Recomputing it from the raw file therefore never changes an
    experiment -- it only repairs a stale or partially filled column, which
    is what the ``--stats-only`` mode needs.
    """
    rows = raw.to_dict("records")
    for row in rows:
        row.pop("opt_ratio_pct", None)
        row.pop("opt_ratio_same_set", None)
    attach_optimality_ratio(rows)
    out = pd.DataFrame(rows)
    if "opt_ratio_pct" in raw.columns:
        out["opt_ratio_pct"] = pd.to_numeric(out["opt_ratio_pct"], errors="coerce")
    return out


# --------------------------------------------------------------------------- #
# Campaign
# --------------------------------------------------------------------------- #

def run_main_campaign(
    topology_names: Sequence[str],
    budgets: Sequence[int],
    baselines: Sequence[str],
    failure_models: Sequence[str],
    headroom_factor: float,
    dataset: str,
    seed: int,
    crn_seed: int,
    estimands: Sequence[str],
    n_perturbations: int,
    perturbation_std: float,
    canonical_seeds: Sequence[int] = (42,),
) -> List[Dict]:
    """Canonical rows + traffic-uncertainty rows for every topology.

    The canonical rows are produced under **several base seeds**.  The seed
    does not change the demand matrix -- SNDlib publishes a *static*
    demand matrix -- but it does change the per-link failure probabilities
    (drawn uniformly from ``[0.001, 0.02]``) and therefore the failure
    model.  Repeating the canonical evaluation over several seeds shows
    how much of a reported difference is due to that draw.

    The traffic-uncertainty campaign uses the **first** canonical seed: its
    replicates are independent *demand matrices*, and mixing several
    failure-probability draws into the same statistical family would
    change what the test measures.
    """
    rows: List[Dict] = []

    for topo_name in topology_names:
        srlgs_cache: Dict[int, Tuple[List, List]] = {}

        for seed_index, base_seed in enumerate(canonical_seeds):
            graph, base_traffic = load_topology_with_traffic(
                topo_name, seed=base_seed, headroom_factor=headroom_factor, dataset=dataset
            )
            srlgs, srlg_probs = generate_synthetic_srlgs(graph, seed=base_seed)

            # ---- canonical demand matrix ---------------------------------
            for failure_model in failure_models:
                if failure_model == "SRLG":
                    topology = build_srlg_topology_data(
                        graph, base_traffic, topo_name, srlgs, srlg_probs, "SRLG"
                    )
                    runner = run_cell_srlg
                else:
                    topology = build_topology_data(graph, base_traffic, topo_name)
                    runner = run_cell_slf

                for budget in budgets:
                    for baseline in baselines:
                        row = runner(
                            topology, budget, baseline, base_traffic,
                            CANONICAL_SEED, 0, crn_seed, estimands,
                        )
                        row["campaign"] = "main"
                        row["topology"] = topo_name
                        row["dataset"] = dataset
                        row["demand_source"] = graph.graph.get("demand_source", "unknown")
                        row["capacity_model"] = graph.graph.get("capacity_model", "unknown")
                        row["headroom_factor"] = headroom_factor
                        row["srlg_count"] = len(srlgs)
                        row["num_nodes"] = graph.number_of_nodes()
                        row["num_edges"] = graph.number_of_edges()
                        row["base_seed"] = base_seed
                        row["seed_index"] = seed_index
                        rows.append(row)

        # ---- traffic uncertainty: independent perturbed demand matrices --
        base_seed = canonical_seeds[0]
        graph, base_traffic = load_topology_with_traffic(
            topo_name, seed=base_seed, headroom_factor=headroom_factor, dataset=dataset
        )
        srlgs, srlg_probs = generate_synthetic_srlgs(graph, seed=base_seed)
        for failure_model in failure_models:
            for rep in range(n_perturbations):
                pert_seed = seed + 10000 + rep * 100 + stable_seed(topo_name) % 100
                perturbed = perturb_traffic(base_traffic, pert_seed, perturbation_std)
                if failure_model == "SRLG":
                    topology = build_srlg_topology_data(
                        graph, perturbed, topo_name, srlgs, srlg_probs, "SRLG"
                    )
                    runner = run_cell_srlg
                else:
                    topology = build_topology_data(graph, perturbed, topo_name)
                    runner = run_cell_slf

                for budget in budgets:
                    for baseline in ("HLP_2020", "C_TA_HLP", "Optimal_ILP"):
                        row = runner(
                            topology, budget, baseline, perturbed,
                            pert_seed, rep, crn_seed, estimands,
                        )
                        row["campaign"] = "traffic_uncertainty"
                        row["topology"] = topo_name
                        row["dataset"] = dataset
                        row["demand_source"] = graph.graph.get("demand_source", "unknown")
                        row["capacity_model"] = graph.graph.get("capacity_model", "unknown")
                        row["headroom_factor"] = headroom_factor
                        row["srlg_count"] = len(srlgs)
                        row["num_nodes"] = graph.number_of_nodes()
                        row["num_edges"] = graph.number_of_edges()
                        row["base_seed"] = base_seed
                        row["seed_index"] = 0
                        rows.append(row)

        log.info("Finished topology %s (%d rows so far)", topo_name, len(rows))

    return rows


def run_headroom_sweep(
    topology_names: Sequence[str],
    budgets: Sequence[int],
    baselines: Sequence[str],
    failure_models: Sequence[str],
    headroom_factors: Sequence[float],
    dataset: str,
    seed: int,
    crn_seed: int,
    estimands: Sequence[str],
    canonical_seed: int = 42,
) -> List[Dict]:
    """Capacity-headroom sweep on the canonical demand matrices."""
    rows: List[Dict] = []
    for topo_name in topology_names:
        base_seed = canonical_seed
        for hf in headroom_factors:
            graph, base_traffic = load_topology_with_traffic(
                topo_name, seed=base_seed, headroom_factor=hf, dataset=dataset
            )
            srlgs, srlg_probs = generate_synthetic_srlgs(graph, seed=base_seed)
            for failure_model in failure_models:
                if failure_model == "SRLG":
                    topology = build_srlg_topology_data(
                        graph, base_traffic, topo_name, srlgs, srlg_probs, "SRLG"
                    )
                    runner = run_cell_srlg
                else:
                    topology = build_topology_data(graph, base_traffic, topo_name)
                    runner = run_cell_slf
                for budget in budgets:
                    for baseline in baselines:
                        row = runner(
                            topology, budget, baseline, base_traffic,
                            CANONICAL_SEED, 0, crn_seed, estimands,
                        )
                        row["campaign"] = "headroom"
                        row["topology"] = topo_name
                        row["dataset"] = dataset
                        row["demand_source"] = graph.graph.get("demand_source", "unknown")
                        row["capacity_model"] = graph.graph.get("capacity_model", "unknown")
                        row["headroom_factor"] = hf
                        row["srlg_count"] = len(srlgs)
                        row["num_nodes"] = graph.number_of_nodes()
                        row["num_edges"] = graph.number_of_edges()
                        row["base_seed"] = base_seed
                        row["seed_index"] = 0
                        rows.append(row)
    return rows


def run_coupling_stress_test(
    topology_names: Sequence[str],
    budgets: Sequence[int],
    headroom_factors: Sequence[float],
    seed: int,
    crn_seed: int,
) -> pd.DataFrame:
    """Greedy vs exact MIP on the synthetic coupling-stress topologies.

    The SNDlib backbones are *meshed*: when a conduit fails, the repair
    paths find a wide bypass and several protected key links can usually
    be repaired at the same time, so the per-scenario capacity coupling
    rarely binds and the greedy attains the MIP optimum in every cell.
    The synthetic ring and grid topologies have a deliberately narrow
    bypass structure; they quantify the approximation quality of the
    greedy **where the coupling binds**.
    """
    rows: List[Dict] = []
    for topo_name in topology_names:
        base_seed = seed + stable_seed(topo_name)
        for hf in headroom_factors:
            graph, traffic = load_topology_with_traffic(
                topo_name, seed=base_seed, headroom_factor=hf, dataset="synthetic"
            )
            srlgs, srlg_probs = generate_synthetic_srlgs(graph, seed=base_seed)
            topology = build_srlg_topology_data(
                graph, traffic, topo_name, srlgs, srlg_probs, "SRLG"
            )
            candidates = to_selection_candidates_srlg(topology)
            feasible = sum(1 for c in candidates if c.feasible)
            for budget in budgets:
                d_greedy: Dict = {}
                d_mip: Dict = {}
                greedy = SRLG_BASELINE_SELECTORS["C_TA_HLP"](
                    topology, budget, diagnostics=d_greedy
                )
                mip = SRLG_BASELINE_SELECTORS["Optimal_ILP"](
                    topology, budget, diagnostics=d_mip
                )
                w_greedy = float(d_greedy.get("greedy_objective", 0.0))
                w_mip = float(d_mip.get("mip_objective", 0.0))
                ratio = 100.0 * w_greedy / w_mip if w_mip > 0 else float("nan")
                res_greedy = compute_estimands_srlg(topology, greedy, ["unconditional"])["unconditional"]
                res_mip = compute_estimands_srlg(topology, mip, ["unconditional"])["unconditional"]
                rows.append({
                    "topology": topo_name,
                    "headroom_factor": hf,
                    "budget": budget,
                    "num_nodes": graph.number_of_nodes(),
                    "num_edges": graph.number_of_edges(),
                    "num_candidates": len(candidates),
                    "num_feasible_candidates": feasible,
                    "greedy_objective": w_greedy,
                    "mip_objective": w_mip,
                    "opt_ratio_pct": ratio,
                    "same_set": int(greedy == mip),
                    "mip_gap": d_mip.get("mip_gap"),
                    "mip_status": d_mip.get("mip_status"),
                    "greedy_traffic_availability": res_greedy.traffic_availability,
                    "mip_traffic_availability": res_mip.traffic_availability,
                    "greedy_peak_mlu": res_greedy.peak_max_link_utilization,
                    "mip_peak_mlu": res_mip.peak_max_link_utilization,
                })
    return pd.DataFrame(rows)


# --------------------------------------------------------------------------- #
# Statistics
# --------------------------------------------------------------------------- #

def build_traffic_uncertainty_stats(raw: pd.DataFrame) -> pd.DataFrame:
    """Paired statistics on the perturbed demand matrices.

    The replicates are **independent demand matrices** (not Monte-Carlo
    trials of one matrix).  The test is **two-sided**: the manuscript's
    hypothesis is a *difference* between two methods, not a one-sided
    superiority claim.  Three multiplicity corrections are reported
    (Bonferroni, Holm, Benjamini--Hochberg) together with the size of the
    family they were computed over.
    """
    perturbed = raw[
        (~raw["is_canonical"].astype(bool)) & (raw["campaign"] == "traffic_uncertainty")
    ].copy()
    if perturbed.empty:
        return pd.DataFrame()

    summary_rows = []
    group_cols = ["topology", "failure_model", "headroom_factor", "budget"]
    for key, group in perturbed.groupby(group_cols, dropna=False):
        hlp = _indexed_by_replicate(group, "HLP_2020", key)
        cta = _indexed_by_replicate(group, "C_TA_HLP", key)
        if hlp.empty or cta.empty:
            continue
        if set(hlp.index) != set(cta.index):
            raise ValueError(
                f"Unpaired traffic-uncertainty replicates in cell {key}: "
                f"HLP={sorted(hlp.index)} CTA={sorted(cta.index)}"
            )
        replicates = sorted(hlp.index)
        n = len(replicates)
        if n < 2:
            continue
        a = hlp.loc[replicates, "unconditional_traffic_availability"].to_numpy(dtype=float)
        b = cta.loc[replicates, "unconditional_traffic_availability"].to_numpy(dtype=float)
        diff = b - a
        if np.allclose(diff, 0.0):
            t_stat, p_val = float("nan"), 1.0
            w_stat, w_p = float("nan"), 1.0
        else:
            t_stat, p_val = stats.ttest_rel(b, a, alternative="two-sided")
            try:
                w_stat, w_p = stats.wilcoxon(b, a, alternative="two-sided")
            except ValueError:
                w_stat, w_p = float("nan"), 1.0
        std = float(np.std(diff, ddof=1)) if n > 1 else 0.0
        cohens_d = float(np.mean(diff) / std) if std > 0 else float("nan")
        # Relative *unavailability* reduction: (U_hlp - U_cta) / U_hlp.
        u_hlp = 1.0 - float(np.mean(a))
        u_cta = 1.0 - float(np.mean(b))
        rel = 100.0 * (u_hlp - u_cta) / u_hlp if u_hlp > 0 else float("nan")
        summary_rows.append({
            "topology": key[0],
            "failure_model": key[1],
            "headroom_factor": key[2],
            "budget": key[3],
            "n_replicates": n,
            "mean_hlp_traffic_availability": float(np.mean(a)),
            "mean_cta_traffic_availability": float(np.mean(b)),
            "mean_delta": float(np.mean(diff)),
            "std_delta": std,
            "median_delta": float(np.median(diff)),
            "relative_unavailability_reduction_pct": rel,
            "t_statistic": float(t_stat),
            "p_value": float(p_val),
            "wilcoxon_statistic": float(w_stat),
            "wilcoxon_p": float(w_p),
            "cohens_d": cohens_d,
        })

    df = pd.DataFrame(summary_rows)
    if df.empty:
        return df
    # The multiplicity correction is applied **within each failure model**:
    # the SRLG and the SLF families are separate experiments with separate
    # hypotheses, so pooling them would inflate the family size and make
    # the corrected p-values conservative for reasons that have nothing to
    # do with the effect being tested.
    df["p_value_bonferroni"] = np.nan
    df["p_value_holm"] = np.nan
    df["p_value_bh"] = np.nan
    df["family_size"] = 0
    for failure_model, idx in df.groupby("failure_model").groups.items():
        pos = df.index.get_indexer(idx)
        p = df.loc[idx, "p_value"].to_numpy(dtype=float)
        df.loc[idx, "p_value_bonferroni"] = bonferroni_adjust(p)
        df.loc[idx, "p_value_holm"] = holm_adjust(p)
        df.loc[idx, "p_value_bh"] = bh_adjust(p)
        df.loc[idx, "family_size"] = int(np.isfinite(p).sum())
    df["multiplicity_correction"] = "bonferroni+holm+bh"
    df["test"] = "two-sided paired t-test on independent perturbed demand matrices"
    return df


def build_statistical_comparisons(canonical: pd.DataFrame) -> pd.DataFrame:
    """Canonical (unperturbed) HLP vs C-TA-HLP comparison rows.

    The canonical evaluation is repeated under several base seeds (the
    seed fixes the per-link failure-probability draw), so the reported
    difference is the **mean over the seeds** together with its standard
    deviation.  The paired per-seed differences are reported as well.
    """
    rows = []
    group_cols = ["topology", "failure_model", "headroom_factor", "budget"]
    source = canonical[canonical["campaign"] == "main"]
    for key, group in source.groupby(group_cols, dropna=False):
        hlp = _indexed_by_base_seed(group, "HLP_2020", key)
        cta = _indexed_by_base_seed(group, "C_TA_HLP", key)
        if hlp.empty or cta.empty:
            continue
        if set(hlp.index) != set(cta.index):
            raise ValueError(
                f"Unpaired canonical seeds in cell {key}: "
                f"HLP={sorted(hlp.index)} CTA={sorted(cta.index)}"
            )
        seeds = sorted(hlp.index)
        n = len(seeds)
        a = hlp.loc[seeds, "unconditional_traffic_availability"].to_numpy(dtype=float)
        b = cta.loc[seeds, "unconditional_traffic_availability"].to_numpy(dtype=float)
        ta = hlp.loc[seeds, "unconditional_topological_availability"].to_numpy(dtype=float)
        tb = cta.loc[seeds, "unconditional_topological_availability"].to_numpy(dtype=float)
        diff = b - a
        diff_topo = tb - ta
        opt = cta.loc[seeds, "opt_ratio_pct"].to_numpy(dtype=float)
        opt = opt[np.isfinite(opt)]
        rows.append({
            "topology": key[0],
            "failure_model": key[1],
            "headroom_factor": key[2],
            "budget": key[3],
            "n_seeds": n,
            "hlp_traffic_availability": float(np.mean(a)),
            "cta_traffic_availability": float(np.mean(b)),
            "delta_traffic_availability": float(np.mean(diff)),
            "std_delta_traffic_availability": float(np.std(diff, ddof=1)) if n > 1 else 0.0,
            "min_delta_traffic_availability": float(np.min(diff)),
            "max_delta_traffic_availability": float(np.max(diff)),
            "hlp_topological_availability": float(np.mean(ta)),
            "cta_topological_availability": float(np.mean(tb)),
            "delta_topological_availability": float(np.mean(diff_topo)),
            "hlp_peak_mlu": float(hlp["unconditional_peak_mlu"].mean()),
            "cta_peak_mlu": float(cta["unconditional_peak_mlu"].mean()),
            "opt_ratio_pct": float(np.mean(opt)) if len(opt) else float("nan"),
            "opt_ratio_min_pct": float(np.min(opt)) if len(opt) else float("nan"),
            "opt_ratio_max_pct": float(np.max(opt)) if len(opt) else float("nan"),
            "n_protected_hlp": float(hlp["num_protected_links"].mean()),
            "n_protected_cta": float(cta["num_protected_links"].mean()),
        })
    df = pd.DataFrame(rows)
    if df.empty:
        return df
    # The canonical evaluation is deterministic given a seed, so a paired
    # t-test over the seeds measures the seed-to-seed spread of the
    # failure-probability draw, not the sampling error of the method.  The
    # significance claims come from the multi-matrix campaign.
    df["note"] = (
        "mean over base seeds (the seed fixes the per-link failure-probability draw); "
        "significance from the multi-matrix campaign"
    )
    return df


# --------------------------------------------------------------------------- #
# Entry point
# --------------------------------------------------------------------------- #

def _results_code_hash() -> str:
    """Best-effort results-code hash of the current working tree."""
    try:
        output = subprocess.run(
            [sys.executable, os.path.join("scripts", "code_hash.py")],
            capture_output=True, text=True, cwd=ROOT, check=True,
        ).stdout
        return json.loads(output).get("results_code_hash", "unknown")
    except Exception:
        return "unknown"


def environment_metadata(args, elapsed_s: float) -> Dict:
    try:
        commit = subprocess.run(
            ["git", "rev-parse", "HEAD"], capture_output=True, text=True, cwd=ROOT
        ).stdout.strip()
    except Exception:
        commit = "unknown"
    return {
        "results_code_hash": _results_code_hash(),
        "command_line": " ".join(sys.argv),
        "argv": sys.argv,
        "python_version": sys.version,
        "platform": platform.platform(),
        "machine": platform.machine(),
        "processor": platform.processor(),
        "numpy_version": np.__version__,
        "pandas_version": pd.__version__,
        "scipy_version": stats.__name__ and __import__("scipy").__version__,
        "git_commit": commit,
        "elapsed_seconds": elapsed_s,
        "seeds": {
            "seed": args.seed,
            "crn_seed": args.crn_seed,
            "n_perturbations": args.perturbations,
            "perturbation_std": args.perturbation_std,
            "canonical_perturbation_seed_sentinel": CANONICAL_SEED,
        },
        "configuration": {
            "topologies": args.topologies,
            "budgets": args.budgets,
            "baselines": args.baselines,
            "failure_models": args.failure_models,
            "headroom_factors": args.headroom_factors,
            "dataset": args.dataset,
            "estimands": args.estimands,
            "seed_set_id": args.seed_set,
            "seed_set_seeds": list(args.canonical_seeds),
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--topologies", nargs="+",
                        default=["abilene", "geant", "germany50", "nobel-eu"])
    parser.add_argument("--budgets", type=int, nargs="+", default=[2, 4, 6, 8])
    parser.add_argument("--baselines", nargs="+", default=MAIN_BASELINES)
    parser.add_argument("--failure-models", nargs="+", default=["SLF", "SRLG"])
    parser.add_argument("--headroom-factors", type=float, nargs="+",
                        default=[1.1, 1.25, 1.5, 2.0])
    parser.add_argument("--main-headroom", type=float, default=1.5)
    parser.add_argument("--dataset", default="sndlib",
                        choices=["sndlib", "gml", "synthetic"])
    parser.add_argument("--perturbations", type=int, default=20,
                        help="Number of independent perturbed demand matrices")
    parser.add_argument("--perturbation-std", type=float, default=0.20)
    parser.add_argument("--estimands", nargs="+", default=["unconditional"])
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--canonical-seeds", type=int, nargs="+", default=None,
                        help="Base seeds for the canonical (unperturbed) evaluation. "
                             "The seed fixes the per-link failure-probability draw.")
    parser.add_argument("--seed-set", default=None,
                        help="Declared seed-set ID; only the configured exploratory set is available.")
    parser.add_argument("--crn-seed", type=int, default=12345)
    parser.add_argument("--stress-topologies", nargs="+", default=STRESS_TOPOLOGIES)
    parser.add_argument("--skip-stress", action="store_true")
    parser.add_argument("--stats-only", action="store_true",
                        help="Recompute the derived files from an existing "
                             "raw_results.csv without re-running the experiments.")
    parser.add_argument("--out-dir", "--out", dest="out_dir",
                        default=os.path.join(ROOT, "results", "canonical"))
    add_execution_arguments(parser)
    args = parser.parse_args()
    require_ci_execution("experiments.run_canonical_campaign")

    seed_sets_path = os.path.join(ROOT, "config", "seed_sets.json")
    with open(seed_sets_path, encoding="utf-8") as seed_file:
        seed_sets = json.load(seed_file)
    available_seed_sets = _load_seed_sets(seed_sets)

    # Determine which seed set to use.  The default remains the inspected
    # exploratory set so that local smoke/reproduction runs do not silently
    # consume fresh confirmatory seeds.
    if args.seed_set is None:
        args.seed_set = available_seed_sets["exploratory-v1"]["id"]
    if args.seed_set not in available_seed_sets:
        raise ValueError(
            f"Unknown seed set: {args.seed_set}. Available: {sorted(available_seed_sets)}"
        )
    configured_seeds = available_seed_sets[args.seed_set]["seeds"]

    if args.canonical_seeds is not None and list(args.canonical_seeds) != list(configured_seeds):
        raise ValueError(
            "Custom canonical seeds must be declared in config/seed_sets.json."
        )
    args.canonical_seeds = list(configured_seeds)

    if args.mode == "smoke":
        if args.cell_selector is None and args.shard is None:
            args.topologies = ["abilene"]
        args.budgets = [2]
        args.baselines = ["LFC_Only", "C_TA_HLP", "Optimal_ILP"]
        args.failure_models = ["SLF"]
        args.headroom_factors = [1.5]
        args.perturbations = 1
        args.canonical_seeds = [configured_seeds[0]]
        args.stress_topologies = ["ring20"]
    args.topologies = select_topologies(
        args.topologies, selector=args.cell_selector, shard=args.shard
    )

    ensure_dir(args.out_dir)
    t_start = time.time()

    raw_path = os.path.join(args.out_dir, "raw_results.csv")
    if args.stats_only:
        if not os.path.exists(raw_path):
            print(f"ERROR: {raw_path} not found -- nothing to recompute from")
            return 2
        raw = pd.read_csv(raw_path)
        raw["is_canonical"] = raw["is_canonical"].astype(bool)
        log.info("Recomputing the derived files from %s", raw_path)
        # The optimality ratio is a derived column; recomputing it repairs
        # a stale file without touching a single experiment.
        raw = recompute_optimality_ratio(raw)
        raw.to_csv(raw_path, index=False)
        log.info("Rewrote %s with the recomputed optimality ratio", raw_path)
    else:
        log.info("Canonical campaign: %s", ", ".join(args.topologies))
        rows = run_main_campaign(
            args.topologies, args.budgets, args.baselines, args.failure_models,
            args.main_headroom, args.dataset, args.seed, args.crn_seed,
            args.estimands, args.perturbations, args.perturbation_std,
            canonical_seeds=args.canonical_seeds,
        )

        log.info("Headroom sweep ...")
        rows += run_headroom_sweep(
            args.topologies, args.budgets,
            ["HLP_2020", "Max_Traffic", "Max_Traffic_Cap", "C_TA_HLP"],
            args.failure_models, args.headroom_factors, args.dataset,
            args.seed, args.crn_seed, args.estimands,
            canonical_seed=args.canonical_seeds[0],
        )

        attach_optimality_ratio(rows)

        raw = pd.DataFrame(rows)
        raw.to_csv(raw_path, index=False)
        log.info("Wrote %s (%d rows)", raw_path, len(raw))

    canonical = raw[raw["is_canonical"].astype(bool)].copy()
    canonical_path = os.path.join(args.out_dir, "canonical_summary.csv")
    canonical.to_csv(canonical_path, index=False)
    log.info("Wrote %s (%d rows)", canonical_path, len(canonical))
    stats_df = build_traffic_uncertainty_stats(raw)
    stats_path = os.path.join(args.out_dir, "traffic_uncertainty_stats.csv")
    stats_df.to_csv(stats_path, index=False)
    log.info("Wrote %s (%d rows)", stats_path, len(stats_df))

    comp_df = build_statistical_comparisons(canonical)
    comp_path = os.path.join(args.out_dir, "statistical_comparisons.csv")
    comp_df.to_csv(comp_path, index=False)
    log.info("Wrote %s (%d rows)", comp_path, len(comp_df))

    headroom = canonical[canonical["campaign"] == "headroom"].copy()
    headroom_path = os.path.join(args.out_dir, "headroom_sensitivity.csv")
    headroom.to_csv(headroom_path, index=False)
    log.info("Wrote %s (%d rows)", headroom_path, len(headroom))

    if not args.skip_stress and not args.stats_only:
        log.info("Coupling stress test ...")
        stress = run_coupling_stress_test(
            args.stress_topologies, args.budgets, args.headroom_factors,
            args.seed, args.crn_seed,
        )
        stress_path = os.path.join(args.out_dir, "coupling_stress_test.csv")
        stress.to_csv(stress_path, index=False)
        log.info("Wrote %s (%d rows)", stress_path, len(stress))

    elapsed = time.time() - t_start
    meta = environment_metadata(args, elapsed)
    if args.stats_only:
        # ``--stats-only`` only recomputes derived files; it must not
        # overwrite the provenance of the campaign that produced the raw
        # file, otherwise the shipped metadata would describe a 2-second
        # recomputation instead of the 32-minute campaign.
        meta_path = os.path.join(args.out_dir, "stats_recompute_metadata.json")
    else:
        meta_path = os.path.join(args.out_dir, "environment_metadata.json")
    with open(meta_path, "w", encoding="utf-8") as fh:
        json.dump(meta, fh, indent=2)
    log.info("Wrote %s", meta_path)
    log.info("Canonical campaign finished in %.1f s", elapsed)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
