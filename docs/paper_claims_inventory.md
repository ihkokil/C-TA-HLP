# Manuscript claim inventory — Phase 0

## Scope and evidence status

This is a static inventory of the current local manuscript at `submission/C_TA_HLP_Manuscript/bare_jrnl.tex` and its adjacent `claims.json`. Both are ignored by Git and absent from a standard Actions checkout. The inventory is not a claim ledger and does not validate any reported value. Existing canonical CSVs carry metadata from a Windows run and do not yet meet the requested CI provenance contract; no result number from them is promoted here as confirmed evidence.

The intended pipeline is:

`bare_jrnl.tex` marker → `claims.json` filter/aggregate/scale/format → canonical CSV → `resolve_claims.py` rendered TeX → verifier.

The current implementation is incomplete as an enforceable pipeline:

- `claims.py` hard-codes `CLAIMS_PATH` under ignored `submission/`, loads each declaration's CSV/query, and formats the result. It has no manuscript location or explicit expected row identity in the claim schema.
- `resolve_claims.py` substitutes only exact markers; source prose currently contains many numeric literals directly, so a resolver run cannot guarantee all results were generated through it.
- `verify_canonical_artifacts.py` recomputes claim values but primarily prints each formatted value; it does not compare the formatted value against the corresponding rendered prose. It checks for remaining markers only if a resolved file exists.
- The table and figure builders default to `submission/manuscript/...`, whereas the local old manuscript is under `submission/C_TA_HLP_Manuscript/...`.
- The manuscript has been scanned statically for numeric prose. Some numeric text is methodology, definitions, years, or standards references; result values and general numeric text need separate allowlists and claim mapping rather than a blanket regex deletion.

The README describes the old source as an 88-claim registry. This count and all query outputs must be re-established from the tracked archive and baseline CI run before producing the requested ledger.

## Claim families currently expressed in the manuscript

| Family | Current source and likely source data | Phase 1 audit required |
|---|---|---|
| LFA coverage, baseline topology facts and demand skew | Introduction and benchmark descriptions; topology/demand data and the generated topology table | Verify the exact RFC 6571 definitions and ranges; compare prose values with generated facts; ensure units and denominators match. |
| Modular objective under SLF | Abstract, contribution list, theory section and conclusion; `src/evaluator.py`/`src/selection.py` plus theory | Check model assumptions, whether constraints preserve sorting optimality, and wording of “independent single-link failures.” |
| SRLG results, scheme comparisons and “Opt. Ratio” | Abstract, results sections, generated baseline/statistical/stress tables; canonical CSVs | Separate hard-feasible surrogate `W` from fluid `T_A`; rename the ratio; identify each model, topology, budget, seed, and campaign. |
| Paired statistical claims | Multi-matrix section and table; `traffic_uncertainty_stats.csv` | Confirm independent replication unit, pairing, reported p-value correction family, sign, pp/% distinction, confidence intervals, and all cells. |
| Capacity/headroom and mechanism diagnostics | Headroom and mechanism sections; `headroom_sensitivity.csv`, `mechanism_diagnostics.csv`, `mechanism_summary.json` | Confirm table/figure condition labels, actual `Phi` mechanism, candidate counts, and that no statement equates a feasible surrogate with fluid delivery. |
| Synthetic stress and exact benchmark | Stress section and figure; `coupling_stress_test.csv` | Check exact denominator, suboptimal-cell count, zero-feasible cases, and avoid extrapolating synthetic stress topology results to SNDlib. |
| Runtime/scalability and deployment claims | Algorithm complexity and deployment text; timing experiment and cited standards | Separate timing from selection quality; verify standards and bound deployment claims. |
| HLP baseline fidelity | Introduction, baseline definition and Appendix A references | Current local TeX refers to an appendix that is not present. Eq. (6), target-`R` vs budget-`B`, and deviations require source-paper verification. |

## Static issues to test at the Phase 1 baseline

These are observed discrepancies or suspicious wording in the source, not adjudicated findings:

- Abstract and body contain result literals rather than claim markers, despite claims machinery existing. The audit must map every numeric result statement to a claim or remove/allowlist it with a reason.
- Some availability changes are presented at different decimal scales in prose and tables (including the cited `-0.243`/`-0.310` pp versus canonical-table-scale values). Check whether the root cause is an incorrect scale, source column, or unregistered text; do not repair by choosing a preferred value.
- The reported direction “relative unavailability increase up to `-10.27%`” has a sign/wording conflict.
- The statement `Opt. Ratio ≤ 100%` is paired with prose describing equality and “0 below”; these are distinct claims and require explicit registry queries with correct filters.
- Canonical performance deltas and Cohen's `d` may come from different replication units. A deterministic seed spread is not the same estimand as independent perturbed-demand replicates.
- The campaign description uses a base-seed/topology/budget/failure-model/method product that does not match the cited raw-row count. The raw file contains several campaign types; enumerate by `campaign` and full cell key before revising prose.
- Other internal comparisons to check include GEANT budget-specific deltas; the “tied” Abilene headroom description despite unequal quoted values; values and trend language absent from generated tables; a missing `alpha`/MLU label or condition in tables; and Nobel-EU B=8 values reported differently in separate tables. Determine whether the data selection differs before attributing these to a bug.
- The “Opt. Ratio” optimizes the additive hard-feasible surrogate, while tables rank actual fluid traffic availability. The ratio is not an optimality certificate for the reported TA.
- C-TA-HLP and Max-Traffic-Cap can select identical links. Measure whether `Phi` changes anything beyond the hard-feasibility rule rather than claiming an incremental mechanism effect.
- Current table-building code defines both per-prefix and per-link LFA coverage; Table II/III values and the RFC definition need direct reconciliation.
- The manuscript calls a linear-in-selection MIP objective “submodular” and also labels the capacity-constrained problem “capacitated submodular maximization.” Separate the modular surrogate, any set-coverage objective, and the constrained optimization problem.
- Missing/unsupported narrative elements to check include the cited but absent HLP re-derivation appendix, Rocketfuel experiment claims without tracked Rocketfuel maps, figure caption/panel condition mismatches, and SLF cells where the claimed greedy-optimality statement may be immediate from the model.
- Static hygiene candidates include `¡0.001`/p-value formatting, `n/a%`, Markdown emphasis inside LaTeX, repository paths in captions, and internal-notes wording.
- RFC 6571 coverage values are inconsistent across the introduction and taxonomy/coverage discussion. They remain unverified pending direct inspection of the RFC and exact definitions.

## Phase 1 ledger requirements

Generate `docs/claims_ledger.csv` in CI with at least:

`claim_id,location,text,source_file,source_row,reproduced,status`

`reproduced` must be derived from the actual baseline CI run; the status must be one of supported, contradicted, unsupported, or unverifiable. Missing source rows, non-unique or empty query results where a single row is expected, missing markers, duplicate markers, unsupported scales/units, and unmatched rendered values should fail the gate. The ledger must distinguish an unavailable claim from a contradicted one and include the campaign/cell key needed to reproduce it.

## Planned manuscript-input archive

Gate 0 selected a focused `archive/v0_submission/` copy of the old manuscript source, claim JSON, references, required class/source inputs, generated tables, and figures so CI can audit/build the baseline. This archive must be mechanically traced to the local submitted snapshot and include a manifest/checksum. The third-party Geng et al. PDF is not to be committed. No archive files have been added during Phase 0.
