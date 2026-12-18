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
- (Superseded later the same day: the `create-release` job below legitimately
  requires `contents: write` for attaching the evidence bundle to the GitHub
  Release; the guard test now allows exactly that one job.)

## Maintenance — 2026-12-18 (v2 evidence promotion and release pipeline)

- **v2 confirmatory evidence promoted.** The outputs of GitHub Actions run
  `50322976158` (tag `run/confirmatory/v2-001`, commit `7d68de5`, seeds
  73001–73005, results-code hash `a6a1edc1…` matching the freeze) were copied
  byte-for-byte from the run artifacts into `results/canonical/`, replacing the
  v1 capacity-aware evidence, which remains in the Git history as negative
  history. The paper-gate verdict and a provenance record were added under
  `results/evidence/` (`paper_gate_evaluation.json`, `PROVENANCE.md`). Gate
  outcome: H1 supported (3/16 Bonferroni-significant cells, 16/16 positive),
  H2 supported (minimum per-seed delta exactly 0.0 vs. the −0.001 margin),
  H3 supported (80/80 cells at exact MIP optimality, identical selected sets).
- **Manuscript rewritten for v2.** `submission/C_TA_HLP_Manuscript/bare_jrnl.tex`
  and `claims.json` (72 claims) now present the fluid-objective protocol:
  SLF-primary hypotheses, exact optimality, pointwise non-inferiority, the v1
  negative history, and the exploratory SRLG scope. Tables/figures were
  regenerated with `--protocol v2 --failure-model SLF --secondary-failure-model
  SRLG`, claims resolved, and the verifier passes with the matching flags.
  The resolved manuscript and `claim_values.json` are committed build
  artifacts. `tests/test_manuscript_evidence_binding.py` binds the prose
  literals that claims cannot express (gate p-values/effect sizes, stress-test
  counts, verdict phrases) to the committed gate JSON and canonical CSVs, and
  enforces the marker/claim bijection.
- **Release pipeline replaces branch publishing.** New `create-release` job on
  `release/**` tags builds `C-TA-HLP-<tag>-evidence.zip` via
  `scripts/build_release_bundle.py` (canonical results + evidence + protocol +
  `RELEASE_MANIFEST.json` with per-file SHA-256 and code hashes) and attaches
  it to the GitHub Release; `scripts/write_release_notes.py` renders the notes
  from the committed gate verdict. `manuscript-build` now builds the v2
  manuscript package from the current submission source, and
  `red-team-review` runs the verifier with the v2 flags and uploads its log.
- **Fast tier re-based on v2.** The archived v1 table-reproduction and
  archived-claims steps were replaced by: rebuild v2 tables/figures from
  `results/canonical/` and compare byte-for-byte with the tracked submission
  artifacts, and resolve the submission manuscript's claims strictly.
  `generated/provenance.json` is deliberately excluded from the byte
  comparison: it embeds platform-specific path separators and a listing of
  the output directory's prior contents, so it is not reproducible across
  machines; the `.tex` comparison and the verifier's `raw_results_sha256`
  check are the provenance gates.
- **Locked-environment artifact rebuild.** The fast tier exposed that
  `generated/claim_values.json` had been generated with the authoring
  machine's pandas 3.0.6/numpy 2.5.3 instead of the locked 3.1.2/2.5.5:
  last-ulp float reprs differ between those versions (e.g.,
  `0.19656553699574` vs `0.19656553699574528`). The artifact was
  regenerated in a venv built from `requirements.lock` (matching the CI
  environment), the submission zip rebuilt, and the convention documented
  in `AGENTS.md`. The resolved manuscript tex is format-stable and was
  byte-identical in both environments.
- **Verifier ratio-bound scoping (post-freeze reporting change).** The
  `≤ 100.01%` optimality-ratio bound in `scripts/verify_canonical_artifacts.py`
  now applies to SLF rows only; the exploratory SRLG heuristic-vs-surrogate
  ratio is unbounded by construction (observed up to 553.7% in the v2 data)
  and carries no claim. This changes the reporting-code hash from
  `ccfcc4102445dfbc62e42bd922ba81a9fd07fb3c50b2c3960b7a80dd6b943727` (frozen
  at the confirmatory run) to `c1525aedfa37f6626499297d025dcdc89f82d5f21bffb24dda9cc6bc0a68e98e`.
  The results-code hash is unchanged (`a6a1edc1…`), so the confirmatory
  provenance and the paper gate remain valid; the freeze keeps the historical
  v2-run hashes.
- **Housekeeping.** The stale tracked `index.jsonl` (an artifact of the
  removed branch-publish design) was deleted; `ci-run-results/` (downloaded
  CI artifact bundles) is gitignored local scratch. Test suite: 137 passed,
  1 skipped.
