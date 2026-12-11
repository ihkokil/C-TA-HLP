# Q1 publication-readiness audit and recovery plan

**Audit date:** 2026-12-11  
**Scope:** repository, current manuscript and cover letter, preregistration, experiment/result provenance, paper-gate workflow, and recent Actions evidence.  
**Audit type:** static and run-metadata audit. No confirmatory experiment or paper-gate evaluation was run locally.  
**Status:** not ready to claim that all preregistered hypotheses pass, or that a letter is justified.

## Executive decision

The current evidence does **not** support an honest claim that all three paper-gate hypotheses pass. The confirmatory-v1 Actions run (`48707004814`) successfully completed the fast tier and all five heavy campaign jobs, then failed the paper gate with H1 supported, H2 unsupported, and H3 supported. This is a scientific result under the code frozen for that run—not a solver crash.

There is a second, consequential workflow defect: the paper-gate job did not download the canonical-results artifact produced by the successful heavy campaign. GitHub jobs have isolated workspaces, so the gate evaluated the checked-in `results/canonical/` files. Those files are from an old Windows exploratory-v1 run (seeds 42–46, commit `18018f0`), not confirmatory-v1 (seeds 100–104). The printed H1/H2 values therefore cannot be treated as a valid confirmatory-v1 adjudication. The run is still useful evidence that the workflow's reported gate result was not connected to the run's fresh campaign artifact.

A later best-of-HLP change was proposed to address H2. Its tag run (`48785916622`) failed in **Fast Tier Validation → Run unit tests**; all heavy jobs, including the paper gate, were skipped. Consequently, there is no confirmatory result for that modified method. The code change also occurred after confirmatory-v1 outcomes were seen, so it cannot be presented as a preregistered confirmatory success using the same seed set.

The checked-in diagnostics show the central trade-off: `paper_gate_evaluation.json` reports H1=true/H2=false/H3=true; `paper_gate_fixed.json` reports H1=false/H2=true/H3=true. They are not equivalent, provenance-complete CI evaluations, but they warn that making H2 pass by selecting the better of HLP and the proposed method may erase the H1 advantage. The goal must be a better, correctly measured method—not a relaxed gate.

**Publication decision today:** the repository contains one full journal manuscript and an editor cover letter, but no separate letter-paper manuscript. The cover letter is not a publishable “letter.” Neither one nor two Q1 letters are currently substantiated as separate, original contributions. A Q1 quartile and acceptance cannot be certified without target venues, subject categories, and publication year; passing this code gate would not itself establish Q1 suitability.

## Evidence reviewed

