# Preregistration for C-TA-HLP Confirmatory Experiments

**Version:** 2.0  
**Date:** 2026-12-17  
**Status:** Draft freeze — the results-code hash is recorded in `docs/prereg_freeze.json` only after the v2 implementation is committed.  
**Exploratory seed sets (inspected, not confirmatory):** `exploratory-v1` (42–46), `confirmatory-v1` (100–104)  
**Confirmatory seed set:** `confirmatory-v2` (73001–73005), fresh and untouched at the time of writing

---

## 0. Why v2 exists (deviation history)

The v1 protocol optimised an *expected rescued traffic* objective under hard
per-scenario capacity constraints.  Post-outcome analysis showed that the hard
capacity prefilter was the root cause of the v1 H2 failure: a candidate whose
isolated detour crossed a capacity threshold was rejected even though the
simulator's fluid model still delivered more traffic with that candidate than
with any hard-feasible alternative.

Two v1 seed sets were inspected during development and failure analysis:

| Seed set | Seeds | Status |
|---|---|---|
| `exploratory-v1` | 42, 43, 44, 45, 46 | Inspected; exploratory only |
| `confirmatory-v1` | 100, 101, 102, 103, 104 | Inspected; exploratory only |

Neither set is eligible as v2 confirmatory evidence.  The v2 protocol uses a
**fresh** seed set that has not been evaluated, inspected, or used for algorithm
development before the freeze.

The v1 outcomes are retained as negative history in the repository and must be
reported as deviations if the v1 manuscript text is ever reused.  No v1 result
CSV is promoted to confirmatory status.

---

## 1. Hypotheses (pre-specified for v2)

All primary hypotheses are restricted to the **SLF** failure model on the four
SNDlib topologies.  SRLG/IBF results are exploratory only (see §5).

### Primary Hypothesis (H1)

**H1:** C-TA-HLP v2 achieves a statistically significant improvement in
unconditional traffic availability over HLP (2020) in at least one frozen
SLF topology-budget cell.

- **Test:** paired two-sided t-test over the five confirmatory base seeds
- **Metric:** unconditional traffic availability `T_A`
- **Family:** 4 topologies × 4 budgets = 16 comparisons
- **Corrections:** Bonferroni, Holm, and Benjamini–Hochberg over the 16 comparisons
- **Support criterion:** at least one Bonferroni-adjusted p-value < α = 0.05

### Secondary Hypothesis (H2)

**H2:** C-TA-HLP v2 never underperforms HLP (2020) by more than the frozen
non-inferiority margin in any frozen SLF topology-budget cell or seed.

- **Margin:** δ = 0.001 absolute traffic availability (unchanged from v1)
- **Support criterion:** `T_A(C-TA-HLP) − T_A(HLP) ≥ −δ` for every seed in every frozen cell
- **Reported but not used for support:** one-sided paired t-test of
  `H0: mean(Δ) ≤ −δ` vs `H1: mean(Δ) > −δ`

### Exploratory Hypothesis (H3)

**H3:** The v2 fluid top-B selection attains the exact MIP optimum in every
frozen SLF cell.

- **Test:** `opt_ratio_pct = 100 · W(greedy) / W(MIP) ≥ 99.999` for all
  16 cells × 5 seeds = 80 cells
- **Additional consistency checks:** the stored greedy objective must equal
  `T_A(C-TA-HLP) − T_A(LFC_Only)` and the exact MIP objective within 1e-9
- **No multiplicity correction** (deterministic property, not a statistical test)
- **Scope:** SLF only.  The additive fluid decomposition does not hold under
  SRLG/IBF, so no optimality claim is made there.

---

## 2. Experimental design

### Topologies (SNDlib)

| Topology | Nodes | Edges | Demands |
|----------|-------|-------|---------|
| abilene  | 12    | 15    | 132     |
| geant    | 22    | 36    | 462     |
| germany50| 50    | 88    | 662     |
| nobel-eu | 28    | 41    | 378     |

### Budgets

B ∈ {2, 4, 6, 8} protected key links

### Failure models

- **SLF (primary):** single-link failure, exact enumeration of |E|+1 scenarios
- **SRLG (exploratory):** synthetic conduit groups, exact enumeration of g+1 scenarios

### Traffic matrices

- **Canonical:** SNDlib static demand matrices (no perturbation)
- **Uncertainty campaign:** 20 independent perturbed matrices per topology
  (Gaussian multiplicative noise, σ = 0.20), used only for the secondary
  uncertainty analysis and not for H1/H2/H3

### Capacity model

- Headroom factor α = 1.5 (canonical)
- Headroom sweep: α ∈ {1.1, 1.25, 1.5, 2.0} (sensitivity only)
- Capacity: `C_e = α · max(L₀(e), L̄)` where L₀ is the LFC-only load

### Baselines

1. LFC_Only
2. Random
3. HLP_2020 (topological reachability)
4. Max_Traffic (traffic volume, capacity-blind)
5. Max_Traffic_Cap (traffic volume, individually capacity-feasible; ablation)
6. C_TA_HLP (v2 fluid top-B selection)
7. Optimal_ILP (exact 0-1 MIP over the same fluid objective and budget-only region)

### Estimands

- **Unconditional:** weight all scenarios by their probability (includes no-failure)
- **Conditional:** condition on exactly one failure (renormalize over failure scenarios); reported but not part of primary hypotheses

---

## 3. v2 selection algorithm (frozen)

