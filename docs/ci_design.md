# CI and reproducibility design — Phase 0 draft

> **Update (2026-12-18):** the `ci-results` branch publishing was removed as
> redundant. Run status/logs are no longer pushed to a git branch; evidence
> lives in Actions artifacts (30-day retention) and the Actions UI, and the
> workflow holds no `contents: write` permission. The `publish-ci-results`
> job and `scripts/publish_ci_status.py` are deleted, and the `ci-results`
> record format section below is retained for history only.

## Purpose and current status

The repository is moving from a locally generated result set to a CI-only scientific record. This document proposes the implementation required by E5–E10. It does not assert that the current workflow or canonical results meet those requirements. Phase 0 made no workflow changes and ran no project code.

Gate 0 choices: keep the repo's existing `.gitignore`; add a focused tracked `archive/v0_submission/` copy of the old manuscript source, claims, references, required TeX/class inputs, tables and figures (not the third-party HLP PDF); pin SciPy with its bundled HiGHS; use a 50 MB `ci-results` payload guard; do not use Git LFS. The Actions quota is unknown, so the first heavy run requires a fresh estimate and explicit approval. The archive's 19 copied files have been verified against `SHA256SUMS`; `README.md` documents the snapshot and is intentionally outside that historical-input manifest.

Phase 1 implementation is complete. The fast-tier workflow on `revision/q1` passes all checks (run 48595610059). The workflow targets pushes and pull requests for `revision/**`, pins `ubuntu-24.04`, Python `3.12.16`, and resolved action SHAs, installs `requirements.lock`, verifies archive/data hashes, regenerates and compares the archived tables and figures, resolves the archived claim markers, smoke-runs the experiment entry points, and runs pytest. The sole write-enabled `publish-ci-results` job records start/end status and failed-job log tails on `ci-results`. Heavy and release triggers are intentionally not enabled in this bootstrap workflow; they will be added only after the method, shard and approval gates are ready.

Phase 2 (correctness infrastructure) is complete. 13 new test modules added, all 107 tests pass.

Phase 3 (methods redesign) is complete. Added unavailability decomposition, mechanism diagnostics, and Phi statistics to `src/evaluator.py`. All 107 tests pass.

Phase 4 (preregistration) is in progress. Preregistration document (`docs/preregistration.md`) and freeze JSON (`docs/prereg_freeze.json`) created with frozen results-code hash `f5930d680e5b304dfcc965c1a2d5dff3644bcdf5dcd80c8efdd0c75697d9e2b1` and exploratory seed set `exploratory-v1` (seeds 42-46). Confirmatory seed set TBD.

## Existing state and evidence

- Existing workflow: `.github/workflows/experiments.yml`, but it targets `main` and `v*`, uses `ubuntu-latest`, Python `3.12`, action version tags, and global `contents: write`. It invokes several paths absent from the tracked repository (including `scripts/verify_consistency.py`, `scripts/build_all_tables.py`, `plotting/`, and `latex/`).
- Dependencies: `requirements.txt` permits ranges. `requirements.lock` now pins all runtime and test dependencies to the versions observed in the last successful Actions run (Python 3.12.16); the new lock has not yet been installed or validated by CI.
- Solver: `src/selection.py` calls `scipy.optimize.milp`, SciPy's HiGHS-backed interface, with `mip_rel_gap=0`. There is no explicit seed/thread parameter or a secondary objective/tie-break for equal-optimum solutions. The accepted plan is to pin SciPy and record its bundled solver provenance; verify the exposed HiGHS version and actual control surface during CI implementation.
- Existing result metadata: canonical campaign command, Python 3.14.7, NumPy 2.5.3, pandas 3.0.6, SciPy 1.18.1, Windows host, commit `18018f086a2708d070ca475cb5429c787d2de4c0`, and elapsed time `979.111` seconds. These are provenance for the existing local snapshot, not CI provenance.
- GitHub Actions history: run `47750939845` completed successfully on the old workflow at commit `18018f0`; its unit-test job took about 29 seconds, the comprehensive campaign about 19m56s, statistical campaign about 9m02s, and SRLG campaign about 2m37s. This is historical sizing evidence only, not a result run for the current `revision/q1` SHA.
- Current tracked `results/canonical/` files occupy roughly 2.2 MB in total (`raw_results.csv` roughly 1.4 MB). A 50 MB guard is adequate for the checked-in set but must be enforced after every run.
- CI feasibility is observed: repository visibility is public, Actions history is accessible, and `gh` is authenticated. `git ls-remote` found no current `ci-results` branch; the actual publisher permission has not been tested. The publisher must create the orphan branch on its first successful write and fail explicitly if it cannot.

## Workflow shape

Keep the existing workflow file unless the implementation proves a second file is substantially cleaner. Use pinned action commit SHAs, `permissions: contents: read` at workflow scope, and give `contents: write` only to a narrowly scoped publishing job. Do not use personal tokens or secrets. Add `timeout-minutes` to every job.

### Fast tier

