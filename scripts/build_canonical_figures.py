"""Build every figure shipped with the manuscript from the canonical campaign.

Like ``scripts/build_canonical_tables.py``, this script reads only the
canonical campaign tree, so a figure can never disagree with the table
that ships next to it.

Usage
-----
::

    python scripts/build_canonical_figures.py \
        --results-dir results/canonical \
        --out-dir submission/C_TA_HLP_Manuscript/figures
"""
from __future__ import annotations

import argparse
import os
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.append(ROOT)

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


def style() -> None:
    plt.rcParams.update({
        "font.family": "serif",
        "font.size": 8,
        "axes.labelsize": 8,
        "axes.titlesize": 8,
        "legend.fontsize": 7,
        "xtick.labelsize": 7,
        "ytick.labelsize": 7,
        "figure.dpi": 200,
        "savefig.bbox": "tight",
    })


def fig_baseline(raw: pd.DataFrame, out: str, failure_model: str) -> None:
    main = raw[
        (raw["campaign"] == "main")
        & (raw["failure_model"] == failure_model)
        & (raw["is_canonical"].astype(bool))
    ]
    methods = [
        ("HLP_2020", "HLP (2020)"),
        ("Max_Traffic", "Max-Traffic"),
        ("Max_Traffic_Cap", "Max-Traffic-Cap"),
        ("C_TA_HLP", "C-TA-HLP (ours)"),
    ]
    colors = ["#7f7f7f", "#c49c94", "#8da0cb", "#1f77b4"]
    topos = sorted(main["topology"].unique())
    fig, axes = plt.subplots(1, len(topos), figsize=(3.3 * len(topos), 2.4), sharey=True)
    if len(topos) == 1:
        axes = [axes]
    for ax, topo in zip(axes, topos):
        sub = main[main["topology"] == topo]
        for (key, disp), color in zip(methods, colors):
            xs, ys = [], []
            for budget in sorted(sub["budget"].unique()):
                m = sub[(sub["budget"] == budget) & (sub["baseline"] == key)]
                if m.empty:
                    continue
                xs.append(int(budget))
                ys.append(100.0 * float(m["unconditional_traffic_availability"].mean()))
            if xs:
                ax.plot(xs, ys, marker="o", linewidth=1.2, markersize=3.5,
                        color=color, label=disp)
        ax.set_title(label(topo))
        ax.set_xlabel("Tunnel budget $B$")
        ax.set_xticks(sorted(sub["budget"].unique()))
        ax.grid(True, linewidth=0.3, alpha=0.5)
    axes[0].set_ylabel("Traffic availability $T_A$ (\\%)")
    axes[-1].legend(frameon=False, loc="best")
    fig.tight_layout()
    fig.savefig(out)
    plt.close(fig)
    print(f"wrote {out}")


def fig_headroom(raw: pd.DataFrame, out: str, failure_model: str) -> None:
    sweep = raw[(raw["campaign"] == "headroom") & (raw["failure_model"] == failure_model)]
    methods = [
        ("HLP_2020", "HLP (2020)"),
        ("Max_Traffic", "Max-Traffic"),
        ("Max_Traffic_Cap", "Max-Traffic-Cap"),
        ("C_TA_HLP", "C-TA-HLP (ours)"),
    ]
    colors = ["#7f7f7f", "#c49c94", "#8da0cb", "#1f77b4"]
    topos = sorted(sweep["topology"].unique())
    if not topos:
        return
    budget = int(sorted(sweep["budget"].unique())[0])
    fig, axes = plt.subplots(2, len(topos), figsize=(2.5 * len(topos), 4.0),
                             sharex=True, squeeze=False)
    for col, topo in enumerate(topos):
        for (key, disp), color in zip(methods, colors):
            xs, ta, mlu = [], [], []
            for hf in sorted(sweep["headroom_factor"].unique()):
                m = sweep[
                    (sweep["headroom_factor"] == hf)
                    & (sweep["budget"] == budget)
                    & (sweep["topology"] == topo)
                    & (sweep["baseline"] == key)
                ]
                if m.empty:
                    continue
                xs.append(hf)
                ta.append(100.0 * float(m["unconditional_traffic_availability"].mean()))
                mlu.append(float(m["unconditional_peak_mlu"].mean()))
            axes[0][col].plot(xs, ta, marker="o", linewidth=1.2, markersize=3.5,
                               color=color, label=disp)
            axes[1][col].plot(xs, mlu, marker="o", linewidth=1.2, markersize=3.5,
                               color=color, label=disp)
        axes[0][col].set_title(label(topo))
        axes[1][col].axhline(1.0, color="black", linewidth=0.6, linestyle="--")
        for row in (0, 1):
            axes[row][col].grid(True, linewidth=0.3, alpha=0.5)
    axes[0][0].set_ylabel(r"$T_A$ (\%)")
    axes[1][0].set_ylabel("Peak MLU")
    axes[1][0].set_xlabel(r"$\alpha$")
    axes[1][-1].set_xlabel(r"$\alpha$")
    axes[0][-1].legend(frameon=False, loc="best", fontsize=6)
    fig.tight_layout()
    fig.savefig(out)
    plt.close(fig)
    print(f"wrote {out}")


