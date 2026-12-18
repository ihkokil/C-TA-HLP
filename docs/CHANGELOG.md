# Reproducibility and research changelog

This ledger records CI run tags, run IDs, and purposes. It does not treat local
artifacts or untracked snapshots as run evidence.

## Phase 0 — Orientation

- Actions run `47750939845` (historical, old workflow, commit
  `18018f086a2708d070ca475cb5429c787d2de4c0`): inspected as dependency and
  runtime sizing evidence only; not a validation of `revision/q1`.
- No new tag, experiment run, commit, or push was created during Phase 0.

## Phase 1 — CI bootstrap

- Actions run `48574476691` (fast tier, commit `74bb9ce`): **SUCCESS** — all 13 steps green
- Fast-tier workflow on `revision/q1` now passes all checks deterministically
- Archive checksums, data manifest, code hashes, table/figure/claim regeneration, experiment smoke, unit tests all pass
- Run status published to `ci-results` branch

## Phase 2 — Correctness infrastructure

- Actions run `48595610059` (fast tier, commit `b03c7dc`): **SUCCESS** — all 13 steps green
- 13 new test modules added (MIP determinism, data provenance, deterministic output, HLP reference, objective/capacity, submodularity/mechanism, statistics protocol, claims registry, table/figure provenance, prose hygiene, experiment CLI, CI workflow)
- All 107 tests pass (107 passed, 1 skipped)

## Phase 3 — Methods redesign

- Actions run `48601596624` (fast tier, commit `84f9b4b`): **SUCCESS** — all 13 steps green
- Added unavailability decomposition (primary_failure, lfa_failure, bpp_failure, capacity_drops, total_unavailable)
- Added mechanism diagnostics (Phi statistics, candidate rejection stats, optimality ratio)
- Added `unavailability_components` field to `ScenarioResult`
- All 107 tests pass (107 passed, 1 skipped)

## Phase 4 — Preregistration

- Preregistration document (`docs/preregistration.md`) and freeze JSON (`docs/prereg_freeze.json`) created
- Frozen results-code hash: `f5930d680e5b304dfcc965c1a2d5dff3644bcdf5dcd80c8efdd0c75697d9e2b1`
- Exploratory seed set: `exploratory-v1` (seeds 42, 43, 44, 45, 46)
- Confirmatory seed set: TBD (requires explicit approval before heavy run)
- Primary hypothesis: C-TA-HLP improves unconditional traffic availability over HLP_2020 on SNDlib under SLF (paired two-sided t-test, α=0.05, Bonferroni/Holm/BH over 16 comparisons)
- Confirmatory seed set and heavy-run estimate require explicit approval before dispatch

## Maintenance — 2026-12-18

- Removed the `ci-results` branch publishing as redundant. The
  `publish-ci-results` job and `scripts/publish_ci_status.py` are deleted;
  the workflow now holds no `contents: write` permission. Run evidence lives
  in Actions artifacts (30-day retention) and the Actions UI only.
- The `ci-results` orphan branch itself was deleted from the remote after
  this change landed on `main`; heavy-run evidence for run `50322976158`
  remains available as Actions artifacts and in the downloaded local set
  pending promotion to `results/canonical/`.
- Test suite updated: the two publisher-documenting placeholder tests were
  replaced by `test_no_ci_results_branch_publishing`, which guards the
  workflow against reintroducing branch publishing or write permissions.
  Current suite: 126 passed, 1 skipped.