- Current tracked tree and local branch diff; no branch switch or heavy local run.
- `.github/workflows/experiments.yml`, `scripts/evaluate_paper_gate.py`, the frozen protocol, the seed-set config, and the canonical campaign implementation.
- `results/canonical/` metadata and row counts; `results/canonical_fixed/`, `results/canonical_confirmatory/`, and the tracked gate JSONs.
- `submission/C_TA_HLP_Manuscript/bare_jrnl.tex`, the corresponding claims registry, `archive/v0_submission/`, and the tracked IEEE TNSM cover letter.
- Actions run/job status and the CI-published status records for runs [48707004814](https://github.com/ihkokil/C-TA-HLP/actions/runs/48707004814) and [48785916622](https://github.com/ihkokil/C-TA-HLP/actions/runs/48785916622).
- The paper-gate result quoted by the author for run 48707004814.

The Actions API confirms that run 48707004814's canonical artifact exists. The sandbox could not fetch the artifact ZIP from GitHub's external blob storage, so its contents were not independently re-evaluated here. No repo PDF was used to verify the current manuscript.

## Findings by severity

### P0 — Confirmatory evidence and gate are not connected

1. **The gate job reads stale checked-in data.** `canonical-campaign` uploads `canonical-results-${{ github.run_id }}`, but `paper-gate` checks out source and never downloads it. The evaluator therefore reads `results/canonical/canonical_summary.csv` and `raw_results.csv` from the checkout. Their metadata says Windows 11, Python 3.14.7, commit `18018f086a2708d070ca475cb5429c787d2de4c0`, and exploratory seeds 42–46. The heavy run itself was on Ubuntu 24.04/Python 3.12.16 with confirmatory-v1. The existing gate output's 2/16 Bonferroni result is consistent with the local exploratory snapshot, not proof about the artifact produced by that run.
2. **The gate's exit status conflates analysis completion with paper-path eligibility.** The script writes an evaluation JSON, then returns 1 whenever `letter_justified` is false. Run 48707004814's output shows the analysis completed and saved its JSON; the process failed solely because H2 was false. Those are distinct states. The current branch has a pending fix that downloads and checks the canonical artifact, validates expected evidence coverage, and returns success for a completed negative decision unless `--require-letter` is requested. It does not change the scientific verdict.
3. **The best-of method has no successful CI validation.** Run 48785916622 failed at the fast-tier test step; all heavy jobs were skipped. The CI status records results-code hash `ad1ccb52…`, different from the frozen v1 hash `f5930d68…`. No valid confirmatory result exists for this method under that run.

### P0 — Protocol and method changes require a new preregistration

- The v1 preregistration/freeze and changelog do not agree. `docs/preregistration.md` and the Phase 4 changelog say the confirmatory seed set is TBD, while `docs/prereg_freeze.json` and `config/seed_sets.json` specify `confirmatory-v1` seeds 100–104. The Actions tag used that configured set.
- The v1 frozen results-code hash is `f5930d680e5b304dfcc965c1a2d5dff3644bcdf5dcd80c8efdd0c75697d9e2b1`. It matches the code hash recorded for the run 48707004814 tag, but not the later best-of code hash. The latter is a post-outcome method change.
- A re-run of the changed method on the same 100–104 seeds would not repair this as confirmatory evidence: those seeds and the previous outcome have already been inspected. The changed method needs a versioned protocol, a new frozen code hash, and an untouched confirmatory seed set before its confirmatory run. The failed v1 result must remain reported as a deviation/negative result, not be overwritten.
- The evaluator accepts `freeze` parameters but hard-codes topology and budget lists in H1/H2/H3. It does not fully derive the family, threshold, or estimand from the frozen specification. The evaluator and freeze need one executable source of truth.

### P0 — H2 and H3 definitions/accounting need correction before a new gate

- H2's prose calls for a one-sided non-inferiority test with margin 0.001. The evaluator calculates a one-sided t-test p-value, but H2 support is actually determined only by `all(diff >= -0.001)` for every observed seed in every cell; the p-value is reported but not used in the pass condition. That is a materially different decision rule and should be specified and frozen explicitly.
- H1/H2 form pairs by sorting two separate baseline arrays and truncating to `min(n)`, rather than joining on the exact `base_seed` and rejecting missing/duplicate pairs. The current full local file happens to contain matching seeds, but the evaluator should prove pairing rather than assume it.
- In the best-of implementation, `select_cta_hlp` can return the HLP selection when it beats the greedy selection, but diagnostics still store the internal greedy's `greedy_objective`. The optimality-ratio calculation uses that field. If the evaluated algorithm is now a portfolio/fallback policy, H3 must define and compute the ratio for the **selected deployed set** (or explicitly keep H3 limited to the internal greedy and avoid attributing it to the portfolio). Otherwise a 100% ratio may not describe the method whose availability is being reported.
- The gate uses `opt_ratio_pct >= 99.999` as “100%,” while the preregistration says exact equality. Numerical tolerance and its scope need to be preregistered; the observed 99.99999999999999 is normal floating-point representation, but that is not a written tolerance rule.
- Selecting the better result using the same modeled availability metric can make non-inferiority true by construction. This may be a valid algorithm only if the selection is operationally available at deployment and defined before confirmatory data are examined. It cannot be presented as evidence that the original greedy itself is non-inferior.

### P1 — Result directories are not all publication-grade evidence

| Path | Audit observation | Permitted use now |
|---|---|---|
| `results/canonical/` | 3,552 raw rows, exploratory seeds 42–46, Windows/Python 3.14.7, old commit `18018f0`; no CI provenance. | Exploratory/historical only. |
| `results/canonical_confirmatory/` | 10 raw rows, one topology, one seed (100); metadata command explicitly includes `--mode smoke`. | Smoke test only; not confirmatory. |
| `results/canonical_fixed/` | 1,776 raw rows, seeds 100–104, locally generated on Windows; not a CI artifact or a frozen-code validation. | Diagnostic only; not confirmatory. |
| `results/test_fix/` | 10 raw rows, one topology/seed, `--mode smoke`. | Smoke test only. |
| `paper_gate_evaluation.json` / `paper_gate_fixed.json` | Conflicting scientific verdicts without embedded run ID, hash, or full source-artifact identity. | Debug evidence only; do not cite as results. |

Do not promote any of these directories to a journal/letter result source. Preserve them as history until a documented archival plan is approved; do not hand-edit result CSVs.

### P1 — The current journal and cover letter are not internally consistent

- The full journal source is tracked at `submission/C_TA_HLP_Manuscript/bare_jrnl.tex`; the archived v0 manuscript is a different TeX file (different SHA-256), although both claim registries have identical hashes. The current manuscript contains **zero** `%%CLAIM:...%%` markers while the registry contains 88 entries. Most reported numbers are therefore not guaranteed to resolve from the registry.
- The journal's headline evidence is primarily SRLG and mixed performance. The preregistered H1/H2 gate is on SLF. The journal and gate are addressing different experimental claims; a pass on one cannot be used to substantiate the other without an explicit bridge and matching data.
- The current IEEE TNSM cover letter makes claims that conflict with the journal/README: it asserts a proven monotone-submodular result and a `(1-1/e)` guarantee while the manuscript itself says the reliability-weighted case is only sketched and not proven; it reports gains on Germany50 where the manuscript reports losses; and it claims synthetic ISP topologies up to 1,000 nodes while the tracked stress campaign uses ring20, ring30, and grid5x5. The cover letter must not be submitted as written.
- The repository has a full journal source and a **cover letter**, but no separate letter-article source. A letter requires its own self-contained contribution, results, references, and venue-format build. The current simple SLF modularity lemma is not yet established as a sufficiently novel standalone letter contribution.
- The article itself needs a claim-by-claim review before submission. At minimum, reconcile the Opt. Ratio denominator/cell count and its surrogate `W` versus fluid availability `T_A`; align SRLG/SLF descriptions; verify each p-value/effect-size scale and replication unit; remove unsupported scale/deployment statements; and ensure all limitations and negative cells remain visible. The manuscript does acknowledge important hard-capacity versus fluid-drop mismatch and lack of hardware validation, which should be retained.

### P1 — Repository and documentation do not reflect the current state

- `README.md` still has a 41-test badge and describes submission artifacts as gitignored; current tests are 110 passed/1 skipped in a compatible local environment, and `submission/` sources are tracked. `.gitignore` is empty.
- The first engineering-tag run exposed a manifest omission: nine tracked Rocketfuel `.cch` inputs were not listed in `config/data_manifest.json`. The manifest now records their byte sizes and SHA-256 hashes, and `python scripts/verify_data_manifest.py` passes locally. This is a data-integrity inventory correction; it does not establish licensing or research suitability for Rocketfuel claims.
- `docs/repo_map.md`, `docs/ci_design.md`, `docs/paper_claims_inventory.md`, and `docs/CHANGELOG.md` contain Phase 0 descriptions and outdated state. For example, `ci_design.md` says heavy tags are not enabled, despite the current workflow and successful heavy campaign jobs.
- `AGENTS.md` calls `docx/Q1_Readiness_Audit_2026-12-08.md` authoritative, but that file is absent from this checkout. The only file under `docx/` is a PDF of the source paper; it was not used as manuscript verification.
- Generated Python bytecode and one-off `test_fix*.py` files are tracked in the repository. These are a release-hygiene issue and make source review/hash boundaries harder to understand.
- The local 110-test result and smoke run were performed on Python 3.11 with compatibility dependencies, not the exact locked Actions environment. The v1 fast tier passed Python 3.12.16, but the best-of candidate's latest Actions fast tier failed unit tests. That failure must be resolved from its log before any heavy rerun.

### P2 — Q1 strategy and publication ethics are not yet specified

- The repository presently names IEEE TNSM for the regular paper, but no two letter venues or article types are specified. “Q1” is category- and year-dependent; quartile status must be checked for each selected venue and the relevant index/category at submission time.
- A journal followed by one or two letters is not automatically allowed simply because the same project generated multiple results. Each letter must contain a distinct, independently valuable contribution and meet the venue's originality/length rules. The journal must disclose and cite related publications; a later journal cannot merely repackage an earlier letter, nor can letters slice the journal's result set into minimal units.
- No acceptance or Q1 ranking can be promised by making the Actions job green. CI can establish reproducibility; peer review decides novelty, significance, and fit.

## Pending engineering correction on this branch

The current working diff (not yet Actions-validated) changes the Paper Gate workflow to download the run's canonical artifact and checks for the two required CSVs. It changes evaluator exit semantics so a completed “letter not justified” decision is not treated as a software failure, adds frozen-evidence coverage checks, and adds CLI tests. This is appropriate for reporting the result honestly, but it does **not** make H2 pass or justify a letter. It must be validated in the exact Python 3.12.16 locked Actions environment before being relied on.

## Recovery plan and decision gates

### Gate A — Close evidence/protocol audit (now)

1. Keep run 48707004814 as the recorded v1 outcome: H1=true, H2=false, H3=true as printed; explicitly flag that the gate read the wrong (checked-in exploratory) result files, so its inferential values are not accepted as confirmatory-v1 evidence.
2. Treat the best-of change and `results/canonical_fixed/` as exploratory method development only. Do not describe them as a successful confirmatory replication.
3. Recover and inspect the exact CI failure log for run 48785916622; fix only reproducibility/test defects first. Validate artifact download paths and evidence guards in CI before another expensive run.
4. Reconcile preregistration prose, freeze JSON, seed-set config, code hashes, test protocol, H3 ratio definition, manuscript claims, and cover letter. Record every v1 deviation in a changelog; do not rewrite prior results.

**Exit criterion:** a concise, agreed scientific specification says exactly what the method is, what H1/H2/H3 mean, which dataset/estimand/cells are included, how support is decided, and what code/data constitute v1 versus the next version.

### Gate B — Method and theory repair (exploratory only)

1. Define the actual proposed algorithm. If it is a best-of portfolio, specify the selector, information available at deployment, computational cost, tie handling, capacity feasibility, and whether the selection uses the same quantity reported as its outcome.
2. Align surrogate objective `W`, fluid metric `T_A`, H3, and the MIP comparison. Record the objective of the **actual selected set** and recompute the ratio against the MIP on the same feasible set/objective. Add tests for fallback and ties.
3. Revisit H2: decide whether it means per-seed bounded loss, cell-mean non-inferiority, or a formal one-sided test; make the text, code, and decision logic identical. Define pairing by explicit seed joins and require complete coverage.
4. Improve H1 by finding a real, generalizable advantage over HLP—not by weakening multiplicity correction, dropping cells/seeds, or reusing the same sample to tune and claim confirmation. Explore algorithm/objective options only in an explicitly labeled exploratory campaign; preserve negative outcomes and report all tested variants.
5. Red-team the theory: prove the exact SLF modularity assumptions; either prove SRLG submodularity/approximation claims under the implemented availability model or remove them; reconcile the role and guarantee of `Phi`; distinguish the hard-feasibility surrogate from fluid partial drops.

**Exit criterion:** tests and exploratory evidence support one frozen method and its claimed scope. If no method offers both a defensible H1 gain and H2 behavior, abandon the letter gate and write the journal honestly around mixed results.

### Gate C — Freeze protocol v2 before new confirmatory execution

1. Version the preregistration rather than editing v1 in place. Freeze source/results/reporting hashes, estimand, 16-cell family, tests, multiplicity, margins, exclusions, stopping rule, and output schema.
2. Reserve a new confirmatory seed set not used by v1 or exploratory tuning. Record why it is independent and keep it inaccessible to the method-selection phase until freeze.
3. Make the paper-gate evaluator read the freeze rather than duplicating constants. It must fail on wrong hash, wrong seed set, missing/duplicate cell keys, unpaired seeds, incomplete rows, or stale artifact; the completed scientific verdict remains distinct from process success.
4. Require green fast-tier on the exact frozen commit. Run all heavy confirmatory jobs through Actions; download the canonical artifact in the gate; retain the raw artifact, metadata, hashes, and full evaluation JSON. No local production campaign or post-result code patch.

**Exit criterion:** independent Actions output matches the frozen code/seed/cell contract and all results can be rebuilt from the archived artifact.

### Gate D — Journal first, then consider distinct letters

1. Rebuild the full journal from tracked, versioned sources and the accepted CI result set. Replace all result literals with verifiable claims or add a failure-on-mismatch claim ledger. Update tables/figures from the same canonical artifact.
2. Rewrite the cover letter from the final journal and remove unsupported novelty, guarantees, topology-scale, and performance statements.
3. Conduct a separate literature/novelty and target-venue review for the journal and each proposed letter. Confirm each venue's current Q1 category/rank, article type, word limits, originality, prior-publication, and cross-submission rules. User must choose/approve the specific venues before quartile claims are stated.
4. Only then draft one letter if it is a distinct result with a clear standalone contribution. Draft a second only if a second independent contribution exists; do not split one result set into two letters. For a journal submitted first, each later letter should present genuinely new work and cite/disclose the journal; verify venue rules before submission.
5. Have a domain expert and an independent statistician red-team the theory, HLP fidelity, simulator/capacity assumptions, claims ledger, and all negative results. Final visual PDF review remains on the authoritative Overleaf build.

**Publication gate:** a letter is pursued only if its own frozen contribution has robust, reproducible support and an appropriate Q1 venue. A journal may still be submitted with honest mixed findings even if no letter qualifies.

## Decisions needed before starting Gate B/C

1. Confirm that the study may reopen method design and create a **new preregistration version with fresh confirmatory seeds**, while preserving the v1 outcome and history.
2. Name the intended journal and any candidate letter venues (or authorize a shortlist to be researched). Q1 rank and overlap policy cannot be checked without this.
3. Confirm whether the goal is one letter only if supported, or whether to prioritize the complete journal and accept zero letters if no distinct, defensible letter contribution emerges.
