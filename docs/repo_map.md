# Repository map — Phase 0

Static orientation of checkout `0104abdfbb592ff447d3cc5e2c0b150d5debd8a1` on `revision/q1`. This is a path and dependency map, not a validation of scientific claims. No project code or tests were executed to prepare it.

## Tracked inputs and generated outputs

- `data/sndlib/`: four SNDlib GML topologies and associated static OD matrices.
- `data/gml/`: tracked Topology Zoo GML collection, including two synthetic-size GML files.
- `data/rocketfuel/`: only `.gitkeep` is tracked. `.gitignore` excludes `*.cch`, so an Actions checkout has no raw Rocketfuel maps.
- `results/canonical/`: ten tracked CSV/JSON outputs. `raw_results.csv` is the row-level output; other files are summaries, comparisons, sensitivity/mechanism/stress results and environment metadata.
- `submission/`, `docx/`, and `AGENTS.md` are ignored. The source manuscript, claim JSON, bibliography, IEEEtran class, generated tables, figures, cover letter, and third-party HLP PDF are available in this local checkout but not a normal GitHub Actions checkout. Gate 0 selected a focused tracked copy of the old source inputs for CI, excluding the third-party PDF; the source inputs and checksum manifest now live in `archive/v0_submission/`.
- `config/data_manifest.json` lists the SHA-256 and size of each Git-tracked `data/` file. `config/seed_sets.json` records the exploratory seed set; confirmatory seeds are intentionally unset until preregistration. `requirements.lock` pins the dependency versions observed in the last successful Actions run; it has not yet been exercised in the new workflow.
- No tracked CI result ledger or `paper/` source tree exists yet. `requirements.txt` remains a range-based development requirements file; CI is intended to install `requirements.lock`.

## Source modules

| Module | Responsibility / current relationship |
|---|---|
| `src/availability.py` | Path, network, traffic-weighted and bounded exact path-availability calculations. |
| `src/bpp.py` | Original topological BPP/HLP selection and key-link/flow indexing helpers. |
| `src/capacity.py` | Shared baseline-load computation and calibrated capacity model. |
| `src/dmpa_e.py` | DMPA-e next-hop procedure. Not part of the current canonical campaign baseline list. |
| `src/evaluator.py` | SLF data preparation, scenario enumeration, forwarding and fluid delivery evaluator; contains common baseline selectors and calls the unified selection core. |
| `src/evaluator_srlg.py` | SRLG/IBF scenario construction/evaluation, selectors, and capacity-aware candidate preparation; imports shared SLF structures and the selection core. |
| `src/lfc.py` | Loop-Free Criterion alternate-next-hop computation. |
| `src/metrics.py` | Path, protection-overhead, stretch and related network metrics. |
| `src/mnp_e.py` | MNP-e-compatible reference entry point backed by LFC computation. |
| `src/path_construction.py` | Primary SPT path construction, failure-point detection, and path-edge helpers. |
| `src/protection.py` | Public protection-scheme entry points using the shared selection implementation. |
| `src/rocketfuel.py` | Rocketfuel parsers and topology loader; if files are unavailable it explicitly builds a synthetic graph with paper-scale counts. This fallback must never be treated as measured Rocketfuel data. |
| `src/selection.py` | Shared candidate structures, weights, feasibility, greedy selection and SciPy `milp` formulation. The MIP objective is a linear rescued-traffic surrogate `W`, not the evaluator's fluid traffic availability. |
| `src/shortest_path.py` | Deterministic Dijkstra and shortest-path reconstruction helpers. |
| `src/simulator.py` | Separate Monte Carlo forwarding simulator. It has its own tests but the canonical campaign uses exact scenario enumerators, not this simulator. |
| `src/sndlib.py` | SNDlib topology and static demand-matrix loading. |
| `src/synthetic.py` | Ring/grid stress-test topology generation. |
| `src/ta_bpp.py` | Earlier C-TA-BPP traffic-weighted and congestion-penalized selection path. The current evaluators use `selection.py`; this module remains callable and is covered by targeted semantics tests, but is not the canonical implementation. |
| `src/tbfh.py` | TBFH next-hop baseline implementation; not in the current canonical campaign baseline list. |
| `src/topology.py` | GML graph loading, attribute assignment, and random topology helpers. |
| `src/traffic_matrix.py` | Gravity-model OD demand generation and total-demand helper. |
| `src/utils.py` | Shared logging, seed derivation, path/edge and directory helpers. |

### Likely legacy or non-canonical paths

The following are real, tracked implementations, so they are not classified as deleted or proven dead code. They are outside the current canonical `run_canonical_campaign.py` route unless explicitly selected:

- `src/ta_bpp.py`, `src/dmpa_e.py`, `src/tbfh.py`, and `src/simulator.py`.
- `experiments/run_comprehensive_campaign.py`, `run_statistical_experiments.py`, `run_evaluator_campaign.py`, `run_budget_sweep.py`, `run_compute_time.py`, `run_demo.py`, and `run_table_reproduction.py`.
- `src/protection.py` is an alternate API path; usage and parity with the canonical evaluators should be checked before refactoring or removal.

The current workflow itself contains stale references to untracked/nonexistent paths (`scripts/verify_consistency.py`, `scripts/build_all_tables.py`, `scripts/build_comprehensive_tables.py`, `plotting/`, and `latex/`). A repository-wide call graph was not constructed in Phase 0; no further code is labelled dead without that evidence.

## Experiments, reporting and tests

| Path | Role |
|---|---|
| `experiments/run_canonical_campaign.py` | Current consolidated campaign: canonical SNDlib rows, perturbed-demand rows, headroom sweep, synthetic stress tests and environment metadata. |
| `experiments/run_mechanism_diagnostics.py` | Separate diagnostics for candidate rejection and `Phi`; its output path defaults to `results/canonical/`. |
| Other experiment scripts | Earlier, demonstration, diagnostic or timing campaigns as listed above. Their outputs and semantics are not interchangeable with canonical results. |
| `scripts/claims.py` | Loads claim declarations and evaluates filter/aggregate/scale/format queries against CSV files. The default claim path points into ignored `submission/`. |
| `scripts/code_hash.py` | Computes stable hashes from tracked Git blobs for result-producing and reporting code paths. It has not yet been exercised in CI. |
| `scripts/verify_data_manifest.py` | Compares the tracked data files and their bytes against `config/data_manifest.json`. |
| `scripts/resolve_claims.py` | Replaces `%%CLAIM:name%%` markers and writes resolved TeX/claim values. The default source, output and claim paths point into ignored `submission/`. |
| `scripts/build_canonical_tables.py` | Recomputes topology facts and emits LaTeX tables plus a provenance JSON. Its default output is `submission/manuscript/generated/`, which differs from the local source tree's `submission/C_TA_HLP_Manuscript/generated/`. |
| `scripts/build_canonical_figures.py` | Emits four figures from canonical result files. Its default output is also under `submission/manuscript/figures/`, not the local source tree's manuscript path. |
| `scripts/verify_canonical_artifacts.py` | Checks selected raw-result properties, tables, claims and prose. It assumes ignored `submission/` paths and needs stronger source/result/provenance checks before it can serve as the requested CI trust gate. |
| `tests/` | Ten tracked test modules cover baselines, BPP gain, shortest paths, evaluators, LFC, metrics, simulator, statistics, and C-TA-BPP semantics. The README says 41 tests; this has not been rerun in Phase 0. |

## Static reproducibility and correctness risks

1. **Unpinned runtime:** requirements permit broad dependency ranges; the existing Actions workflow installs Python 3.12 without patch pinning on `ubuntu-latest`.
2. **Solver controls:** the shared solver is SciPy's HiGHS-backed `scipy.optimize.milp`, with `mip_rel_gap=0`, but no explicit solver seed, thread setting, or canonical equal-objective selection rule appears in the call.
3. **Timing in output:** the campaign writes elapsed time in environment metadata and `mip_solve_time_s` in raw CSV rows. These must be kept out of byte-compared scientific outputs or moved into a separately labelled timing output.
4. **Seed identity:** stable seed helpers exist, but seed construction is not uniformly keyed by the full topology/regime/replicate/method/role tuple required for sharding and mode separation.
5. **Fallback and ignored data:** the Rocketfuel fallback is real, while the `.cch` files are ignored. A guard must prevent a synthetic topology from entering a real-data claim.
6. **Model mismatch:** `selection.py` optimizes additive `W` with hard scenario constraints; reported `T_A` is produced by a separate flow-level fluid evaluator. The current `Opt. Ratio` cannot be read as a fluid-availability ratio.
7. **Artifact paths:** the reporting scripts, verifier and claims registry point into ignored paths and their defaults do not consistently agree with the actual local manuscript directory.
8. **Current verifier gaps:** the code does not establish a complete provenance chain from each claim to the exact row/value in rendered TeX; its set-overlap raw-data check forms both sets from the same column, so it is not an independent Jaccard verification.

## CI flow proposed

The full workflow specification, shard estimate and stop conditions are in [`ci_design.md`](ci_design.md). Gate 0 selected a focused tracked source archive, SciPy-bundled HiGHS pinning, a 50 MB payload limit, no Git LFS, and the observed public/Actions/`gh` state as sufficient. No workflow changes or CI runs were made in Phase 0.
