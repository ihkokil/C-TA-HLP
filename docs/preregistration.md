# Preregistration for C-TA-HLP Confirmatory Experiments

**Version:** 1.0  
**Date:** 2026-12-11  
**Results-code hash:** `f5930d680e5b304dfcc965c1a2d5dff3644bcdf5dcd80c8efdd0c75697d9e2b1`  
**Seed-set ID:** `exploratory-v1` (seeds: 42, 43, 44, 45, 46)  
**Confirmatory seed-set ID:** *to be assigned upon preregistration freeze*

---

## 1. Hypotheses (Pre-specified)

### Primary Hypothesis (H1)
**H1:** C-TA-HLP achieves a statistically significant improvement in unconditional traffic availability over HLP (2020) on SNDlib topologies under the SLF failure model, with a two-sided paired test at α = 0.05.

- **Test:** Paired two-sided t-test over the 5 canonical base seeds (42, 43, 44, 45, 46)
- **Metric:** Unconditional traffic availability (T_A)
- **Family:** 4 topologies × 4 budgets = 16 comparisons
- **Correction:** Bonferroni, Holm, and Benjamini–Hochberg over the 16 comparisons

### Secondary Hypothesis (H2)
**H2:** C-TA-HLP never underperforms HLP (2020) on any individual topology-budget cell under the SLF failure model.

- **Test:** One-sided paired test (H0: Δ ≤ 0 vs H1: Δ > 0) with non-inferiority margin δ = 0.001
- **Family:** Same 16 comparisons as H1

### Exploratory Hypothesis (H3)
**H3:** The optimality ratio of C-TA-HLP greedy over exact MIP is 100% on all SNDlib cells under SLF.

- **Test:** Exact equality check (greedy objective = MIP objective) on all 16 cells
- **No multiplicity correction** (this is a deterministic property, not a statistical test)

---

## 2. Experimental Design

### Topologies (SNDlib)
| Topology | Nodes | Edges | Demands |
|----------|-------|-------|---------|
| abilene  | 12    | 15    | 132     |
| geant    | 22    | 36    | 462     |
| germany50| 50    | 88    | 662     |
| nobel-eu | 28    | 41    | 378     |

### Budgets
B ∈ {2, 4, 6, 8} protected key links

### Failure Models
- **SLF (Primary):** Single-link failure, exact enumeration of |E|+1 scenarios
- **SRLG (Secondary):** Synthetic conduit groups, exact enumeration of g+1 scenarios

### Traffic Matrices
- **Canonical:** SNDlib static demand matrices (no perturbation)
- **Uncertainty campaign:** 20 independent perturbed matrices per topology (Gaussian multiplicative noise, σ = 0.20)

### Capacity Model
- Headroom factor α = 1.5 (canonical)
- Headroom sweep: α ∈ {1.1, 1.25, 1.5, 2.0}
- Capacity: C_e = α · max(L₀(e), L̄) where L₀ is LFC-only load, L̄ is mean load

### Baselines (7 methods)
1. LFC_Only
2. Random
3. HLP_2020 (topological reachability)
4. Max_Traffic (traffic volume, capacity-blind)
5. Max_Traffic_Cap (traffic volume, individually capacity-feasible)
6. C_TA_HLP (proposed: traffic-aware + capacity-aware)
7. Optimal_ILP (exact 0-1 MIP via SciPy HiGHS)

### Estimands
- **Unconditional:** Weight all scenarios by their probability (includes no-failure)
- **Conditional:** Condition on exactly one failure (renormalize over failure scenarios)

---

## 3. Statistical Protocol

### Multiplicity Correction
- **Family:** 4 topologies × 4 budgets = 16 comparisons per failure model
- **Separate families:** SLF and SRLG are separate experiments
- **Corrections reported:** Bonferroni, Holm, Benjamini–Hochberg
- **Significance threshold:** α = 0.05 (family-wise for Bonferroni/Holm, FDR for BH)

### Effect Size
- **Cohen's d** for paired samples
- **Relative unavailability reduction:** (U_HLP - U_CTA) / U_HLP × 100%

### Non-inferiority
- **Margin:** δ = 0.001 (absolute traffic availability)
- **Test:** One-sided paired t-test of H0: Δ ≤ -δ vs H1: Δ > -δ

### Replication
- **Canonical seeds:** 5 base seeds (42, 43, 44, 45, 46) — fixes per-link failure probabilities
- **Perturbed replicates:** 20 independent demand matrices per topology
- **CRN seed:** 12345 (controls baseline randomness)

---

## 4. Exclusions

- **SRLG synthetic topologies** (ring20, ring30, grid5x5) are excluded from primary hypotheses; they are stress tests only
- **Headroom sweep** (α ≠ 1.5) is excluded from primary hypotheses; it is a sensitivity analysis
- **Max_Traffic_Cap** is an ablation, not a primary baseline
- **Conditional estimand** is reported but not part of primary hypotheses

---

## 5. Analysis Pipeline (Pre-specified)

1. **Canonical campaign:** Run all 7 baselines on 4 topologies × 4 budgets × 5 seeds × 2 failure models = 1,120 cells
2. **Traffic uncertainty:** 20 perturbed matrices × 4 topologies × 4 budgets × 3 baselines (HLP_2020, C_TA_HLP, Optimal_ILP) = 1,920 cells
3. **Headroom sweep:** 4 headroom factors × 4 topologies × 4 budgets × 4 baselines × 2 failure models = 512 cells
4. **Coupling stress test:** 3 synthetic topologies × 4 headroom factors × 4 budgets = 48 cells
5. **Statistics:** Paired t-tests, Wilcoxon, Cohen's d, multiplicity corrections
6. **Mechanism diagnostics:** Phi statistics, candidate rejection counts, optimality ratios

---

## 6. Preregistration Freeze

This document will be frozen as `docs/prereg_freeze.json` with:
- Exact results-code hash
- Seed-set ID
- Complete cell enumeration
- All analysis parameters

The confirmatory run will only proceed after:
1. This document is committed
2. `docs/prereg_freeze.json` is committed with the exact hash
3. Fast tier is green on the frozen commit
4. User explicitly approves the heavy-run estimate

---

## 7. Deviations from Exploratory Analysis

| Aspect | Exploratory | Confirmatory |
|--------|-------------|--------------|
| Seed set | exploratory-v1 (42-46) | New confirmatory set (TBD) |
| Hypotheses | Post-hoc | Pre-specified above |
| Multiplicity | Ad-hoc | Pre-specified family & corrections |
| Exclusions | None | Pre-specified above |
| Analysis code | Exploratory scripts | Frozen `run_canonical_campaign.py` |

---

*This preregistration is binding. Any deviation must be documented in the final report with justification.*