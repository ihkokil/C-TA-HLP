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
- **v2 status:** the checked-in `results/canonical/` is still the inspected v1 evidence. It is *negative history* for the v1 capacity-aware protocol and must not be promoted to confirmatory status. The v2 fluid-objective protocol uses the fresh `confirmatory-v2` seed set (73001–73005) and a new GitHub Actions run.

## Verification Gate
```bash
python -m pytest -q --no-header                    # current suite: 126 passed, 1 skipped
python scripts/verify_canonical_artifacts.py --results-dir results/canonical
```
The verifier now checks exact paired joins, SLF fluid-objective consistency
(`T_A(C-TA-HLP) - T_A(LFC_Only) == greedy_objective`), and greedy/MIP objective
equality. The old v1 results intentionally fail the v2 prediction check; only
fresh v2 confirmatory results should pass the full gate.

## Submission Package
- **One zip only**: `submission/C_TA_HLP_Manuscript.zip` containing the resolved manuscript + tables + figures + bibliography + class file.
- Cover letter: `submission/Cover_Letter_IEEE_TNSM.docx` — must match the manuscript's actual claims (no overclaims).

## Git Hygiene
- `submission/` is **tracked** in this repository (despite older notes calling it ignored); treat generated tables/figures/resolved tex as build artifacts that must be regenerated from canonical results, not hand-edited.
- `.gitattributes` enforces LF line endings.
- `results/canonical/` is tracked; old result directories are removed.

## What NOT to Touch
- The human will compile the final PDF on Overleaf from `submission/C_TA_HLP_Manuscript/bare_jrnl.tex`.
- Do not rewrite `docx/` files except the cover letter and archiving stale drafts.
- Do not hand-edit `results/canonical/` CSVs, generated tables/figures, or the resolved manuscript. They are build artifacts.
- Do not inspect or reuse the fresh `confirmatory-v2` seeds before the v2 freeze and heavy run.

## Execution Policy
- **All evidence-producing runs happen in GitHub Actions.** The canonical campaign, statistical campaign, mechanism diagnostics, paper gate, and manuscript build are CI-only. This removes machine dependency and lets the editor/reviewer inspect the same locked environment, logs, and artifacts.
- The experiment entry points enforce this: outside `GITHUB_ACTIONS=true` they exit unless `HLP_ALLOW_LOCAL_RUN=1` is set for deliberate development. Such local runs are not citable evidence.
- Pushing `main` or a `revision/**` branch runs the fast tier (data manifest, code hashes, v1 table reproduction, smoke, unit tests) and uploads `code-hashes.json`, `smoke.log`, and `test.log`.
- Pushing a `run/**` or `release/**` tag, or using **Actions → C-TA-HLP Reproducibility → Run workflow → tier=heavy**, runs the full confirmatory campaign and paper gate. Results are uploaded as Actions artifacts (30-day retention); run status and logs are visible in the Actions UI. Nothing is published to a git branch — the workflow holds no `contents: write` permission (the former status-branch publisher was removed as redundant on 2026-12-18).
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
# v1 historical reproduction (matches archive/v0_submission/generated):
python scripts/build_canonical_tables.py --results-dir results/canonical --out-dir submission/C_TA_HLP_Manuscript/generated --protocol v1

# v2 manuscript tables (after the fresh confirmatory run):
python scripts/build_canonical_tables.py --results-dir results/canonical --out-dir submission/C_TA_HLP_Manuscript/generated --protocol v2 --failure-model SLF --secondary-failure-model SRLG
python scripts/build_canonical_figures.py --results-dir results/canonical --out-dir submission/C_TA_HLP_Manuscript/figures --failure-model SLF
```