Trigger on pushes to `revision/**` and pull requests. Use `ubuntu-24.04`, exact Python patch version, a fully resolved dependency lock (hashes where feasible), and the fixed environment:

`PYTHONHASHSEED=0`, `OMP_NUM_THREADS=1`, `OPENBLAS_NUM_THREADS=1`, `MKL_NUM_THREADS=1`, `NUMEXPR_NUM_THREADS=1`, `TZ=UTC`, `LC_ALL=C.UTF-8`.

Run these checks in order:

1. Static manuscript-number scan, claims-registry validation, no-synthetic-fallback gate, data-manifest validation, and code-hash freshness policy.
2. Full existing and new unit-test suite.
3. `--smoke` for every experiment entry point, with outputs isolated under a CI temporary `--out`.
4. Regenerate tables, figures and resolved claims from committed canonical results; verify provenance and compare outputs against committed generated files.
5. Build the tracked Phase 0 source archive in TeX Live, check undefined references, missing files/labels, empty figures, overfull-box log, and page count. The current local manuscript cannot be seen by Actions until the approved archive is added.
6. A publisher job records status and logs to orphan branch `ci-results`; do not allow ordinary jobs to push there.

Fast-tier workflow concurrency is per ref and may cancel a superseded branch fast run. It must not cancel a `run/**` or `release/**` run. Target under 15 minutes; this is a design target, not a measured result.

### Heavy tier

Trigger on tags `run/**` and `release/**`, and `workflow_dispatch` with `kind` and `subset` inputs. First rerun the fast-tier prerequisite on the exact tagged SHA. For each experiment, enumerate a deterministic matrix over `(topology, regime/campaign)`; a first baseline shard plan is:

- Main SNDlib: four named topologies × SLF/SRLG = 8 cells.
- Synthetic stress: three named synthetic topologies × SRLG = 3 cells.
- Perturbed-demand and headroom work: separate campaign shards by topology and relevant failure regime, avoiding duplicated work where the underlying cell configuration is identical.

The matrix is a proposal, not final sizing. Current `run_canonical_campaign.py` is monolithic; Phase 1 must add explicit cell enumeration, mode/seed-set validation, deterministic per-cell files, and a separate deterministic merge. Do not use shard index or execution order in seed derivation. A double-execution run launches the same complete matrix independently twice and byte-compares scientific result files. A separate smoke subset runs both sharded+merged and unsharded and compares outputs.

Merge jobs validate complete expected cell coverage, unique row keys, fixed schema/order, fixed float formatting, and absence of duplicate or missing cells before building tables, figures, claims, and manuscript outputs. Upload heavy outputs as Actions artifacts and publish the compact provenance/status/result payload to `ci-results`.

GitHub's Actions limits documentation currently gives a maximum matrix size of 256 jobs per workflow run. GitHub-hosted job timeouts should be set below the documented 360-minute maximum; shard targets should be well below that ceiling. Re-check the official [Actions limits](https://docs.github.com/en/actions/reference/limits) and [workflow syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax#jobsjob_idtimeout-minutes) when implementing, because GitHub may change its limits.

## Runner-minute estimate and approval boundary

Historical Actions jobs above total approximately 32 runner-minutes for one old pipeline pass (sum of job durations, not workflow wall time, because those campaign jobs ran in parallel). A conservative planning estimate for double execution is:

- One historical set of campaign jobs: about 32 runner-minutes.
- Independent second execution: about 32 runner-minutes.
- Fast-tier prerequisite: budget up to 15 runner-minutes.
- Merge, report, publisher/setup overhead: allow about 5 runner-minutes.
- **Provisional first full heavy-run estimate: approximately 84 runner-minutes.**

This is a planning estimate based on older campaign jobs; code changes, new realistic-regime cells and matrix sharding can change it. Re-estimate from the final shard inventory and CI smoke timings before any heavy tag/dispatch. The user's included Actions quota is unknown. Do not launch the first heavy run until the user has seen the final estimate and explicitly approved it. Stop if the run has no terminal state within twice its expected duration.

## Determinism contract

1. Add exact Python patch and dependency lock; pin runner image to `ubuntu-24.04`; record ImageOS/ImageVersion and exact library/solver versions.
2. Derive seeds with `stable_seed(topology, regime, replicate, method, role)` from a canonical serialized cell identity. Declare distinct exploratory and confirmatory seed-set IDs and refuse mismatched mode/seed use.
3. Keep SciPy's HiGHS-backed MIP single-threaded as supported by the pinned runtime. Check solver options before claiming a seed is configurable; if SciPy exposes no solver seed, document that and establish repeatability with objective tolerance, fixed input order and canonical equal-objective tie resolution. A `mip_rel_gap=0` setting alone does not canonicalize an equal-optimum selected set.
4. Canonicalize topology edges, node order, candidate order, scenarios, result rows, columns, float precision and JSON key order. Preserve only deterministic scientific values in result outputs.
5. Move wall-clock timings, including existing `mip_solve_time_s` and campaign elapsed duration, to `timing/`; label shared GitHub-hosted runner hardware and report medians across repeats. Exclude timing from selection-quality claims and byte-comparison.
6. Store `environment_metadata.json` with commit, tag, `GITHUB_RUN_ID`, runner image/version, Python/solver/library versions, seeds, exact commands, `results_code_hash`, and `ci: true`. Explicitly declare the metadata keys excluded from bytewise result comparison.
7. For double execution, hash each canonical result independently, fail on the first differing file, and write a compact first-difference report (including differing row keys/values) to the failed-run tail.

