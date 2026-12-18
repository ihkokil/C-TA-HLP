# Evidence provenance — confirmatory-v2

This directory records the provenance of the confirmatory evidence committed
under `results/canonical/`. It is part of the release bundle produced by the
`create-release` job on `release/**` tags.

## Source run

| Field | Value |
|---|---|
| Workflow run | https://github.com/ihkokil/C-TA-HLP/actions/runs/50322976158 |
| Trigger | annotated tag `run/confirmatory/v2-001` |
| Git commit | `7d68de5466666622fc141cc3374de665020f91f7` |
| Results code hash | `a6a1edc110625977b37d14bec51c066750c4e31c3afbeed6337d6beec7e9180e` |
| Reporting code hash | `ccfcc4102445dfbc62e42bd922ba81a9fd07fb3c50b2c3960b7a80dd6b943727` |
| Seed set | `confirmatory-v2` = 73001, 73002, 73003, 73004, 73005 (fresh, untouched at freeze) |
| CRN seed | 12345 |
| Environment | Ubuntu (GitHub-hosted), Python 3.14.10, numpy 2.5.5, pandas 3.1.2, scipy 1.18.1 |
| Campaign elapsed | 1144.9 s |
| Protocol | preregistration v2.0 (`docs/preregistration.md`, `docs/prereg_freeze.json`) |

The results-code and reporting-code hashes match the frozen values recorded in
`docs/prereg_freeze.json` exactly. The campaign metadata embedded in
`results/canonical/environment_metadata.json` records the same hashes.

## Files

- `results/canonical/` — the complete output of the canonical campaign job of
  run 50322976158 (raw results, canonical summary, statistical comparisons,
  traffic-uncertainty statistics, headroom sweep, coupling stress test,
  mechanism diagnostics, topology facts, environment metadata). Copied
  byte-for-byte from the run artifact `canonical-results-50322976158`; no
  file was hand-edited.
- `results/evidence/paper_gate_evaluation.json` — the paper-gate verdict of
  the same run (artifact `paper-gate-50322976158`), copied byte-for-byte.
  Outcome: H1 supported, H2 supported, H3 supported, `letter_justified: true`.

The remaining run artifacts (statistical campaign, dedicated headroom sweep,
stress/mechanism reruns, fast-tier logs) are duplicate or operational views
of the same frozen evidence and remain available as Actions artifacts of run
50322976158 (30-day retention); they are not duplicated in the repository.

## Prior evidence (negative history)

The v1 capacity-aware protocol results that previously occupied
`results/canonical/` are preserved in the Git history (commit `7d68de5` and
earlier) and in `archive/`. They are exploratory/negative-history evidence
only and must not be promoted to confirmatory status (see
`docs/preregistration.md` §0 and `docs/CHANGELOG.md`).
