# C-TA-HLP: Capacity-Constrained Traffic-Adaptive Hybrid Link Protection for Carrier-Grade IP Networks

[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/)
[![Tests: 41 passed](https://img.shields.io/badge/tests-41%20passed-brightgreen.svg)](https://github.com/ihkokil/c-ta-hlp)
[![License: Apache 2.0](https://img.shields.io/badge/License-Apache%202.0-blue.svg)](LICENSE)
[![Target Venue: IEEE TNSM](https://img.shields.io/badge/Target-IEEE%20TNSM-orange.svg)](https://ieeexplore.ieee.org/xpl/RecentIssue.jsp?punumber=4275028)

This repository contains the complete reference implementation, exact Mixed-Integer Linear Programming (MIP) formulation, evaluation framework, and manuscript artifacts for **C-TA-HLP** (*Capacity-Constrained Traffic-Adaptive Hybrid Link Protection*), submitted to *IEEE Transactions on Network and Service Management (IEEE TNSM)*.

---

## 1. Overview and Problem Statement

Carrier-grade IP backbones require sub-50 ms packet forwarding upon link failures while keeping router forwarding table state bounded. **Hybrid Link Protection (HLP)** ([Geng *et al.*, JCN 2020](https://doi.org/10.1109/JCN.2019.000056)) combines local **Loop-Free Alternates (LFA)** with selective multi-hop **Backup Path Protection (BPP)** tunnels. However, standard HLP suffers from two critical limitations:

1. **Traffic Blindness**: It ranks candidate key links purely by unweighted topological reachability, treating heavily loaded core corridors and lightly loaded edge stubs identically.
2. **Congestion Blindness**: It ignores post-failure link capacity constraints, steering failover traffic into bottleneck links and inducing secondary downstream congestion drops.

### The C-TA-HLP Solution

**C-TA-HLP** resolves both limitations by introducing:

* **Traffic-Adaptive Gain ($\Delta_T(e)$)**: Proactively weights each protected link by its aggregate rescued traffic volume and repair path reliability:
  $$\Delta_T(e) = \sum_{(s,d) \in e.P} T(s, d) \cdot p_e \cdot A(P_{\text{repair}}(e))$$

* **Continuous Congestion Penalty ($\Phi(e)$)**: Dynamically derates candidate gains when shifted detour flows exceed link headroom:
  $$\Phi(e) = \prod_{k \in P_{\text{repair}}(e)} \min\left(1.0, \; \frac{C_k}{L_e(k)}\right)$$

* **Exact Theoretical Benchmark**: Formulates the budget- and capacity-constrained problem as a 0-1 Multidimensional Knapsack Problem (0-1 MKP) solved to global optimality using the SciPy HiGHS branch-and-cut solver.

---

## 2. Key Theoretical Contributions

* **Lemma 1 (Modularity under Strict Single-Link Failures)**: Under independent single-link failures with precomputed repair paths and non-binding capacities, the rescued traffic objective is strictly modular (additive). Consequently, greedy sorting by marginal traffic coefficients is **globally optimal**, matching the exact 0-1 MIP.

* **SRLG Submodularity (Open)**: When links share physical conduits (Shared Risk Link Groups), overlapping rescued flows introduce diminishing returns. The unconstrained objective exhibits diminishing returns; the capacitated case remains NP-hard and its approximation ratio is an open problem.

* **NP-Hardness under Bounded Capacities**: When link bandwidth constraints are active, detour flows from multiple protected links interact on shared links, transforming the problem into an NP-hard 0-1 Multidimensional Knapsack Problem.

---

## 3. Empirical Results Summary (Honest)

Evaluated across four real-world carrier topologies from **SNDlib** (Abilene, GÉANT, Germany50, Nobel-EU) with empirical demand matrices across budgets $B \in \{2, 4, 6, 8\}$ under the SRLG failure model:

| Metric | C-TA-HLP Performance | Key Finding |
|---|---|---|
| **MIP Optimality Ratio** | **100.0%** across all 160 SNDlib cells | Matches exact MIP objective exactly (0 cells below 100%) |
| **Availability (Nobel-EU, B=2)** | **+0.0421 pp gain** ($p < 0.001$, $d = 5.07$) | **Win** — congestion penalty helps |
| **Availability (Germany50, B=8)** | **−0.0498 pp loss** ($p < 0.001$, $d = -9.37$) | **Loss** — hard constraint refuses useful repairs |
| **Availability (Abilene, B=4)** | **−0.2000 pp loss** ($p < 0.001$, $d = -1.68$) | **Loss** — same reason |
| **Availability (GÉANT, B=8)** | **−0.0387 pp loss** ($p < 0.001$, $d = -1.81$) | **Loss** — same reason |
| **Stress-Test Gap (synthetic)** | Min Opt. Ratio **84.58%** | Genuine greedy-MIP gap on narrow-bypass topologies |
| **Mechanism Diagnostics** | 97.5% of cells reject ≥1 candidate, min $\Phi = 0.469$ | Mechanism now measurably discriminates |

**Central honest finding**: The hard per-scenario capacity constraint (design requirement) forbids installing repairs whose detour slightly overloads a link, while the fluid simulator only drops the excess. Refusing such repairs costs more than it saves on Abilene/Germany50/GÉANT, but pays on Nobel-EU where the coupling structure differs.

---

## 4. Repository Structure

```
c-ta-hlp/
├── data/
│   ├── gml/                      # Internet Topology Zoo graphs (100+ topologies)
│   ├── rocketfuel/               # CAIDA Rocketfuel traces (.gitkeep + .cch files)
│   └── sndlib/                   # SNDlib carrier graphs (4 benchmark topologies)
├── experiments/
│   ├── run_canonical_campaign.py     # Single canonical campaign (5 seeds, 20 perturbed matrices)
│   ├── run_evaluator_campaign.py     # Legacy SRLG/IBF evaluator runner
│   ├── run_statistical_experiments.py # Multi-replicate hypothesis testing
│   ├── run_mechanism_diagnostics.py   # Mechanism diagnostics (Φ, candidate rejection)
│   ├── run_budget_sweep.py            # Budget sweep diagnostic
│   ├── run_compute_time.py            # Computational complexity benchmarking
│   ├── run_demo.py                    # Quick interactive demonstration
│   └── run_table_reproduction.py      # Baseline reproduction diagnostics
├── results/
│   └── canonical/                # **Single source of truth** for all paper numbers
│       ├── raw_results.csv       # 3552 rows (5 seeds × 4 topologies × 4 budgets × 7 baselines × 2 failure models)
│       ├── canonical_summary.csv
│       ├── statistical_comparisons.csv
│       ├── traffic_uncertainty_stats.csv
│       ├── headroom_sensitivity.csv
│       ├── coupling_stress_test.csv
│       ├── mechanism_diagnostics.csv
│       └── environment_metadata.json
├── scripts/
│   ├── build_canonical_tables.py     # Rebuilds all 11 LaTeX tables from results/canonical/
│   ├── build_canonical_figures.py    # Rebuilds all 4 PDF figures from results/canonical/
│   ├── claims.py                     # Machine-readable claim registry (88 claims)
│   ├── resolve_claims.py             # Resolves %%CLAIM:name%% markers in manuscript
│   └── verify_canonical_artifacts.py # CI gate: verifies tables/claims/prose consistency
├── src/
│   ├── selection.py                  # **Unified selection core** (greedy + exact MIP, shared objective/constraints)
│   ├── capacity.py                   # Scale-free capacity model C_e(α) = α·max(L₀(e), L̄)
│   ├── evaluator.py                  # SLF evaluator (single-link failures)
│   ├── evaluator_srlg.py             # SRLG/IBF evaluator with per-scenario constraints
│   ├── bpp.py                        # Baseline HLP (2020) topological ranking
│   ├── mnp_e.py                      # MNP-e reference (output-equivalent to LFC)
│   ├── ta_bpp.py                     # C-TA-HLP congestion-regularized greedy
│   ├── lfc.py                        # Loop-Free Criterion / LFA evaluation
│   ├── shortest_path.py              # Deterministic tie-breaking Dijkstra
│   ├── topology.py                   # Graph parsers, synthetic generators, metrics
│   ├── sndlib.py                     # SNDlib loader
│   ├── rocketfuel.py                 # Rocketfuel loader / synthetic fallback
│   ├── simulator.py                  # Discrete-event datapath forwarding simulator
│   ├── utils.py                      # Logging, serialization, stable_seed()
│   └── [other modules: availability, bpp, dmpa_e, metrics, path_construction, protection, rocketfuel, simulator, ta_bpp, tbfh, topology, traffic_matrix]
├── tests/                            # 41 automated unit and integration tests (pytest)
├── submission/                       # **Build artifacts (gitignored)**
│   ├── C_TA_HLP_Manuscript.zip       # IEEEtran submission package
│   ├── Cover_Letter_IEEE_TNSM.docx   # Cover letter
│   └── C_TA_HLP_Manuscript/          # Manuscript source (regenerated from canonical)
│       ├── bare_jrnl.tex             # Manuscript source with %%CLAIM: markers
│       ├── claims.json               # 88 claim registry
│       ├── references.bib            # 56 verified bibliography entries
│       ├── IEEEtran.cls              # IEEEtran class
│       ├── figures/                  # 4 PDF figures
│       └── generated/                # 11 LaTeX tables + provenance.json
├── docx/                             # Base paper PDF (gitignored)
├── requirements.txt
├── LICENSE
├── AGENTS.md                         # Agent conventions
└── README.md
```

---

## 5. Installation and Setup

### Prerequisites
* Python 3.10, 3.11, 3.12, 3.13, or 3.14
* Virtual environment recommended

### Installation Steps

```bash
# 1. Clone repository
git clone https://github.com/ihkokil/c-ta-hlp.git
cd c-ta-hlp

# 2. Create and activate a virtual environment
python -m venv venv
# On Linux/macOS:
source venv/bin/activate
# On Windows (PowerShell):
.\venv\Scripts\Activate.ps1

# 3. Install core dependencies
pip install --upgrade pip
pip install -r requirements.txt
```

### Run Automated Test Suite

Verify complete algorithmic correctness, solver feasibility, and regression tests:

```bash
pytest -v
```

All 41 unit and integration tests should pass (`41 passed`).

### Reproducibility Commands

The GitHub Actions environment uses the exact versions in `requirements.lock`,
Python 3.14, and Node.js 24. Reproducibility commands keep generated files under
the selected output directory:

```bash
make smoke OUT=reproduction-output/smoke
make test OUT=reproduction-output/test
make all OUT=reproduction-output/all
```

Equivalent module commands are `python -m scripts.reproduce smoke`,
`python -m scripts.reproduce test`, and `python -m scripts.reproduce all`.
`smoke` runs a reduced deterministic invocation of every experiment entry
point; `test` runs the full pytest suite; `all` runs both before rebuilding the
canonical campaign, generated tables and figures, and resolved archived
manuscript claims. Use `--out PATH` with the module command or `OUT=PATH` with
Make to choose the output root. A confirmatory run is not available until its
seed set and preregistration have been frozen.

---

## 6. Reproducing Paper Experiments

### A. Canonical Campaign (Single Source of Truth)

The **canonical campaign** produces all numbers in the paper from a single execution:

```bash
python experiments/run_canonical_campaign.py --out-dir results/canonical
```

This runs:
- 5 base seeds × 4 topologies × 4 budgets × 7 baselines × 2 failure models = 1,120 canonical cells
- 20 perturbed demand matrices × 4 topologies × 4 budgets × 2 baselines = 640 perturbed cells
- Capacity headroom sweep: 4 topologies × 4 headroom factors × 4 budgets × 4 baselines
- Synthetic coupling stress test: 3 topologies × 4 headroom factors × 4 budgets

### B. Regenerate Tables and Figures from Canonical Data

```bash
# Rebuild all LaTeX tables (outputs to submission/C_TA_HLP_Manuscript/generated/)
python scripts/build_canonical_tables.py --results-dir results/canonical

# Rebuild all PDF figures (outputs to submission/C_TA_HLP_Manuscript/figures/)
python scripts/build_canonical_figures.py --results-dir results/canonical
```

### C. Resolve Manuscript Claims

```bash
# Resolves all %%CLAIM:name%% markers in bare_jrnl.tex
python scripts/resolve_claims.py --results-dir results/canonical
```

### C. Verification Gate (CI)

```bash
# Full verification: raw data consistency, table provenance, claim traceability, prose hygiene
python scripts/verify_canonical_artifacts.py --results-dir results/canonical
```

---

## 7. Evaluator and Simulation Methodology

* **Flow-Level Evaluator**: Resolves every origin-destination flow $(s, d)$ against the link failure state. Flows traversing a severed link attempt fast reroute: (1) primary shortest path, (2) LFC alternate next-hop, (3) multi-hop BPP repair tunnel, or (4) dropped.
* **Capacity Derating Model**: Proportional fluid allocation. When transient shifted traffic exceeds physical link bandwidth $C_k$, delivery is derated by the bottleneck survival ratio $\min(1, C_k / L_k)$.
* **Dual Estimands**:
  * `unconditional` (Default): Every link fails independently with probability $p_e$. Evaluates global network availability including zero-failure trials.
  * `conditional`: Exactly one link is drawn per trial. Evaluates delivery performance conditioned on a failure occurrence.
* **Deterministic Tie-Breaking**: All shortest path and greedy candidate evaluations enforce strict tie-breaking by node index and link pair tuple, guaranteeing reproducibility across platforms.

---

## 8. Claim Traceability

Every numeric claim in the manuscript appears as a `%%CLAIM:name%%` marker and is declared in `submission/C_TA_HLP_Manuscript/claims.json` with:
- CSV source file
- Declarative query (filter + aggregate)
- Format specification

The `scripts/resolve_claims.py` tool evaluates queries against `results/canonical/` and writes the resolved manuscript. `scripts/verify_canonical_artifacts.py` verifies consistency end-to-end.

---

## 9. License

This project is licensed under the **Apache License 2.0**. See the [LICENSE](LICENSE) file for complete details.

---

## 10. Citation

If you use this codebase, the C-TA-HLP algorithm, or the evaluation framework in your research, please cite:

```bibtex
@article{khan2026ctahlp,
  title={{C-TA-HLP: Capacity-Constrained Traffic-Adaptive Hybrid Link Protection for Carrier-Grade IP Networks}},
  author={Khan, Md. Iqbal Haider and Imran, Md Latiful Khabir Khan},
  journal={IEEE Transactions on Network and Service Management},
  year={2026},
  note={Under Review}
}
```

For the baseline two-stage HLP scheme, please also cite the foundational work:

```bibtex
@article{geng2020hlp,
  title={A Hybrid Link Protection Scheme for Ensuring Network Service Availability in Link-State Routing Networks},
  author={Geng, Haijun and Zhang, Han and Shi, Xingang and Wang, Zhiliang and Yin, Xia and Zhang, Ju and Hu, Zhiguo and Wu, Yong},
  journal={Journal of Communications and Networks},
  volume={22},
  number={1},
  pages={46--60},
  year={2020},
  doi={10.1109/JCN.2019.000056}
}
```