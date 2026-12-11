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
- `results/canonical/raw_results.csv` — 3552 rows, all campaigns merged.
- `results/canonical/environment_metadata.json` — command line, git commit, Python version, seeds.

## Verification Gate
```bash
python -m pytest -q --no-header                    # 41 tests
python scripts/verify_canonical_artifacts.py --results-dir results/canonical  # 0 failures
```

## Submission Package
- **One zip only**: `submission/C_TA_HLP_Manuscript.zip` containing the resolved manuscript + tables + figures + bibliography + class file.
- Cover letter: `submission/Cover_Letter_IEEE_TNSM.docx` — must match the manuscript's actual claims (no overclaims).

## Git Hygiene
- `submission/` is **ignored** (gitignored) — it's a build artifact directory.
- The manuscript source `submission/C_TA_HLP_Manuscript/` is also ignored (it's regenerated from canonical data).
- `.gitattributes` enforces LF line endings.
- `results/canonical/` is tracked; old result directories are removed.

## What NOT to Touch
- The human will compile the final PDF on Overleaf from `submission/C_TA_HLP_Manuscript/bare_jrnl.tex`.
- Do not rewrite `docx/` files except the cover letter and archiving stale drafts.
- Do not modify `src/`, `experiments/`, `scripts/`, `tests/` — they are correct and verified.

## Execution Policy
- **No local running of experiments or campaigns.** All heavy computations (canonical campaign, statistical experiments, paper gate evaluation, etc.) must run on GitHub Actions.
- Trigger runs by pushing a tag (e.g., `run/confirmatory/001`, `release/v1.0`) — the CI workflow (`.github/workflows/experiments.yml`) will execute the full pipeline.
- Do not run `python -m experiments.run_canonical_campaign`, `python -m scripts.evaluate_paper_gate`, or similar commands locally for production results.
- Local runs are only for quick smoke tests (`make smoke`) or unit tests (`make test`).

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
python scripts/build_canonical_tables.py --results-dir results/canonical --out-dir submission/C_TA_HLP_Manuscript/generated
python scripts/build_canonical_figures.py --results-dir results/canonical --out-dir submission/C_TA_HLP_Manuscript/figures
```