1. For every candidate key link, compute the **exact fluid marginal gain**
   `δ_e = T_A({e}) − T_A(∅)` using the simulator's own forwarding and fluid
   bottleneck model (`src.evaluator.compute_slf_fluid_marginal_gains`).
2. Under SLF each candidate activates in exactly one failure scenario and
   cannot change the forwarding of any other scenario, so
   `T_A(S) = T_A(∅) + Σ_{e∈S} δ_e`.
3. C-TA-HLP v2 selects the `B` candidates with the largest **strictly
   positive** fluid gains.  Ties are broken by key-link identifier.
4. Optimal_ILP maximises the same linear objective over
   `Σ x_e ≤ B`, `x_e ∈ {0,1}` with `mip_rel_gap = 0`.
5. No hard per-candidate capacity prefilter is used.  The fluid objective
   already prices the congestion induced by a repair path.

The greedy is globally optimal for this modular objective, so H3 expects a
100% optimality ratio.  Any deviation is a software or data failure, not a
scientific negative result.

---

## 4. Statistical protocol

### Multiplicity correction

- **Family:** 4 topologies × 4 budgets = 16 comparisons per failure model
- **Separate families:** SLF and SRLG are separate experiments; only SLF is primary
- **Corrections reported:** Bonferroni, Holm, Benjamini–Hochberg
- **Significance threshold:** α = 0.05

### Effect size

- **Cohen's d** for paired samples
- **Relative unavailability reduction:** `(U_HLP − U_CTA) / U_HLP × 100%`

### Non-inferiority

- **Margin:** δ = 0.001 (absolute traffic availability)
- **Support criterion:** pointwise non-inferiority in every frozen cell/seed
- **Reported test:** one-sided paired t-test of `H0: Δ ≤ −δ` vs `H1: Δ > −δ`

### Replication

- **Confirmatory seeds:** `confirmatory-v2` = 73001, 73002, 73003, 73004, 73005
- **Perturbed replicates:** 20 independent demand matrices per topology
- **CRN seed:** 12345 (controls baseline randomness)

### Evidence integrity

The paper gate performs **exact paired joins** on `(topology, budget, base_seed)`.
Missing, duplicated, or unpaired rows are execution/data failures and cause a
non-zero exit status; they are never silently truncated into a smaller family.

---

## 5. Exclusions and exploratory scope

- **SRLG/IBF** are excluded from H1/H2/H3.  Their fluid objective is
  non-additive because a scenario can contain several candidate repairs at
  once.  SRLG rows are reported as an exploratory capacity-aware heuristic
  (`selection_method = srlg_lrg`) and are labelled as such.
- **Synthetic stress topologies** (ring20, ring30, grid5x5) are stress tests only.
- **Headroom sweep** (α ≠ 1.5) is sensitivity analysis only.
- **Max_Traffic_Cap** is an ablation, not a primary baseline.
- **Conditional estimand** is reported but not part of primary hypotheses.
- **Inspected seed sets** `exploratory-v1` and `confirmatory-v1` are excluded
  from confirmatory evidence.

---

## 6. Analysis pipeline (pre-specified)

1. **Canonical campaign:** 7 baselines × 4 topologies × 4 budgets × 5 seeds × 2 failure models
2. **Traffic uncertainty:** 20 perturbed matrices × 4 topologies × 4 budgets × 3 baselines
3. **Headroom sweep:** 4 headroom factors × 4 topologies × 4 budgets × 4 baselines × 2 failure models
4. **Coupling stress test:** 3 synthetic topologies × 4 headroom factors × 4 budgets
5. **Statistics:** paired t-tests, Wilcoxon, Cohen's d, Bonferroni/Holm/BH corrections
6. **Mechanism diagnostics:** candidate pool, fluid gains, selected-set diagnostics. Under SLF the diagnostics use the v2 fluid top-B selector; under SRLG they use the exploratory capacity-aware greedy.

---

## 7. Preregistration freeze

This document is frozen as `docs/prereg_freeze.json` with:

- exact results-code hash (`scripts/code_hash.py`)
- exact reporting-code hash
- seed-set ID and the complete frozen seed list
- complete cell enumeration
- all analysis parameters and thresholds

The confirmatory run will only proceed after:

1. this document and the freeze JSON are committed;
2. the fast tier is green on the frozen commit;
3. the user explicitly approves the heavy-run estimate;
4. a new `run/**` tag triggers the GitHub Actions canonical campaign.

The fresh confirmatory seeds must not be evaluated or inspected before the
freeze.  Any accidental inspection invalidates the seed set and requires a new
fresh set.

---

## 8. Deviations from exploratory analysis

| Aspect | v1 exploratory | v2 confirmatory |
|--------|----------------|-----------------|
| Objective | Expected rescued traffic + hard capacity filter | Exact fluid marginal gain, budget-only region |
| Selector | LRG + HLP fallback | Deterministic fluid top-B, no fallback |
| Optimality claim | Capacitated MIP ratio | SLF fluid MIP ratio; SRLG excluded |
| Seed set | 42–46 / 100–104 (inspected) | 73001–73005 (fresh, untouched) |
| Evidence joins | Sorted truncation to min(n) | Exact paired join, reject missing/duplicate |
| H3 scope | All canonical SLF cells | Frozen SLF cells with objective consistency checks |

---

*This preregistration is binding once frozen. Any deviation must be documented
in the final report with justification.*
