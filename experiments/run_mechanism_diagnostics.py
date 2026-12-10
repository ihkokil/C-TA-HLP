"""Mechanism diagnostics for the canonical campaign.

The Q1-readiness audit found that the congestion penalty ``Phi`` was
identically ``1.0`` in every cell of the shipped campaigns, i.e. the
mechanism the paper is about never executed.  This script produces the
evidence that it now does: for every (topology, failure model, budget,
base seed) cell it reports

* the size of the candidate pool and the number of candidates that survive
  the per-scenario capacity constraints,
* the **fluid delivered fraction** ``Phi`` of the repair variants that the
  greedy commits to -- the quantity the simulator itself measures, i.e.
  ``min_k min(1, C_k / L_k)`` over the links of the repair path, with the
  load ``L_k`` taken *after* the other selected tunnels have been added,
* how many of the selected variants are actually congested (``Phi < 1``),
* the number of protected key links that the greedy installs.

The script re-runs only the greedy, so it is cheap; it does not touch the
MIP and it does not modify the raw results of the canonical campaign.

Usage
-----
::

    python experiments/run_mechanism_diagnostics.py --out-dir results/canonical
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from typing import Dict, List

import numpy as np
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.append(ROOT)

from src.evaluator import (  # noqa: E402
    build_topology_data,
    load_topology_with_traffic,
    to_selection_candidates,
)
from src.evaluator_srlg import (  # noqa: E402
    build_srlg_topology_data,
    generate_synthetic_srlgs,
    to_selection_candidates_srlg,
)
from src.selection import greedy_select, variant_delivered_fraction  # noqa: E402
from src.utils import ensure_dir, get_logger, stable_seed  # noqa: E402
from experiments.cli_support import add_execution_arguments, select_topologies, stable_seed  # noqa: E402

log = get_logger("mechanism_diagnostics")


def diagnostics_for(topology, budget: int, candidates) -> Dict[str, float]:
    """Run the greedy and summarise the state of the capacity mechanism.

    The *selected* variants always have a delivered fraction of exactly
    ``1``: the greedy only commits to a candidate whose repair path keeps
    every scenario within capacity.  The interesting quantity is therefore
    not the fraction of the selected set but the number of candidates the
    capacity constraints **reject**, and the delivered fraction those
    rejected candidates would have had.  We report

    * ``phi_min_all``: the smallest fluid delivered fraction over all
      candidates, evaluated in isolation against the LFC-only baseline;
    * ``num_candidates_below_one``: how many candidates would have been
      partially delivered if they had been installed;
    * ``num_rejected_jointly``: how many *not selected* candidates would
      have become congested once the greedy's own selection is on the
      links -- this is the per-scenario coupling that the joint constraint
      exists for.
    """
    result = greedy_select(
        candidates,
        budget,
        topology.capacities,
        topology.baseline_loads,
        topology.traffic,
        topology.scenario_baselines,
    )
    phis = [p for p in result.phi.values() if p is not None]
    congested = [p for p in phis if p < 1.0 - 1e-12]

    # -- the candidates that were not selected ---------------------------- #
    all_phis: List[float] = []
    below_one = 0
    rejected_jointly = 0
    for candidate in candidates:
        if candidate.key_link in result.selected:
            continue
        isolated = 1.0
        for variant in candidate.variants:
            fraction = variant_delivered_fraction(
                variant,
                topology.capacities,
                topology.scenario_baselines.get(variant.scenario_id,
                                                topology.baseline_loads),
            )
            isolated = min(isolated, fraction)
        all_phis.append(isolated)
        if isolated < 1.0 - 1e-12:
            below_one += 1

        # Joint effect: add the candidate on top of the greedy's selection.
        joint = 1.0
        for variant in candidate.variants:
            accumulated = {}
            for other in candidates:
                if other.key_link not in result.selected:
                    continue
                for v in other.variants:
                    if v.scenario_id != variant.scenario_id:
                        continue
                    for k, shift in v.detour_shifts.items():
                        accumulated[k] = accumulated.get(k, 0.0) + shift
            fraction = variant_delivered_fraction(
                variant,
                topology.capacities,
                topology.scenario_baselines.get(variant.scenario_id,
                                                topology.baseline_loads),
                accumulated,
            )
            joint = min(joint, fraction)
        if joint < 1.0 - 1e-12:
            rejected_jointly += 1

    return {
        "num_candidates": len(candidates),
        "num_feasible_candidates": sum(1 for c in candidates if c.feasible),
        "num_rejected_by_capacity": sum(1 for c in candidates if not c.feasible),
        "fraction_candidates_rejected": (
            sum(1 for c in candidates if not c.feasible) / len(candidates)
            if candidates else float("nan")
        ),
        "num_selected": len(result.selected),
        "greedy_objective": result.objective,
        "phi_min_selected": float(min(phis)) if phis else float("nan"),
        "phi_mean_selected": float(np.mean(phis)) if phis else float("nan"),
        "phi_min_all_candidates": float(min(all_phis)) if all_phis else float("nan"),
        "num_unselected_below_one": below_one,
        "num_unselected_jointly_congested": rejected_jointly,
        "num_selected_variants": len(phis),
        "fraction_selected_congested": (len(congested) / len(phis)) if phis else float("nan"),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--topologies", nargs="+",
                        default=["abilene", "geant", "germany50", "nobel-eu"])
    parser.add_argument("--budgets", type=int, nargs="+", default=[2, 4, 6, 8])
    parser.add_argument("--failure-models", nargs="+", default=["SLF", "SRLG"])
    parser.add_argument("--canonical-seeds", type=int, nargs="+",
                        default=[42, 43, 44, 45, 46])
    parser.add_argument("--headroom-factor", type=float, default=1.5)
    parser.add_argument("--dataset", default="sndlib")
    parser.add_argument("--out-dir", "--out", dest="out_dir",
                        default=os.path.join(ROOT, "results", "canonical"))
    add_execution_arguments(parser)
    args = parser.parse_args()

    if args.mode == "smoke":
        if args.cell_selector is None and args.shard is None:
            args.topologies = ["abilene"]
        args.budgets = [2]
        args.failure_models = ["SLF"]
        args.canonical_seeds = [42]
    args.topologies = select_topologies(
        args.topologies, selector=args.cell_selector, shard=args.shard
    )

    ensure_dir(args.out_dir)
    t0 = time.time()
    rows: List[Dict] = []

    for name in args.topologies:
        for base_seed in args.canonical_seeds:
            graph, traffic = load_topology_with_traffic(
                name, seed=base_seed,
                headroom_factor=args.headroom_factor, dataset=args.dataset,
            )
            srlgs, srlg_probs = generate_synthetic_srlgs(graph, seed=base_seed)
            for failure_model in args.failure_models:
                if failure_model == "SRLG":
                    topo = build_srlg_topology_data(
                        graph, traffic, name, srlgs, srlg_probs, "SRLG"
                    )
                    candidates = to_selection_candidates_srlg(topo)
                else:
                    topo = build_topology_data(graph, traffic, name)
                    candidates = to_selection_candidates(topo)
                for budget in args.budgets:
                    row = {"topology": name, "failure_model": failure_model,
                           "budget": budget, "base_seed": base_seed,
                           "headroom_factor": args.headroom_factor}
                    row.update(diagnostics_for(topo, budget, candidates))
                    rows.append(row)
            log.info("Finished %s (seed %d)", name, base_seed)

    df = pd.DataFrame(rows)
    path = os.path.join(args.out_dir, "mechanism_diagnostics.csv")
    df.to_csv(path, index=False)
    log.info("Wrote %s (%d rows) in %.1f s", path, len(df), time.time() - t0)

    summary = {
        "rows": int(len(df)),
        "cells_with_rejected_candidate": int((df["num_rejected_by_capacity"] > 0).sum()),
        "fraction_cells_with_rejected_candidate": float(
            (df["num_rejected_by_capacity"] > 0).mean()
        ),
        "cells_with_joint_coupling": int(
            (df["num_unselected_jointly_congested"] > 0).sum()
        ),
        "fraction_cells_with_joint_coupling": float(
            (df["num_unselected_jointly_congested"] > 0).mean()
        ),
        "phi_min_all_candidates": float(df["phi_min_all_candidates"].min()),
        "mean_candidate_pool": float(df["num_candidates"].mean()),
        "mean_feasible_pool": float(df["num_feasible_candidates"].mean()),
        "fraction_candidates_rejected": float(
            1.0 - df["num_feasible_candidates"].sum() / max(df["num_candidates"].sum(), 1)
        ),
    }
    with open(os.path.join(args.out_dir, "mechanism_summary.json"), "w",
              encoding="utf-8") as fh:
        json.dump(summary, fh, indent=2)
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