Current determinism risks include timing columns in CSV/metadata, incomplete seed identity, set/dict iteration order in graph/candidate/scenario paths, no MIP tie-break, SciPy/HiGHS version drift, library-version drift, and result generation under Windows rather than the pinned Linux runner. These are hypotheses to test, not all confirmed sources of nondeterminism.

## Code and reporting hashes

Use `scripts/code_hash.py`; it derives stable digests from Git blob hashes rather than timestamps:

- `results_code_hash`: all tracked blobs under `src/`, `experiments/`, `config/`, plus explicit data manifests and the exact dependency lock. Add a tracked manifest for topology/matrix inputs and their hashes. Do not hash generated outputs into the code hash.
- `reporting_code_hash`: `scripts/build_canonical_tables.py`, `scripts/build_canonical_figures.py`, `scripts/claims.py`, `scripts/resolve_claims.py`, the verifier, and tracked manuscript build sources/templates.

The current result-code path list is `src/`, `experiments/`, `config/`, and `requirements.lock`; the reporting list is the five named scripts above and `archive/v0_submission/`. `config/data_manifest.json` records byte sizes and SHA-256 hashes for all Git-tracked `data/` inputs. `scripts/verify_data_manifest.py` validates exact tracked-path coverage and content. These helpers have not yet been exercised in CI. Enforce E9 warning/failure policy after result provenance is established; do not claim the existing snapshot has CI provenance.

## `ci-results` record format (removed 2026-12-18 — historical only)

The single publisher job checks out/updates the orphan `ci-results` branch and writes:

```text
runs/<ref-slug>/<run_id>/status.json
runs/<ref-slug>/<run_id>/logs/<job>.tail.txt
runs/<ref-slug>/<run_id>/SHA256SUMS
runs/<ref-slug>/<run_id>/results/...   # heavy runs
runs/<ref-slug>/<run_id>/paper/...     # manuscript builds
index.jsonl                            # append-only
```

Write `status.json` once at start (`running`) and once in an `always()` publisher step with terminal state, workflow, run ID/URL, ref, SHA, hashes, timestamps, per-job states, failed steps and environment. Retry push conflicts with rebase; never write run outputs onto `revision/q1`. Apply the approved 50 MB payload guard, GitHub per-file limit, and `SHA256SUMS`; on excess size, publish the size-guard failure and stop. No LFS is authorized.

## Result promotion and provenance

The Phase 1 baseline compares CI-rebuilt outputs with the existing committed outputs and records discrepancies; it does not silently rewrite/promote them. After a later heavy run is green and the user approves promotion, copy only the CI `results/**` mirror to the working tree, validate with `sha256sum -c SHA256SUMS`, and commit the promoted files. Never hand-edit promoted data. Require `ci: true`, run ID, runner image and matching `results_code_hash` for promoted results. Staleness is a warning on ordinary code changes and a hard error under the specified E9 paths and release tags. Move old results with `git mv` to `results/legacy_v1/` only under an approved phase change; do not delete them.

## Preregistration enforcement

Before any confirmatory tag exists, commit `docs/preregistration.md` and immutable-versioned `docs/prereg_freeze.json` with frozen results-code hash, seed-set ID, cells, tests, multiplicity family and exclusions; require a green fast tier. The confirmatory workflow must validate ancestry, exact code hash and seed-set identity before starting. Reject exploratory/confirmatory seed overlap. Permit one confirmatory run per preregistration; log any infrastructure-only rerun and any post-result code change/new preregistration version in the changelog and final report. Do not interpret deterministic seeds as statistical replication.

## Phase gates and non-goals

- **Phase 0 (complete):** static map, claims inventory and design draft; no project command, test, build, solver, notebook, local workflow simulation, push or tag was run.
- **Phase 1 (in progress):** bootstrap the fast workflow and baseline analysis; keep the scientific method unchanged. Report the first CI test failures as findings. No Phase 1 Actions run has yet been dispatched.
- **Phase 2 onward:** add correctness tests and method changes only after the preceding stop gate. Every new path needs a focused unit test or CI smoke coverage.
- **Phase 4:** preregistration commit and a separate user confirmation of the final first-heavy-run estimate must precede confirmatory execution.
- **Phase 7:** tracked `paper/` sources and CI builds; the historical archive remains an immutable source for baseline comparison.

Do not modify `.gitignore`, push without approval, create or move tags outside authorized namespaces, use a personal access token, commit the third-party HLP PDF, or claim a result based on local execution.
