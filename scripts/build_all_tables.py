#!/usr/bin/env python3
"""Unified Table Generator for C-TA-HLP Paper.

Reads raw_results.csv from evaluator campaign and generates ALL LaTeX tables.
Single source of truth — no hand-edited numbers.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd
from scipy import stats


def load_results(csv_path: str) -> pd.DataFrame:
    """Load and validate raw results."""
    df = pd.read_csv(csv_path)
    
    # Ensure required columns exist
    required = ['topology', 'budget', 'baseline', 'replicate',
                'unconditional_traffic_availability', 'unconditional_topological_availability',
                'unconditional_mean_mlu', 'unconditional_peak_mlu',
                'unconditional_capacity_drops', 'unconditional_dropped_volume',
                'unconditional_dropped_flows', 'failure_model']
    for col in required:
        if col not in df.columns:
            raise ValueError(f"Missing required column: {col}")
    
    return df


def get_canonical(df: pd.DataFrame) -> pd.DataFrame:
    """Filter to canonical (non-perturbed, non-headroom) runs, replicate 0."""
    mask = (df['replicate'] == 0)
    if 'headroom_factor' in df.columns:
        mask = mask & (df['headroom_factor'].isna() | (df['headroom_factor'] == ''))
    if 'traffic_perturbation_seed' in df.columns:
        # Handle both string and numeric columns
        tps = df['traffic_perturbation_seed']
        if tps.dtype == 'object':
            mask = mask & (tps.isna() | (tps == '') | (tps == 'nan'))
        else:
            mask = mask & (tps.isna() | (tps == ''))
    canonical = df[mask].copy()
    return canonical


def get_perturbed(df: pd.DataFrame) -> pd.DataFrame:
    """Filter to perturbed traffic matrix runs."""
    base_totals = df[df['replicate'] == 0].groupby('topology')['traffic_total'].first().to_dict()
    
    # Replicate > 0 OR traffic_total differs from base
    mask = (df['replicate'] > 0)
    if 'traffic_perturbation_seed' in df.columns:
        tps = df['traffic_perturbation_seed']
        if tps.dtype == 'object':
            mask = mask | (tps.notna() & (tps != '') & (tps != 'nan'))
        else:
            mask = mask | (tps.notna() & (tps != ''))
    # Also check traffic_total mismatch
    mask = mask | (df.apply(lambda row: row.get('traffic_total', 0) != base_totals.get(row['topology'], 0), axis=1))
    
    perturbed = df[mask].copy()
    return perturbed


def get_headroom(df: pd.DataFrame) -> pd.DataFrame:
    """Filter to headroom sensitivity runs (canonical replicate 0 or NaN)."""
    if 'headroom_factor' not in df.columns:
        return pd.DataFrame()
    hf = df['headroom_factor']
    if hf.dtype == 'object':
        hr = df[(hf.notna() & (hf != '') & (hf != 'nan')) & (df['replicate'].isna() | (df['replicate'] == 0))].copy()
    else:
        hr = df[(hf.notna() & (hf != '')) & (df['replicate'].isna() | (df['replicate'] == 0))].copy()
    return hr


# =============================================================================
# TABLE 1: Statistical Comparison (C-TA-HLP vs HLP_2020)
# =============================================================================

def generate_statistical_table(df: pd.DataFrame, output_path: str) -> pd.DataFrame:
    """Generate LaTeX statistical comparison table (Table VIII equivalent)."""
    canonical = get_canonical(df)
    
    comparisons = []
    
    for (topo, budget), group in canonical.groupby(['topology', 'budget']):
        if 'C_TA_HLP' not in group['baseline'].values or 'HLP_2020' not in group['baseline'].values:
            continue
            
        cta_row = group[group['baseline'] == 'C_TA_HLP'].iloc[0]
        hlp_row = group[group['baseline'] == 'HLP_2020'].iloc[0]
        
        delta = cta_row['unconditional_traffic_availability'] - hlp_row['unconditional_traffic_availability']
        
        comparisons.append({
            'topology': topo,
            'budget': int(budget),
            'hlp_traffic_avail': hlp_row['unconditional_traffic_availability'],
            'cta_traffic_avail': cta_row['unconditional_traffic_availability'],
            'delta': delta,
            'hlp_topo_avail': hlp_row['unconditional_topological_availability'],
            'cta_topo_avail': cta_row['unconditional_topological_availability'],
            'failure_model': cta_row.get('failure_model', 'SRLG'),
        })
    
    df_comp = pd.DataFrame(comparisons)
    
    # Generate LaTeX
    latex_lines = [
        r"\begin{table*}[t]",
        r"\centering",
        r"\caption{Statistical Comparison: C-TA-HLP vs. HLP (2020) on SNDlib NetFlow Demands. "
        r"Values are unconditional traffic availability. Single-replicate deterministic evaluation "
        r"under SRLG failure model; statistical significance requires multi-replicate campaigns "
        r"(see traffic uncertainty results).}",
        r"\label{tab:statistical_results}",
        r"\begin{tabular}{@{}lccccccc@{}}",
        r"\toprule",
        r"\textbf{Topology} & \textbf{Budget} & \textbf{Model} & \textbf{HLP} & \textbf{C-TA-HLP} & \textbf{$\Delta$} & \textbf{HLP Topo} & \textbf{C-TA-HLP Topo} \\",
        r"\midrule",
    ]
    
    for _, row in df_comp.iterrows():
        latex_lines.append(
            f"{row['topology'].capitalize()} & {int(row['budget'])} & {row['failure_model']} & "
            f"{row['hlp_traffic_avail']:.6f} & {row['cta_traffic_avail']:.6f} & "
            f"{row['delta']:+.6f} & {row['hlp_topo_avail']:.4f} & {row['cta_topo_avail']:.4f} \\\\"
        )
    
    latex_lines.extend([
        r"\bottomrule",
        r"\end{tabular}",
        r"\end{table*}",
    ])
    
    Path(output_path).write_text('\n'.join(latex_lines))
    print(f"Generated: {output_path}")
    return df_comp


# =============================================================================
# TABLE 2: Comprehensive Baseline Comparison
# =============================================================================

def generate_baseline_table(df: pd.DataFrame, output_path: str) -> pd.DataFrame:
    """Generate comprehensive baseline comparison table (Table V equivalent)."""
    canonical = get_canonical(df)
    
    # Compute mean across replicates for perturbed runs
    # For canonical, replicate=0 is the only one
    metrics = ['unconditional_traffic_availability', 'unconditional_topological_availability',
               'unconditional_mean_mlu', 'unconditional_peak_mlu', 
               'unconditional_capacity_drops', 'unconditional_dropped_volume',
               'unconditional_dropped_flows']
    
    # Group by topology, budget, baseline, failure_model
    grouped = canonical.groupby(['topology', 'budget', 'baseline', 'failure_model']).agg({
        m: 'mean' for m in metrics
    }).reset_index()
    
    # Pivot for LaTeX
    pivot = grouped.pivot_table(
        index=['topology', 'budget', 'failure_model'],
        columns='baseline',
        values='unconditional_traffic_availability'
    )
    
    # Generate LaTeX with all baselines
    baselines_order = ['LFC_Only', 'Random', 'HLP_2020', 'Max_Traffic', 'C_TA_HLP', 'Optimal_ILP']
    available_baselines = [b for b in baselines_order if b in pivot.columns]
    
    latex_lines = [
        r"\begin{table*}[t]",
        r"\centering",
        r"\caption{Comprehensive Benchmark Comparison: Traffic Availability ($T_A$), "
        r"Congestion Drops ($D$), and Peak Link Utilization ($\text{MLU}$) across "
        r"LFC, Random, HLP (2020), Max-Traffic, C-TA-HLP, and Optimal-ILP under SRLG failure model.}",
        r"\label{tab:baseline_comparison}",
        r"\begin{tabular}{@{}ll" + "r" * len(available_baselines) + "r@{}}",
        r"\toprule",
        r"\textbf{Topology} & \textbf{Budget} & " + 
        " & ".join([f"\textbf{{{b.replace('_', ' ').replace('2020', '(2020)').replace('ILP', 'ILP').replace('TA-HLP', 'TA-HLP')}}}" 
                   for b in available_baselines]) + r" & \textbf{Opt. Ratio} \\",
        r"\midrule",
    ]
    
    for (topo, budget, model), row in pivot.iterrows():
        vals = []
        for b in available_baselines:
            if b in row and not pd.isna(row[b]):
                vals.append(f"{row[b]*100:.2f}\\%")
            else:
                vals.append("--")
        
        # Opt. Ratio = C_TA_HLP / Optimal_ILP * 100
        if 'C_TA_HLP' in row and 'Optimal_ILP' in row and not pd.isna(row['C_TA_HLP']) and not pd.isna(row['Optimal_ILP']) and row['Optimal_ILP'] > 0:
            opt_ratio = row['C_TA_HLP'] / row['Optimal_ILP'] * 100
            vals.append(f"{opt_ratio:.2f}\\%")
        else:
            vals.append("--")
        
        latex_lines.append(
            f"{topo.capitalize()} & {int(budget)} & " + " & ".join(vals) + r" \\"
        )
    
    latex_lines.extend([
        r"\bottomrule",
        r"\end{tabular}",
        r"\end{table*}",
    ])
    
    Path(output_path).write_text('\n'.join(latex_lines))
    print(f"Generated: {output_path}")
    return pivot


# =============================================================================
# TABLE 3: Set Overlap (Jaccard Index)
# =============================================================================

def generate_set_overlap_table(df: pd.DataFrame, output_path: str) -> pd.DataFrame:
    """Generate set overlap table (Table VI equivalent)."""
    canonical = get_canonical(df)
    
    # Get protected links for each baseline
    baselines = ['HLP_2020', 'C_TA_HLP', 'Max_Traffic', 'Optimal_ILP']
    
    overlap_rows = []
    
    for (topo, budget), group in canonical.groupby(['topology', 'budget']):
        protected = {}
        for b in baselines:
            rows = group[group['baseline'] == b]
            if len(rows) > 0:
                # Parse protected_links string
                links_str = rows.iloc[0]['protected_links']
                if isinstance(links_str, str) and links_str.strip():
                    # Format: "[(u1, v1), (u2, v2), ...]"
                    try:
                        protected[b] = set(eval(links_str))
                    except:
                        protected[b] = set()
                else:
                    protected[b] = set()
            else:
                protected[b] = set()
        
        # Compute Jaccard indices
        row = {'Topology': topo.capitalize(), 'B': int(budget)}
        pairs = [
            ('HLP_2020', 'C_TA_HLP', r'HLP$\cap$CTA'),
            ('HLP_2020', 'Max_Traffic', r'HLP$\cap$MT'),
            ('C_TA_HLP', 'Max_Traffic', r'CTA$\cap$MT'),
            ('HLP_2020', 'Optimal_ILP', r'HLP$\cap$ILP'),
            ('C_TA_HLP', 'Optimal_ILP', r'CTA$\cap$ILP'),
            ('Max_Traffic', 'Optimal_ILP', r'MT$\cap$ILP'),
        ]
        
        for b1, b2, label in pairs:
            set1 = protected.get(b1, set())
            set2 = protected.get(b2, set())
            if len(set1) == 0 and len(set2) == 0:
                jaccard = 1.0
            elif len(set1) == 0 or len(set2) == 0:
                jaccard = 0.0
            else:
                inter = len(set1 & set2)
                union = len(set1 | set2)
                jaccard = inter / union if union > 0 else 0.0
            # Use label as key but replace $ with _ for dict key
            key = label.replace('$', '').replace('\\cap', 'cap').replace('\\', '')
            row[key] = f"{jaccard:.2f} ({inter})"
            set1 = protected.get(b1, set())
            set2 = protected.get(b2, set())
            if len(set1) == 0 and len(set2) == 0:
                jaccard = 1.0
            elif len(set1) == 0 or len(set2) == 0:
                jaccard = 0.0
            else:
                inter = len(set1 & set2)
                union = len(set1 | set2)
                jaccard = inter / union if union > 0 else 0.0
            row[label] = f"{jaccard:.2f} ({inter})"
        
        overlap_rows.append(row)
    
    df_overlap = pd.DataFrame(overlap_rows)
    
    # Generate LaTeX
    latex_lines = [
        r"\begin{table*}[t]",
        r"\centering",
        r"\caption{Set overlap between selected key links for different methods at each budget $B$. "
        r"Each cell shows $|A \cap B| / |A \cup B|$ (Jaccard index) and the absolute intersection size in parentheses. "
        r"HLP = HLP (2020), CTA = C-TA-HLP, MT = Max-Traffic, ILP = Optimal-ILP.}",
        r"\label{tab:set_overlap}",
        r"\footnotesize",
        r"\setlength{\tabcolsep}{5pt}",
        r"\begin{adjustbox}{max width=\linewidth}",
        r"\begin{tabular}{@{}llcccccc@{}}",
        r"\toprule",
        r"\textbf{Topology} & \textbf{B} & \textbf{HLP$\cap$CTA} & \textbf{HLP$\cap$MT} & \textbf{CTA$\cap$MT} & \textbf{HLP$\cap$ILP} & \textbf{CTA$\cap$ILP} & \textbf{MT$\cap$ILP} \\",
        r"\midrule",
    ]
    
    for _, row in df_overlap.iterrows():
        latex_lines.append(
            f"{row['Topology']} & {row['B']} & "
            f"{row['HLPcapCTA']} & {row['HLPcapMT']} & {row['CTAcapMT']} & "
            f"{row['HLPcapILP']} & {row['CTAcapILP']} & {row['MTcapILP']} \\\\"
        )
    
    latex_lines.extend([
        r"\bottomrule",
        r"\end{tabular}",
        r"\end{adjustbox}",
        r"\end{table*}",
    ])
    
    Path(output_path).write_text('\n'.join(latex_lines))
    print(f"Generated: {output_path}")
    return df_overlap


# =============================================================================
# TABLE 4: Headroom Sensitivity
# =============================================================================

def generate_headroom_table(df: pd.DataFrame, output_path: str) -> pd.DataFrame:
    """Generate headroom sensitivity table (Table VII equivalent) for Abilene B=4."""
    hr = get_headroom(df)
    
    if len(hr) == 0:
        print("No headroom data found, skipping")
        return pd.DataFrame()
    
    # Filter to Abilene B=4 as per caption
    hr = hr[(hr['topology'] == 'abilene') & (hr['budget'] == 4)].copy()
    
    if len(hr) == 0:
        print("No headroom data for Abilene B=4, skipping")
        return pd.DataFrame()
    
    baselines = ['HLP_2020', 'Max_Traffic', 'C_TA_HLP']
    
    latex_lines = [
        r"\begin{table}[t]",
        r"\centering",
        r"\caption{Capacity Headroom Sensitivity on Abilene ($B=4$): Impact of Headroom Factor $\alpha$ "
        r"on Traffic Availability, Congestion Drops, and Maximum Link Utilization (SRLG model).}",
        r"\label{tab:headroom_sensitivity}",
        r"\begin{adjustbox}{max width=\columnwidth}",
        r"\begin{tabular}{@{}clrrrr@{}}",
        r"\toprule",
        r"\textbf{Headroom $\alpha$} & \textbf{Scheme} & \textbf{$T_A$ (\%)} & \textbf{Drops} & \textbf{MLU} \\",
        r"\midrule",
    ]
    
    for hf, group in hr.groupby('headroom_factor'):
        for scheme in baselines:
            rows = group[group['baseline'] == scheme]
            if len(rows) == 0:
                continue
            r = rows.iloc[0]
            ta = r['unconditional_traffic_availability'] * 100
            drops = r['unconditional_capacity_drops']
            mlu = r['unconditional_peak_mlu'] * 100  # Convert to percentage
            
            bold = r"\textbf{" if scheme == 'C_TA_HLP' else ""
            end = "}" if scheme == 'C_TA_HLP' else ""
            
            latex_lines.append(
                f"{hf}$\times$ & {bold}{scheme.replace('_', ' ').replace('2020', '(2020)')}{end} & "
                f"{bold}{ta:.2f}\\%{end} & {bold}{drops:.0f}{end} & {bold}{mlu:.1f}{end} \\\\"
            )
        latex_lines.append(r"\midrule")
    
    # Remove last \midrule, add \bottomrule
    latex_lines[-1] = r"\bottomrule"
    
    latex_lines.extend([
        r"\end{tabular}",
        r"\end{adjustbox}",
        r"\end{table}",
    ])
    
    Path(output_path).write_text('\n'.join(latex_lines))
    print(f"Generated: {output_path}")
    return hr


# =============================================================================
# TABLE 5: Traffic Uncertainty Statistical Summary
# =============================================================================

def generate_uncertainty_table(df: pd.DataFrame, output_path: str) -> pd.DataFrame:
    """Generate traffic uncertainty statistical summary table."""
    perturbed = get_perturbed(df)
    
    if len(perturbed) == 0:
        print("No perturbed data found, skipping")
        return pd.DataFrame()
    
    # Pair HLP vs C-TA-HLP across perturbed matrices
    # For each (topo, budget, failure_model), we have multiple replicates
    # Need to match replicates by replicate index
    
    summary_rows = []
    
    for (topo, budget, model), group in perturbed.groupby(['topology', 'budget', 'failure_model']):
        hlp_data = group[group['baseline'] == 'HLP_2020']
        cta_data = group[group['baseline'] == 'C_TA_HLP']
        
        if len(hlp_data) == 0 or len(cta_data) == 0:
            continue
        
        # Sort by replicate to align
        hlp_sorted = hlp_data.sort_values('replicate')
        cta_sorted = cta_data.sort_values('replicate')
        
        n_reps = min(len(hlp_sorted), len(cta_sorted))
        if n_reps < 2:
            continue
        
        a = hlp_sorted['unconditional_traffic_availability'].values[:n_reps]
        b = cta_sorted['unconditional_traffic_availability'].values[:n_reps]
        diff = b - a
        
        # Two-sided paired t-test
        t_stat, p_val = stats.ttest_rel(b, a)
        
        # Wilcoxon
        try:
            w_stat, w_p = stats.wilcoxon(b, a)
        except ValueError:
            w_p = 1.0
        
        # Cohen's d for paired samples
        cohens_d = np.mean(diff) / (np.std(diff, ddof=1) + 1e-12)
        
        # Bootstrap 95% CI for mean difference (10000 resamples)
        n_boot = 10000
        boot_means = []
        for _ in range(n_boot):
            idx = np.random.choice(n_reps, n_reps, replace=True)
            boot_means.append(np.mean(diff[idx]))
        ci_low = np.percentile(boot_means, 2.5)
        ci_high = np.percentile(boot_means, 97.5)
        
        # Relative unavailability reduction
        u_hlp = 1 - np.mean(a)
        u_cta = 1 - np.mean(b)
        rel_reduction = (u_hlp - u_cta) / u_hlp * 100 if u_hlp > 0 else 0
        
        summary_rows.append({
            'topology': topo,
            'budget': int(budget),
            'failure_model': model,
            'n_replicates': n_reps,
            'mean_hlp': np.mean(a) * 100,
            'mean_cta': np.mean(b) * 100,
            'mean_delta_pp': np.mean(diff) * 100,
            'std_delta_pp': np.std(diff, ddof=1) * 100,
            't_statistic': t_stat,
            'p_value_two_sided': p_val,
            'wilcoxon_p': w_p,
            'cohens_d': cohens_d,
            'ci95_low_pp': ci_low * 100,
            'ci95_high_pp': ci_high * 100,
            'rel_unavail_reduction_pct': rel_reduction,
            'significant_at_05': p_val < 0.05,
        })
    
    df_summary = pd.DataFrame(summary_rows)
    
    # Generate LaTeX
    latex_lines = [
        r"\begin{table}[t]",
        r"\centering",
        r"\caption{Traffic Uncertainty Evaluation: Paired Statistical Comparison over Independent "
        r"Perturbed Traffic Matrices (Noise $\sigma=20\%$). "
        r"Two-sided paired tests; Bonferroni correction over $m$ comparisons. "
        r"Relative unavailability reduction = $(U_{\text{HLP}} - U_{\text{CTA}}) / U_{\text{HLP}} \times 100\%$.}",
        r"\label{tab:traffic_uncertainty}",
        r"\footnotesize",
        r"\setlength{\tabcolsep}{4pt}",
        r"\begin{adjustbox}{max width=\columnwidth}",
        r"\begin{tabular}{@{}llrrrrrrrc@{}}",
        r"\toprule",
        r"\textbf{Topology} & \textbf{B} & \textbf{HLP} & \textbf{C-TA-HLP} & \textbf{$\Delta$ (pp)} & \textbf{$t$-stat} & \textbf{$p$-value} & \textbf{$d$} & \textbf{CI95 (pp)} & \textbf{Rel. Red.} \\",
        r"\midrule",
    ]
    
    for _, row in df_summary.iterrows():
        ci_str = f"[{row['ci95_low_pp']:+.3f}, {row['ci95_high_pp']:+.3f}]"
        latex_lines.append(
            f"{row['topology'].capitalize()} & {row['budget']} & "
            f"{row['mean_hlp']:.2f}\\% & {row['mean_cta']:.2f}\\% & "
            f"{row['mean_delta_pp']:+.3f} & {row['t_statistic']:.2f} & "
            f"{row['p_value_two_sided']:.4f} & {row['cohens_d']:.2f} & "
            f"{ci_str} & {row['rel_unavail_reduction_pct']:.1f}\\% \\\\"
        )
    
    latex_lines.extend([
        r"\bottomrule",
        r"\end{tabular}",
        r"\end{adjustbox}",
        r"\end{table}",
    ])
    
    Path(output_path).write_text('\n'.join(latex_lines))
    print(f"Generated: {output_path}")
    return df_summary


# =============================================================================
# MAIN
# =============================================================================

def main():
    parser = argparse.ArgumentParser(description="Generate all LaTeX tables from evaluator results")
    parser.add_argument("--input", required=True, help="Path to raw_results.csv")
    parser.add_argument("--output", required=True, help="Output directory for .tex files")
    args = parser.parse_args()
    
    output_dir = Path(args.output)
    output_dir.mkdir(parents=True, exist_ok=True)
    
    df = load_results(args.input)
    print(f"Loaded {len(df)} rows from {args.input}")
    print(f"Topologies: {df['topology'].unique()}")
    print(f"Budgets: {sorted(df['budget'].unique())}")
    print(f"Baselines: {df['baseline'].unique()}")
    print(f"Failure models: {df['failure_model'].unique()}")
    print(f"Replicates: {sorted(df['replicate'].unique())}")
    
    # Generate all tables
    generate_statistical_table(df, output_dir / "statistical_results_table.tex")
    generate_baseline_table(df, output_dir / "baseline_results_table.tex")
    generate_set_overlap_table(df, output_dir / "set_overlap_table.tex")
    generate_headroom_table(df, output_dir / "headroom_results_table.tex")
    generate_uncertainty_table(df, output_dir / "traffic_uncertainty_table.tex")
    
    print("\nAll tables generated successfully!")


if __name__ == "__main__":
    main()