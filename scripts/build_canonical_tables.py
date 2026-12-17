"""Build every LaTeX table shipped with the manuscript from the canonical campaign.

This script is the **single** producer of ``submission/C_TA_HLP_Manuscript/generated/*.tex``.  It
reads only the canonical campaign tree (``results/canonical/`` by default)
and therefore removes the provenance collapse documented in the Q1-readiness
audit: the shipped tables were previously produced by three different,
mutually inconsistent campaigns.

Every table carries the failure model it was produced under in its caption
and every numeric column is derived from a CSV cell -- no number is typed
by hand.

Usage
-----
::

    python scripts/build_canonical_tables.py \
        --results-dir results/canonical \
        --out-dir submission/C_TA_HLP_Manuscript/generated

Outputs (all under ``--out-dir``)::

    topology_table.tex             topology / demand / candidate-pool facts
    key_link_table.tex             |K|, LFC coverage, candidate pool
    baseline_results_table.tex     multi-baseline comparison + Opt. Ratio
    statistical_results_table.tex  canonical HLP vs C-TA-HLP (mean over seeds)
    traffic_uncertainty_table.tex  multi-matrix campaign, corrected p-values
    headroom_results_table.tex     capacity-headroom sweep
    coupling_stress_table.tex      greedy vs exact MIP where the coupling binds
    set_overlap_table.tex          Jaccard overlap between the selected sets
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.append(ROOT)

from src.evaluator import (  # noqa: E402
    build_topology_data,
    compute_all_next_hops,
    compute_primary_paths_all_pairs,
    load_topology_with_traffic,
)
from src.utils import stable_seed  # noqa: E402

#: Display names of the topologies.
TOPO_LABEL = {
    "abilene": "Abilene",
    "geant": "G{\\'E}ANT",
    "germany50": "Germany50",
    "nobel-eu": "Nobel-EU",
    "ring20": "Ring-20",
    "ring30": "Ring-30",
    "grid5x5": "Grid-5x5",
}


def label(name: str) -> str:
    return TOPO_LABEL.get(name, name)


def pct(value: float, digits: int = 2) -> str:
    """Format a fraction as a percentage string (``nan`` -> ``n/a``)."""
    if value is None or (isinstance(value, float) and np.isnan(value)):
        return "n/a"
    return f"{100.0 * float(value):.{digits}f}\\%"


def num(value: float, digits: int = 4) -> str:
    if value is None or (isinstance(value, float) and np.isnan(value)):
        return "n/a"
    return f"{float(value):.{digits}f}"


def esc(text: str) -> str:
    """Escape the characters that break a LaTeX table cell."""
    return (
        str(text)
        .replace("\\", "\\textbackslash{}")
        .replace("_", "\\_")
        .replace("&", "\\&")
        .replace("%", "\\%")
        .replace("#", "\\#")
        .replace("$", "\\$")
    )


def write_table(path: str, body: str) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(body.rstrip() + "\n")
    print(f"wrote {path}")


# --------------------------------------------------------------------------- #
# Topology facts (recomputed from src/, never transcribed)
# --------------------------------------------------------------------------- #

def lfc_coverage(graph) -> Tuple[float, float]:
    """RFC 6571 per-prefix and per-link LFA coverage.

    ``compute_lfc_next_hops`` returns the *union* of the primary next hops
    and the loop-free backup next hops, so the coverage computation has to
    subtract the primary hops explicitly.

    *Per-prefix* coverage is the fraction of ``(node, destination)`` pairs
    for which the node has at least one LFC-compliant **backup** next hop.
    *Per-link* coverage is the fraction of ``(node, destination)`` pairs
    whose primary next hop has an LFC-compliant backup, i.e. the fraction
    of link/destination combinations that are protected by plain LFA.  This
    is the definition of RFC 6571 Section 4.1 applied to the benchmark
    graphs.

    Returns ``(per_prefix, per_link)`` in ``[0, 1]``.
    """
    next_hops = compute_all_next_hops(graph)
    primary = compute_primary_paths_all_pairs(graph)

    prefix_total = prefix_ok = 0
    link_total = link_ok = 0
    for (s, d), path in primary.items():
        if not path or len(path) < 2:
            continue
        # The primary next hop of s toward d is path[1]; the primary next hop
        # of path[1] toward d is path[2].
        h = path[1]
        next_of_h = path[2] if len(path) >= 3 else None
        prefix_total += 1
        backups_s = next_hops.get(s, {}).get(d, set()) - {h}
        if backups_s:
            prefix_ok += 1
        # Per-link: the primary next hop h must have an LFC-compliant backup
        # of its own, i.e. h must be able to reach d without going back to s.
        link_total += 1
        backups_h = next_hops.get(h, {}).get(d, set())
        if next_of_h is not None:
            backups_h = backups_h - {next_of_h}
        if backups_h:
            link_ok += 1
    if prefix_total == 0:
        return float("nan"), float("nan")
    return prefix_ok / prefix_total, link_ok / link_total


def topology_facts(
    topology_names: Sequence[str],
    headroom_factor: float,
    dataset: str,
    seed: int,
) -> pd.DataFrame:
    """Recompute the topology facts from the code (Table II and Table III)."""
    rows = []
    for name in topology_names:
        graph, traffic = load_topology_with_traffic(
            name, seed=seed + stable_seed(name),
            headroom_factor=headroom_factor, dataset=dataset,
        )
        topo = build_topology_data(graph, traffic, name)
        n = graph.number_of_nodes()
        m = graph.number_of_edges()
        values = [v for v in traffic.values() if v > 0]
        skew = (max(values) / min(values)) if values and min(values) > 0 else float("nan")
        prefix_cov, link_cov = lfc_coverage(graph)
        candidate_links = {c.key_link for c in topo.candidate_tunnels}
        feasible_links = {c.key_link for c in topo.candidate_tunnels if c.feasible}
        rows.append({
            "topology": name,
            "num_nodes": n,
            "num_edges": m,
            "edge_node_ratio": m / n if n else float("nan"),
            "demand_skew": skew,
            "demand_source": graph.graph.get("demand_source", "unknown"),
            "capacity_model": graph.graph.get("capacity_model", "unknown"),
            "num_key_links": len(topo.key_links),
            "num_candidate_tunnels": len(topo.candidate_tunnels),
            "num_candidate_links": len(candidate_links),
            "num_feasible_candidate_links": len(feasible_links),
            "lfc_per_prefix_coverage": prefix_cov,
            "lfc_per_link_coverage": link_cov,
            "traffic_total": float(sum(traffic.values())),
        })
    return pd.DataFrame(rows)


# --------------------------------------------------------------------------- #
# Tables
# --------------------------------------------------------------------------- #

def build_topology_table(facts: pd.DataFrame, path: str) -> None:
    lines = [
        r"\begin{table}[t]",
        r"\centering",
        r"\caption{Benchmark carrier network topologies. Demand matrices are the",
        r"static SNDlib demand matrices shipped with the library; the skew column",
        r"is the ratio of the largest to the smallest non-zero origin--destination",
        r"demand. $|K|$ is the number of links that have no loop-free alternate and",
        r"therefore require an explicit repair tunnel, and $|K_{\mathrm{cand}}|$ is the",
        r"number of distinct links that appear in the candidate pool actually used",
        r"by the selection stage. All values are recomputed by",
        r"\texttt{scripts/build\_canonical\_tables.py} from the shipped code.}",
        r"\label{tab:topos}",
        r"\footnotesize",
        r"\setlength{\tabcolsep}{3.0pt}",
        r"\begin{adjustbox}{max width=\columnwidth}",
        r"\begin{tabular}{@{}lrrrrrrr@{}}",
        r"\toprule",
        r"\textbf{Topology} & \textbf{Nodes} & \textbf{Edges} & \textbf{$|E|/|V|$} &"
        r" \textbf{Demand Skew} & \textbf{$|K|$} & \textbf{$|K_{\mathrm{cand}}|$} &"
        r" \textbf{LFC (per-link)} \\",
        r"\midrule",
    ]
    for _, r in facts.iterrows():
        lines.append(
            f"{label(r['topology'])} & {int(r['num_nodes'])} & {int(r['num_edges'])} &"
            f" {r['edge_node_ratio']:.2f} & {r['demand_skew']:,.0f}$\\times$ &"
            f" {int(r['num_key_links'])} & {int(r['num_candidate_links'])} &"
            f" {pct(r['lfc_per_link_coverage'], 1)} \\\\"
        )
    lines += [
        r"\bottomrule",
        r"\end{tabular}",
        r"\end{adjustbox}",
        r"\end{table}",
    ]
    write_table(path, "\n".join(lines))


def build_key_link_table(
    facts: pd.DataFrame,
    raw: pd.DataFrame,
    path: str,
    failure_model: str,
) -> None:
    """Overlap between the HLP (2020) and C-TA-HLP selections."""
    main = raw[(raw["campaign"] == "main") & (raw["failure_model"] == failure_model)]
    budgets = sorted(main["budget"].unique())
    lines = [
        r"\begin{table}[t]",
        r"\centering",
        r"\caption{Candidate pool, loop-free-alternate coverage and selection overlap"
        f" under the {failure_model} failure model. ``LFA per-prefix'' and ``LFA"
        r" per-link'' are the two coverage notions of RFC 6571 \S4.1, evaluated on the"
        r" benchmark graphs; the overlap columns give the number of protected links"
        r" chosen by \emph{both} HLP (2020) and C-TA-HLP, out of the budget $B$,"
        r" averaged over the canonical base seeds.}",
        r"\label{tab:k_table}",
        r"\footnotesize",
        r"\setlength{\tabcolsep}{2.6pt}",
        r"\begin{adjustbox}{max width=\columnwidth}",
        r"\begin{tabular}{@{}l" + "r" * (4 + len(budgets)) + r"@{}}",
        r"\toprule",
        r"\textbf{Topology} & \textbf{$|K|$} & \textbf{$|K_{\mathrm{cand}}|$} &"
        r" \textbf{LFA prefix} & \textbf{LFA link} &"
        + " & ".join(rf"\textbf{{$B={int(b)}$}}" for b in budgets) + r" \\",
        r"\midrule",
    ]
    for _, r in facts.iterrows():
        name = r["topology"]
        cells = []
        for b in budgets:
            sub = main[
                (main["topology"] == name) & (main["budget"] == b)
            ]
            hlp = sub[sub["baseline"] == "HLP_2020"].sort_values("seed_index")
            cta = sub[sub["baseline"] == "C_TA_HLP"].sort_values("seed_index")
            n = min(len(hlp), len(cta))
            if n == 0:
                cells.append("n/a")
                continue
            overlaps = []
            for i in range(n):
                hset = set(filter(None, str(hlp.iloc[i]["protected_links"]).split(";")))
                cset = set(filter(None, str(cta.iloc[i]["protected_links"]).split(";")))
                overlaps.append(len(hset & cset))
            cells.append(f"{int(np.mean(overlaps))}/{int(b)}")
        lines.append(
            f"{label(name)} & {int(r['num_key_links'])} & {int(r['num_candidate_links'])} &"
            f" {pct(r['lfc_per_prefix_coverage'], 1)} & {pct(r['lfc_per_link_coverage'], 1)} &"
            + " & ".join(cells) + r" \\"
        )
    lines += [
        r"\bottomrule",
        r"\end{tabular}",
        r"\end{adjustbox}",
        r"\end{table}",
    ]
    write_table(path, "\n".join(lines))


def build_baseline_table(raw: pd.DataFrame, path: str, failure_model: str,
                         label_suffix: str = "", protocol: str = "v1") -> None:
    """Multi-baseline comparison, averaged over the canonical base seeds."""
    main = raw[
        (raw["campaign"] == "main")
        & (raw["failure_model"] == failure_model)
        & (raw["is_canonical"].astype(bool))
    ]
    methods = [
        ("LFC_Only", "LFC Only"),
        ("Random", "Random"),
        ("HLP_2020", "HLP (2020)"),
        ("Max_Traffic", "Max-Traffic"),
        ("Max_Traffic_Cap", "Max-Traff.\\,Cap"),
        ("C_TA_HLP", "C-TA-HLP (Ours)"),
        ("Optimal_ILP", "Optimal-ILP"),
    ]
    if protocol == "v2":
        method_note = (
            r"C-TA-HLP v2 selects the $B$ candidates with the largest strictly positive"
            r" exact fluid marginal gains in unconditional $T_A$; no hard per-candidate"
            r" capacity prefilter is applied. Under SLF the fluid objective is additive,"
            r" so the same top-$B$ rule is globally optimal and attains the exact MIP"
            r" objective. Under SRLG the fluid objective is non-additive, so the SRLG"
            r" row is an exploratory capacity-aware heuristic and is excluded from the"
            r" primary hypotheses."
            if failure_model == "SLF" else
            r"The SRLG row is an **exploratory** capacity-aware heuristic: the v2 fluid"
            r" objective is non-additive under correlated failures, so no optimality or"
            r" primary-hypothesis claim is made for SRLG."
        )
        ratio_note = (
            r"The optimality ratio is $100\,W(\mathrm{greedy})/W(\mathrm{MIP})$ over the"
            r" same fluid objective and the same budget-only feasible region."
            if failure_model == "SLF" else
            r"The SRLG optimality ratio compares the exploratory heuristic with the"
            r" legacy capacitated MIP surrogate and is reported for completeness only."
        )
    else:
        method_note = r""
        ratio_note = (
            r"The optimality ratio is $100\,W(\mathrm{greedy})/W(\mathrm{MIP})$ over a"
            r" common objective and a common per-scenario feasible region, so it is"
            r" bounded above by $100\%$; a value of $100\%$ means the greedy found an"
            r" optimal set."
        )
    lines = [
        r"\begin{table*}[t]",
        r"\centering",
        r"\caption{Multi-baseline comparison under the " + failure_model +
        r" failure model. Each cell is the mean over the canonical base seeds of the"
        r" demand-weighted fraction of traffic delivered ($T_A$). The last two columns"
        r" give the optimality ratio of the C-TA-HLP greedy over the exact 0-1 MIP and"
        r" the average number of protected key links that HLP (2020) and C-TA-HLP"
        r" actually install." + (" " + method_note if method_note else "") + " " + ratio_note +
        r" ``n/a'' marks cells with no feasible candidate. The evaluation is exact --"
        r" every failure scenario is enumerated -- so the spread over seeds comes only"
        r" from the per-link failure-probability draw.}",
        r"\label{tab:baseline_comparison" + label_suffix + r"}",
        r"\footnotesize",
        r"\setlength{\tabcolsep}{2.6pt}",
        r"\begin{adjustbox}{max width=\textwidth}",
        r"\begin{tabular}{@{}ll" + "c" * len(methods) + r"rr@{}}",
        r"\toprule",
        r"\textbf{Topology} & \textbf{B} &",
        " & ".join(
            r"\shortstack{\textbf{" + disp.replace("\\,", " ") + r"}\\\textbf{$T_A$}}"
            for _, disp in methods
        ) + r" & \textbf{Opt. Ratio} & \shortstack{\textbf{\# prot.}\\\textbf{(HLP/ours)}} \\",
        r"\midrule",
    ]
    for topo in sorted(main["topology"].unique()):
        for budget in sorted(main["budget"].unique()):
            sub = main[(main["topology"] == topo) & (main["budget"] == budget)]
            if sub.empty:
                continue
            cells = []
            for key, _ in methods:
                m = sub[sub["baseline"] == key]
                if m.empty:
                    cells.append("n/a")
                    continue
                ta = float(m["unconditional_traffic_availability"].mean())
                cells.append(pct(ta))
            ours = sub[sub["baseline"] == "C_TA_HLP"]
            ratios = ours["opt_ratio_pct"].dropna()
            if len(ratios):
                lo, hi = float(ratios.min()), float(ratios.max())
                ratio = f"{lo:.2f}\\%" if abs(hi - lo) < 0.005 else f"{lo:.2f}\\%--{hi:.2f}\\%"
            else:
                ratio = "n/a"
            hlp = sub[sub["baseline"] == "HLP_2020"]
            n_hlp = float(hlp["num_protected_links"].mean()) if not hlp.empty else float("nan")
            n_ours = float(ours["num_protected_links"].mean()) if not ours.empty else float("nan")
            lines.append(
                f"{label(topo)} & {int(budget)} & " + " & ".join(cells) +
                f" & {ratio} & {n_hlp:.1f}/{n_ours:.1f} \\\\"
            )
    lines += [
        r"\bottomrule",
        r"\end{tabular}",
        r"\end{adjustbox}",
        r"\end{table*}",
    ]
    write_table(path, "\n".join(lines))


def build_congestion_table(raw: pd.DataFrame, path: str, failure_model: str,
                           label_suffix: str = "", protocol: str = "v1") -> None:
    """Peak link utilisation per method -- the cost of the capacity constraint."""
    main = raw[
        (raw["campaign"] == "main")
        & (raw["failure_model"] == failure_model)
        & (raw["is_canonical"].astype(bool))
    ]
    methods = [
        ("LFC_Only", "LFC Only"),
        ("Random", "Random"),
        ("HLP_2020", "HLP (2020)"),
        ("Max_Traffic", "Max-Traffic"),
        ("Max_Traffic_Cap", "Max-Traff.\\,Cap"),
        ("C_TA_HLP", "C-TA-HLP (Ours)"),
        ("Optimal_ILP", "Optimal-ILP"),
    ]
    if protocol == "v2":
        capacity_note = (
            r"C-TA-HLP v2 does **not** enforce a hard capacity prefilter: the fluid"
            r" objective prices the congestion induced by a repair path, so a selected"
            r" repair may still push a link above its provisioned capacity and the"
            r" simulator's fluid model then drops the excess proportionally."
            if failure_model == "SLF" else
            r"The SRLG heuristic uses the legacy capacity-aware surrogate; this row is"
            r" exploratory and is not part of the primary hypotheses."
        )
    else:
        capacity_note = (
            r"The capacity-constrained methods (C-TA-HLP, Optimal-ILP and"
            r" Max-Traffic-Cap) may only install repairs that keep every scenario below"
            r" capacity; the traffic-oblivious and capacity-blind methods may not."
        )
    lines = [
        r"\begin{table*}[t]",
        r"\centering",
        r"\caption{Peak link utilisation (MLU) per method under the " + failure_model +
        r" failure model, averaged over the canonical base seeds. A value above $1$"
        r" means that some link of some failure scenario carries more traffic than its"
        r" provisioned capacity, so the simulator's fluid congestion model drops the"
        r" excess. " + capacity_note + " The"
        r" LFC-Only row is the congestion that the network suffers with no repair"
        r" tunnel at all, and is the reference for how much congestion the protection"
        r" itself removes.}",
        r"\label{tab:congestion_results" + label_suffix + r"}",
        r"\footnotesize",
        r"\setlength{\tabcolsep}{3.0pt}",
        r"\begin{adjustbox}{max width=\textwidth}",
        r"\begin{tabular}{@{}ll" + "c" * len(methods) + r"@{}}",
        r"\toprule",
        r"\textbf{Topology} & \textbf{B} &",
        " & ".join(
            r"\shortstack{\textbf{" + disp.replace("\\,", " ") + r"}\\\textbf{MLU}}"
            for _, disp in methods
        ) + r" \\",
        r"\midrule",
    ]
    for topo in sorted(main["topology"].unique()):
        for budget in sorted(main["budget"].unique()):
            sub = main[(main["topology"] == topo) & (main["budget"] == budget)]
            if sub.empty:
                continue
            cells = []
            for key, _ in methods:
                m = sub[sub["baseline"] == key]
                if m.empty:
                    cells.append("n/a")
                    continue
                cells.append(num(float(m["unconditional_peak_mlu"].mean()), 3))
            lines.append(
                f"{label(topo)} & {int(budget)} & " + " & ".join(cells) + r" \\"
            )
    lines += [
        r"\bottomrule",
        r"\end{tabular}",
        r"\end{adjustbox}",
        r"\end{table*}",
    ]
    write_table(path, "\n".join(lines))


def build_statistical_table(stats: pd.DataFrame, path: str, failure_model: str) -> None:
    """Canonical (unperturbed) HLP vs C-TA-HLP comparison."""
    df = stats[stats["failure_model"] == failure_model].copy()
    df = df.sort_values(["topology", "budget"])
    lines = [
        r"\begin{table*}[t]",
        r"\centering",
        r"\caption{Canonical comparison between HLP (2020) and C-TA-HLP under the "
        + failure_model + r" failure model. The evaluation is exact and deterministic"
        r" given a demand matrix, so each row reports the mean and the minimum over"
        r" the canonical base seeds (the seed fixes the per-link failure-probability"
        r" draw). The corresponding $p$-values are not computed here: a paired test"
        r" over a handful of deterministic seeds would measure the spread of the"
        r" probability draw rather than the sampling error of a method. Statistical"
        r" significance is reported in Table~\ref{tab:traffic_uncertainty}, where the"
        r" replicates are independent demand matrices.}",
        r"\label{tab:statistical_results}",
        r"\footnotesize",
        r"\setlength{\tabcolsep}{4pt}",
        r"\begin{adjustbox}{max width=\textwidth}",
        r"\begin{tabular}{@{}llrrrrrrrr@{}}",
        r"\toprule",
        r"\textbf{Topology} & \textbf{B} & \textbf{HLP $T_A$} &"
        r" \textbf{C-TA-HLP $T_A$} & \textbf{$\Delta T_A$ (pp)} &"
        r" \textbf{$\Delta T_A$ min} & \textbf{HLP MLU} & \textbf{Ours MLU} &"
        r" \textbf{Opt. Ratio} & \textbf{\# protected} \\",
        r"\midrule",
    ]
    for _, r in df.iterrows():
        lines.append(
            f"{label(r['topology'])} & {int(r['budget'])} &"
            f" {pct(r['hlp_traffic_availability'])} &"
            f" {pct(r['cta_traffic_availability'])} &"
            f" {100.0 * float(r['delta_traffic_availability']):+.4f} &"
            f" {100.0 * float(r['min_delta_traffic_availability']):+.4f} &"
            f" {num(r['hlp_peak_mlu'], 3)} & {num(r['cta_peak_mlu'], 3)} &"
            f" {num(r['opt_ratio_pct'], 2)}\\% &"
            f" {int(round(float(r['n_protected_cta'])))}/{int(round(float(r['n_protected_hlp'])))} \\\\"
        )
    lines += [
        r"\bottomrule",
        r"\end{tabular}",
        r"\end{adjustbox}",
        r"\end{table*}",
    ]
    write_table(path, "\n".join(lines))


def build_traffic_uncertainty_table(stats: pd.DataFrame, path: str, failure_model: str) -> None:
    """Multi-matrix campaign with multiplicity-corrected p-values."""
    df = stats[stats["failure_model"] == failure_model].copy()
    df = df.sort_values(["topology", "budget"])
    family = int(df["family_size"].iloc[0]) if len(df) else 0
    lines = [
        r"\begin{table*}[t]",
        r"\centering",
        r"\caption{Multi-matrix traffic-uncertainty campaign under the "
        + failure_model + r" failure model. Each replicate is an independent demand"
        r" matrix obtained by multiplying the canonical SNDlib matrix by an"
        r" independent Gaussian factor with standard deviation $20\%$, truncated below"
        r" at $5\%$. The test is a two-sided paired $t$-test over the paired"
        r" replicates; the reported $p$-values are Bonferroni, Holm and"
        r" Benjamini--Hochberg corrected over the family of $m=" + str(family) +
        r"$ comparisons shown in this table. Cohen's $d$ is the paired effect size"
        r" and the last column is the relative unavailability reduction"
        r" $(U_{\mathrm{HLP}}-U_{\mathrm{CTA}})/U_{\mathrm{HLP}}$, with $U=1-T_A$."
        r" The last column is a ratio of two unavailability figures, not a ratio of"
        r" the absolute availability values, and is therefore not comparable across"
        r" topologies with different baseline unavailability.}",
        r"\label{tab:traffic_uncertainty}",
        r"\footnotesize",
        r"\setlength{\tabcolsep}{3.4pt}",
        r"\begin{adjustbox}{max width=\textwidth}",
        r"\begin{tabular}{@{}llrrrrrrrrrrr@{}}",
        r"\toprule",
        r"\textbf{Topology} & \textbf{B} & \textbf{$n$} & \textbf{HLP $T_A$} &"
        r" \textbf{Ours $T_A$} & \textbf{$\Delta T_A$ (pp)} & \textbf{$t$} &"
        r" \textbf{$p$} & \textbf{$p_{\mathrm{Bonf}}$} & \textbf{$p_{\mathrm{Holm}}$} &"
        r" \textbf{$p_{\mathrm{BH}}$} & \textbf{Cohen's $d$} & \textbf{Rel. red. (\%)} \\",
        r"\midrule",
    ]
    for _, r in df.iterrows():
        def pstr(col: str) -> str:
            v = r.get(col)
            if v is None or (isinstance(v, float) and np.isnan(v)):
                return "n/a"
            v = float(v)
            return "<0.001" if v < 0.001 else f"{v:.3f}"
        lines.append(
            f"{label(r['topology'])} & {int(r['budget'])} & {int(r['n_replicates'])} &"
            f" {pct(r['mean_hlp_traffic_availability'])} &"
            f" {pct(r['mean_cta_traffic_availability'])} &"
            f" {100.0 * float(r['mean_delta']):+.4f} & {num(r['t_statistic'], 2)} &"
            f" {pstr('p_value')} & {pstr('p_value_bonferroni')} &"
            f" {pstr('p_value_holm')} & {pstr('p_value_bh')} &"
            f" {num(r['cohens_d'], 2)} &"
            f" {num(r['relative_unavailability_reduction_pct'], 2)} \\\\"
        )
    lines += [
        r"\bottomrule",
        r"\end{tabular}",
        r"\end{adjustbox}",
        r"\end{table*}",
    ]
    write_table(path, "\n".join(lines))


def build_headroom_table(raw: pd.DataFrame, path: str, failure_model: str) -> None:
    """Capacity-headroom sweep."""
    sweep = raw[(raw["campaign"] == "headroom") & (raw["failure_model"] == failure_model)]
    factors = sorted(sweep["headroom_factor"].unique())
    methods = ["HLP_2020", "Max_Traffic", "Max_Traffic_Cap", "C_TA_HLP"]
    lines = [
        r"\begin{table*}[t]",
        r"\centering",
        r"\caption{Capacity-headroom sensitivity under the " + failure_model +
        r" failure model. Capacity is provisioned as"
        r" $C_e=\alpha\max(L_0(e),\bar{L})$, where $L_0$ is the failure-free link load"
        r" and $\bar{L}$ the mean failure-free link load, so $\alpha$ is a"
        r" scale-free headroom factor. Each cell is the mean over the canonical base"
        r" seeds of the demand-weighted fraction of traffic delivered ($T_A$) and the"
        r" mean peak link utilisation (MLU) for a fixed budget $B$. $\alpha=1$ leaves"
        r" no headroom at all and is therefore infeasible for any rerouting, which is"
        r" why the sweep starts at $\alpha=1.1$.}",
        r"\label{tab:headroom_sensitivity}",
        r"\footnotesize",
        r"\setlength{\tabcolsep}{3.4pt}",
        r"\begin{adjustbox}{max width=\textwidth}",
        r"\begin{tabular}{@{}ll" + "cc" * len(methods) + r"@{}}",
        r"\toprule",
        r"\textbf{Topology} & \textbf{B} &",
        " & ".join(
            r"\shortstack{\textbf{" + m.replace("_", " ") + r"}\\\textbf{$T_A$}}"
            for m in methods
        ) + r" \\",
        r"\midrule",
    ]
    for topo in sorted(sweep["topology"].unique()):
        for budget in sorted(sweep["budget"].unique()):
            sub = sweep[(sweep["topology"] == topo) & (sweep["budget"] == budget)]
            if sub.empty:
                continue
            cells = []
            for m in methods:
                mm = sub[sub["baseline"] == m]
                if mm.empty:
                    cells += ["n/a", "n/a"]
                    continue
                cells.append(pct(float(mm["unconditional_traffic_availability"].mean())))
                cells.append(num(float(mm["unconditional_peak_mlu"].mean()), 3))
            lines.append(
                f"{label(topo)} & {int(budget)} & " + " & ".join(cells) + r" \\"
            )
    lines += [
        r"\bottomrule",
        r"\end{tabular}",
        r"\end{adjustbox}",
        r"\end{table*}",
    ]
    write_table(path, "\n".join(lines))


def build_coupling_stress_table(stress: pd.DataFrame, path: str, protocol: str = "v1") -> None:
    """Greedy vs exact MIP on the synthetic coupling-stress topologies."""
    if stress is None or stress.empty:
        return
    df = stress.copy()
    if protocol == "v2":
        scope_note = (
            r"This stress test uses the **exploratory** SRLG capacity-aware heuristic"
            r" and the legacy capacitated MIP surrogate. It is reported to characterise"
            r" the heuristic where correlated failures bind, but it is excluded from"
            r" the primary SLF hypotheses and makes no v2 fluid-optimality claim."
        )
    else:
        scope_note = (
            r"The four SNDlib backbones are meshed: when a conduit fails the repair"
            r" paths find a wide bypass, so several protected key links can usually be"
            r" repaired at the same time and the greedy attains the MIP optimum in every"
            r" cell. The synthetic ring and grid graphs of Table~\ref{tab:topos} have a"
            r" deliberately narrow bypass structure."
        )
    lines = [
        r"\begin{table*}[t]",
        r"\centering",
        r"\caption{Approximation quality of the C-TA-HLP greedy where the per-scenario"
        r" capacity coupling actually binds. " + scope_note + " The"
        r" optimality ratio is $100\,W(\mathrm{greedy})/W(\mathrm{MIP})$ over a common"
        r" objective and a common per-scenario feasible region; values below $100\%$"
        r" are the genuine approximation gap of the greedy, and the MIP gap is $0$"
        r" because every instance is solved to proven optimality.}",
        r"\label{tab:coupling_stress}",
        r"\footnotesize",
        r"\setlength{\tabcolsep}{3.4pt}",
        r"\begin{adjustbox}{max width=\textwidth}",
        r"\begin{tabular}{@{}llrrrrrrr@{}}",
        r"\toprule",
        r"\textbf{Topology} & \textbf{$\alpha$} & \textbf{B} &"
        r" \textbf{\# cand.} & \textbf{\# feasible} & \textbf{$W(\mathrm{greedy})$} &"
        r" \textbf{$W(\mathrm{MIP})$} & \textbf{Opt. Ratio} & \textbf{Same set} \\",
        r"\midrule",
    ]
    for _, r in df.iterrows():
        lines.append(
            f"{label(r['topology'])} & {float(r['headroom_factor']):.2f} &"
            f" {int(r['budget'])} & {int(r['num_candidates'])} &"
            f" {int(r['num_feasible_candidates'])} &"
            f" {num(r['greedy_objective'], 1)} & {num(r['mip_objective'], 1)} &"
            f" {num(r['opt_ratio_pct'], 2)}\\% &"
            f" {'yes' if int(r['same_set']) else 'no'} \\\\"
        )
    lines += [
        r"\bottomrule",
        r"\end{tabular}",
        r"\end{adjustbox}",
        r"\end{table*}",
    ]
    write_table(path, "\n".join(lines))


def build_set_overlap_table(raw: pd.DataFrame, path: str, failure_model: str) -> None:
    """Jaccard overlap between the selected protected sets."""
    main = raw[
        (raw["campaign"] == "main")
        & (raw["failure_model"] == failure_model)
        & (raw["is_canonical"].astype(bool))
    ]
    pairs = [
        ("HLP_2020", "C_TA_HLP"),
        ("HLP_2020", "Max_Traffic"),
        ("C_TA_HLP", "Optimal_ILP"),
        ("C_TA_HLP", "Max_Traffic_Cap"),
    ]
    lines = [
        r"\begin{table}[t]",
        r"\centering",
        r"\caption{Jaccard index of the protected-link sets selected by pairs of"
        r" methods, averaged over the canonical base seeds under the "
        + failure_model + r" failure model. The index is $|A\cap B|/|A\cup B|$; when"
        r" both methods select the same set it is $1$, and when the two sets are"
        r" disjoint it is $0$ (an empty union is reported as ``n/a'', not as $1$).}",
        r"\label{tab:set_overlap}",
        r"\footnotesize",
        r"\setlength{\tabcolsep}{3.0pt}",
        r"\begin{adjustbox}{max width=\columnwidth}",
        r"\begin{tabular}{@{}llrrrr@{}}",
        r"\toprule",
        r"\textbf{Topology} & \textbf{B} &"
        + " & ".join(
            r"\shortstack{\textbf{" + a.replace("_", " ") + r"}\\\textbf{vs.}\\\textbf{"
            + b.replace("_", " ") + r"}}"
            for a, b in pairs
        ) + r" \\",
        r"\midrule",
    ]
    for topo in sorted(main["topology"].unique()):
        for budget in sorted(main["budget"].unique()):
            sub = main[(main["topology"] == topo) & (main["budget"] == budget)]
            cells = []
            for a, b in pairs:
                ma = sub[sub["baseline"] == a].sort_values("seed_index")
                mb = sub[sub["baseline"] == b].sort_values("seed_index")
                n = min(len(ma), len(mb))
                if n == 0:
                    cells.append("n/a")
                    continue
                vals = []
                for i in range(n):
                    sa = set(filter(None, str(ma.iloc[i]["protected_links"]).split(";")))
                    sb = set(filter(None, str(mb.iloc[i]["protected_links"]).split(";")))
                    union = sa | sb
                    if not union:
                        continue
                    vals.append(len(sa & sb) / len(union))
                cells.append(f"{np.mean(vals):.3f}" if vals else "n/a")
            lines.append(
                f"{label(topo)} & {int(budget)} & " + " & ".join(cells) + r" \\"
            )
    lines += [
        r"\bottomrule",
        r"\end{tabular}",
        r"\end{adjustbox}",
        r"\end{table}",
    ]
    write_table(path, "\n".join(lines))


# --------------------------------------------------------------------------- #
# Entry point
# --------------------------------------------------------------------------- #

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results-dir", default=os.path.join(ROOT, "results", "canonical"))
    parser.add_argument("--out-dir", default=os.path.join(ROOT, "submission", "manuscript", "generated"))
    parser.add_argument("--protocol", default="v1", choices=["v1", "v2"],
                        help="v1 reproduces the historical capacity-aware captions; "
                             "v2 uses the fluid-objective captions and treats SRLG as "
                             "exploratory.")
    parser.add_argument("--failure-model", default="SRLG",
                        choices=["SRLG", "SLF"])
    parser.add_argument("--secondary-failure-model", default="SLF",
                        choices=["SRLG", "SLF", ""],
                        help="Second failure model reported in its own table.")
    parser.add_argument("--main-headroom", type=float, default=1.5)
    parser.add_argument("--dataset", default="sndlib")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    raw_path = os.path.join(args.results_dir, "raw_results.csv")
    if not os.path.exists(raw_path):
        print(f"ERROR: {raw_path} not found -- run the canonical campaign first")
        return 2
    raw = pd.read_csv(raw_path)
    raw["is_canonical"] = raw["is_canonical"].astype(bool)

    stats_path = os.path.join(args.results_dir, "statistical_comparisons.csv")
    stats = pd.read_csv(stats_path) if os.path.exists(stats_path) else pd.DataFrame()

    unc_path = os.path.join(args.results_dir, "traffic_uncertainty_stats.csv")
    unc = pd.read_csv(unc_path) if os.path.exists(unc_path) else pd.DataFrame()

    stress_path = os.path.join(args.results_dir, "coupling_stress_test.csv")
    stress = pd.read_csv(stress_path) if os.path.exists(stress_path) else pd.DataFrame()

    topologies = sorted(raw["topology"].unique())
    facts = topology_facts(topologies, args.main_headroom, args.dataset, args.seed)
    facts.to_csv(os.path.join(args.results_dir, "topology_facts.csv"), index=False)

    build_topology_table(facts, os.path.join(args.out_dir, "topology_table.tex"))
    build_key_link_table(
        facts, raw, os.path.join(args.out_dir, "key_link_table.tex"), args.failure_model
    )
    build_baseline_table(
        raw, os.path.join(args.out_dir, "baseline_results_table.tex"), args.failure_model,
        protocol=args.protocol,
    )
    build_congestion_table(
        raw, os.path.join(args.out_dir, "congestion_results_table.tex"), args.failure_model,
        protocol=args.protocol,
    )
    if args.secondary_failure_model:
        build_baseline_table(
            raw,
            os.path.join(args.out_dir, "baseline_results_slf_table.tex"),
            args.secondary_failure_model,
            label_suffix="_slf",
            protocol=args.protocol,
        )
    if not stats.empty:
        build_statistical_table(
            stats, os.path.join(args.out_dir, "statistical_results_table.tex"),
            args.failure_model,
        )
    if not unc.empty:
        build_traffic_uncertainty_table(
            unc, os.path.join(args.out_dir, "traffic_uncertainty_table.tex"),
            args.failure_model,
        )
    build_headroom_table(
        raw, os.path.join(args.out_dir, "headroom_results_table.tex"), args.failure_model
    )
    if not stress.empty:
        build_coupling_stress_table(
            stress, os.path.join(args.out_dir, "coupling_stress_table.tex"),
            protocol=args.protocol,
        )
    build_set_overlap_table(
        raw, os.path.join(args.out_dir, "set_overlap_table.tex"), args.failure_model
    )

    # Machine-readable provenance for every generated table.
    provenance = {
        "results_dir": os.path.relpath(args.results_dir, ROOT),
        "raw_results_sha": None,
        "protocol": args.protocol,
        "failure_model": args.failure_model,
        "main_headroom": args.main_headroom,
        "dataset": args.dataset,
        "seed": args.seed,
        "tables": sorted(os.listdir(args.out_dir)),
    }
    try:
        import hashlib
        with open(raw_path, "rb") as fh:
            provenance["raw_results_sha256"] = hashlib.sha256(fh.read()).hexdigest()
    except OSError:
        pass
    with open(os.path.join(args.out_dir, "provenance.json"), "w", encoding="utf-8") as fh:
        json.dump(provenance, fh, indent=2)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