def fig_uncertainty(raw: pd.DataFrame, out: str, failure_model: str) -> None:
    pert = raw[
        (raw["campaign"] == "traffic_uncertainty")
        & (raw["failure_model"] == failure_model)
    ]
    if pert.empty:
        return
    topos = sorted(pert["topology"].unique())
    budgets = sorted(pert["budget"].unique())
    fig, axes = plt.subplots(1, len(topos), figsize=(3.0 * len(topos), 2.6), sharey=True)
    if len(topos) == 1:
        axes = [axes]
    for ax, topo in zip(axes, topos):
        sub = pert[pert["topology"] == topo]
        data, positions, tick_labels = [], [], []
        pos = 0
        for budget in budgets:
            for key, disp in (("HLP_2020", "HLP"), ("C_TA_HLP", "ours")):
                m = sub[(sub["budget"] == budget) & (sub["baseline"] == key)]
                if m.empty:
                    continue
                data.append(
                    100.0 * m["unconditional_traffic_availability"].to_numpy(dtype=float)
                )
                positions.append(pos)
                tick_labels.append(disp)
                pos += 1
            pos += 0.8
        if data:
            ax.boxplot(data, positions=positions, widths=0.6, showfliers=True,
                       flierprops=dict(markersize=2, markerfacecolor="none"),
                       medianprops=dict(color="black", linewidth=1.0))
            ax.set_xticks(positions)
            ax.set_xticklabels(tick_labels, rotation=0, fontsize=6)
            for boundary in range(len(budgets)):
                ax.axvline(boundary * (2 + 0.8) + 1.4, color="0.8", linewidth=0.4)
        ax.set_title(label(topo))
        ax.set_xlabel("Budget $B$ " + ", ".join(str(b) for b in budgets))
        ax.grid(True, axis="y", linewidth=0.3, alpha=0.5)
    axes[0].set_ylabel(r"Traffic availability $T_A$ (\%)")
    fig.tight_layout()
    fig.savefig(out)
    plt.close(fig)
    print(f"wrote {out}")


def fig_coupling(stress: pd.DataFrame, out: str) -> None:
    if stress is None or stress.empty:
        return
    df = stress.copy()
    topos = sorted(df["topology"].unique())
    fig, ax = plt.subplots(figsize=(6.0, 2.6))
    for topo in topos:
        sub = df[df["topology"] == topo].sort_values(["headroom_factor", "budget"])
        xs = np.arange(len(sub))
        ax.plot(xs, sub["opt_ratio_pct"], marker="o", linewidth=1.1,
                markersize=3.0, label=label(topo))
    ax.axhline(100.0, color="black", linewidth=0.7, linestyle="--")
    ax.set_ylabel(r"Opt. ratio $100\,W_{\mathrm{greedy}}/W_{\mathrm{MIP}}$ (\%)")
    ax.set_xlabel("Synthetic stress-test cell (ordered by $\\alpha$ then $B$)")
    ax.set_ylim(0, 105)
    ax.grid(True, linewidth=0.3, alpha=0.5)
    ax.legend(frameon=False, loc="lower left", ncol=3)
    fig.tight_layout()
    fig.savefig(out)
    plt.close(fig)
    print(f"wrote {out}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results-dir", default=os.path.join(ROOT, "results", "canonical"))
    parser.add_argument("--out-dir", default=os.path.join(ROOT, "submission", "manuscript", "figures"))
    parser.add_argument("--failure-model", default="SRLG")
    args = parser.parse_args()

    style()
    os.makedirs(args.out_dir, exist_ok=True)
    raw_path = os.path.join(args.results_dir, "raw_results.csv")
    if not os.path.exists(raw_path):
        print(f"ERROR: {raw_path} not found -- run the canonical campaign first")
        return 2
    raw = pd.read_csv(raw_path)
    raw["is_canonical"] = raw["is_canonical"].astype(bool)

    fig_baseline(raw, os.path.join(args.out_dir, "baseline_comparison.pdf"),
                 args.failure_model)
    fig_headroom(raw, os.path.join(args.out_dir, "headroom_sensitivity.pdf"),
                 args.failure_model)
    fig_uncertainty(raw, os.path.join(args.out_dir, "traffic_uncertainty_boxplots.pdf"),
                    args.failure_model)
    stress_path = os.path.join(args.results_dir, "coupling_stress_test.csv")
    if os.path.exists(stress_path):
        fig_coupling(pd.read_csv(stress_path),
                     os.path.join(args.out_dir, "coupling_stress.pdf"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
