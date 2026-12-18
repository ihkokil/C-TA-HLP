# Repository Conventions for AI Agents

## docx/ — The "Junk Drawer"
**Everything in `docx/` is untrusted.** It is a bucket where all notes, drafts, outlines, and scraps were dumped over time.
- **Do not** assume any file in `docx/` is correct, current, or relevant.
- **Do not** use `docx/` content as a source of truth for the manuscript, data, or claims.
- **Do** treat `docx/Q1_Readiness_Audit_2026-12-08.md` as the authoritative audit (it was written by an agent, not the human).
- **Do** archive stale drafts to `docx/archive/` when cleaning up.

## PDFs — Compiled on Overleaf
**The human compiles the final PDF on Overleaf.**
- Any PDF in the repo (`submission/C_TA_HLP_Manuscript/*.pdf`, `docx/Submission/*.pdf`) that is **older than the corresponding `.tex` source** is an obsolete draft.
- **Do not** use repo PDFs for verification. The authoritative PDF is the one the human generates on Overleaf from the current `submission/C_TA_HLP_Manuscript/bare_jrnl.tex`.
- The only PDF that matters is the one the human downloads from Overleaf at submission time.

## LaTeX Source of Truth
- `submission/C_TA_HLP_Manuscript/bare_jrnl.tex` — **the manuscript**. All numbers appear as `%%CLAIM:<name>%%` markers.
- `submission/C_TA_HLP_Manuscript/claims.json` — declares every claim's CSV + query + format.
- `scripts/resolve_claims.py` — resolves markers → `submission/C_TA_HLP_Manuscript/bare_jrnl_resolved.tex` (build artifact).
- `submission/C_TA_HLP_Manuscript/generated/*.tex` — tables rebuilt by `scripts/build_canonical_tables.py` from `results/canonical/`.
- `submission/C_TA_HLP_Manuscript/figures/*.pdf` — figures rebuilt by `scripts/build_canonical_figures.py` from `results/canonical/`.

## Canonical Results
- `results/canonical/` — **single source of truth** for all numbers in the paper.
- `results/canonical/raw_results.csv` — all campaigns merged.
- `results/canonical/environment_metadata.json` — command line, git commit, Python version, seeds, results-code hash.
- `results/evidence/` — the paper-gate verdict (`paper_gate_evaluation.json`) and `PROVENANCE.md` for the confirmatory run whose outputs are committed in `results/canonical/`.
- **v2 status (since 2026-12-18):** the checked-in `results/canonical/` **is** the v2 confirmatory evidence, promoted byte-for-byte from GitHub Actions run `50322976158` (tag `run/confirmatory/v2-001`, seeds 73001–73005, frozen results-code hash `a6a1edc1…`). The v1 capacity-aware evidence is *negative history*: it lives in the Git history (commit `7d68de5` and earlier) and must never be promoted to confirmatory status. Promotion of CI results into the repo requires the documented flow in `docs/ci_design.md` (Result promotion and provenance) — never hand-edit.

## Verification Gate
```bash
python -m pytest -q --no-header                    # current suite: 137 passed, 1 skipped
python scripts/verify_canonical_artifacts.py --results-dir results/canonical \
  --protocol v2 --failure-model SLF --secondary-failure-model SRLG
```
The verifier checks raw-data consistency (SLF optimality-ratio bound, greedy/MIP
objective equality, `T_A(C-TA-HLP) - T_A(LFC_Only) == greedy_objective`, genuine
same-set flags), byte-for-byte table provenance against the v2 builder flags,
claim traceability of the submission manuscript, and prose hygiene (forbidden
claims, citation completeness). The `≤ 100.01%` ratio bound is scoped to SLF
rows: the exploratory SRLG heuristic-vs-surrogate ratio is unbounded by
construction and carries no claim. `tests/test_manuscript_evidence_binding.py`
additionally binds the prose literals that claims cannot express (gate
p-values, effect sizes, stress-test counts) to the committed gate JSON and CSVs.

## Submission Package
- **One manuscript zip**: `submission/C_TA_HLP_Manuscript.zip` containing the resolved manuscript + tables + figures + bibliography + class file.
- **Evidence bundle (separate artifact)**: on `release/**` tag pushes the `create-release` job builds `C-TA-HLP-<tag>-evidence.zip` (canonical results + gate verdict + protocol + `RELEASE_MANIFEST.json` with per-file SHA-256) via `scripts/build_release_bundle.py` and attaches it to the GitHub Release. This is reviewer evidence, not the submission package.
- Cover letter: `submission/Cover_Letter_IEEE_TNSM.docx` — must match the manuscript's actual claims (no overclaims).

## Git Hygiene
- `submission/` is **tracked** in this repository (despite older notes calling it ignored); treat generated tables/figures/resolved tex as build artifacts that must be regenerated from canonical results, not hand-edited.
- **Locked-environment builds:** artifacts that store raw floats (`generated/claim_values.json`) must be generated with the locked dependency versions (a venv installed from `requirements.lock`), not the authoring machine's site-packages. A pandas/numpy version drift (e.g., 3.0.6 vs locked 3.1.2) changes last-ulp float reprs and breaks the fast tier's byte comparison. The resolved `.tex` and tables are format-stable and unaffected.
- `.gitattributes` enforces LF line endings.
- `results/canonical/` and `results/evidence/` are tracked; old result directories are removed.
- `ci-run-results/` is local scratch for downloaded CI artifacts and is gitignored; promoted content goes to `results/canonical/` and `results/evidence/` through the documented promotion flow.

## What NOT to Touch
- The human will compile the final PDF on Overleaf from `submission/C_TA_HLP_Manuscript/bare_jrnl.tex`.
- Do not rewrite `docx/` files except the cover letter and archiving stale drafts.
- Do not hand-edit `results/canonical/` CSVs, generated tables/figures, or the resolved manuscript. They are build artifacts.
- The `confirmatory-v2` seeds (73001–73005) have served their single confirmatory purpose; do not reuse them for exploratory tuning or claim new confirmatory evidence on them without a new preregistration version and fresh seeds.

## Execution Policy
- **All evidence-producing runs happen in GitHub Actions.** The canonical campaign, statistical campaign, mechanism diagnostics, paper gate, and manuscript build are CI-only. This removes machine dependency and lets the editor/reviewer inspect the same locked environment, logs, and artifacts.
- The experiment entry points enforce this: outside `GITHUB_ACTIONS=true` they exit unless `HLP_ALLOW_LOCAL_RUN=1` is set for deliberate development. Such local runs are not citable evidence.
- Pushing `main` or a `revision/**` branch runs the fast tier (data manifest, code hashes, v2 table/figure/claim reproduction against the tracked submission artifacts, smoke, unit tests) and uploads `code-hashes.json`, `smoke.log`, and `test.log`.
- Pushing a `run/**` or `release/**` tag, or using **Actions → C-TA-HLP Reproducibility → Run workflow → tier=heavy**, runs the full confirmatory campaign and paper gate. Results are uploaded as Actions artifacts (30-day retention); run status and logs are visible in the Actions UI. Nothing is published to a git branch (the former status-branch publisher was removed as redundant on 2026-12-18).
- Pushing a `release/**` tag additionally runs `manuscript-build` and `red-team-review` against the committed v2 evidence, and `create-release` attaches the versioned evidence bundle (`C-TA-HLP-<tag>-evidence.zip`) to the GitHub Release. `create-release` is the only job holding `contents: write`.
- Do not run `python -m experiments.run_canonical_campaign`, `python -m scripts.evaluate_paper_gate`, or similar commands locally for production results.

---

## Quick Reference: Claim Resolution
```bash
python scripts/resolve_claims.py \
  --results-dir results/canonical \
  --source submission/C_TA_HLP_Manuscript/bare_jrnl.tex \
  --output submission/C_TA_HLP_Manuscript/bare_jrnl_resolved.tex \
  --values-out submission/C_TA_HLP_Manuscript/generated/claim_values.json
```

## Quick Reference: Rebuild Tables/Figures
```bash
# v2 manuscript tables and figures (results/canonical holds the v2 confirmatory evidence):
python scripts/build_canonical_tables.py --results-dir results/canonical --out-dir submission/C_TA_HLP_Manuscript/generated --protocol v2 --failure-model SLF --secondary-failure-model SRLG
python scripts/build_canonical_figures.py --results-dir results/canonical --out-dir submission/C_TA_HLP_Manuscript/figures --failure-model SLF
# then resolve claims and verify:
python scripts/verify_canonical_artifacts.py --results-dir results/canonical --protocol v2 --failure-model SLF --secondary-failure-model SRLG
```
The v1 historical reproduction is no longer runnable from the working tree:
`results/canonical/` now holds v2 data; v1 evidence and the v1 builder output
live in the Git history and `archive/v0_submission/`.