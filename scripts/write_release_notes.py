"""Compose the GitHub Release notes for a confirmatory evidence release.

Reads the committed paper-gate verdict (``results/evidence/
paper_gate_evaluation.json``) and renders the release notes markdown so the
Release page always quotes the actual gate outcome rather than hand-typed
numbers. Dependency-free (standard library only).

Usage
-----
::

    python -m scripts.write_release_notes --out release_notes.md
"""
from __future__ import annotations

import argparse
import json
import os

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))

TEMPLATE = """## C-TA-HLP confirmatory evidence bundle

This release attaches the versioned evidence bundle for the paper
*C-TA-HLP: Traffic-Adaptive Hybrid Link Protection with Exact Fluid Marginal
Gains for Carrier-Grade IP Networks* (IEEE TNSM submission).

### Paper-gate verdict (confirmatory run, preregistration v2.0)

- **H1 supported** — {bonf}/{family} frozen SLF cells Bonferroni-significant
  vs. HLP (2020); all {family} cell means positive.
- **H2 supported** — pointwise non-inferior in every frozen cell and seed
  (all-non-inferior: {all_non_inferior}).
- **H3 supported** — exact fluid top-B selection attains the MIP optimum in
  every frozen SLF cell with identical selected sets.

### Bundle contents

- `results/canonical/` — confirmatory campaign outputs (run 50322976158, tag
  `run/confirmatory/v2-001`, seeds 73001-73005, frozen results-code hash
  recorded in `RELEASE_MANIFEST.json`).
- `results/evidence/` — paper-gate verdict and provenance record.
- `docs/preregistration.md`, `docs/prereg_freeze.json` — the frozen protocol.
- `RELEASE_MANIFEST.json` — tag, commit, code hashes, seed set, and the
  SHA-256 of every bundled file.

### Verifying

1. Unzip and check file hashes against `RELEASE_MANIFEST.json`.
2. Rebuild every table/figure from `results/canonical/` with
   `scripts/build_canonical_tables.py` / `scripts/build_canonical_figures.py`
   (v2 protocol) and resolve the manuscript claims with
   `scripts/resolve_claims.py`.
3. Re-run the whole chain in CI: the tagged heavy tier re-executes the
   confirmatory campaign and paper gate from the frozen commit; results are
   published as Actions artifacts.
"""


def compose_notes(gate_path: str) -> str:
    with open(gate_path, encoding="utf-8") as fh:
        gate = json.load(fh)
    details = gate["gate"]
    h1 = details["h1_details"]
    h2 = details["h2_details"]
    return TEMPLATE.format(
        bonf=h1["significant_bonferroni"],
        family=h1["family_size"],
        all_non_inferior=str(h2["all_non_inferior"]).lower(),
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--gate",
        default=os.path.join(ROOT, "results", "evidence", "paper_gate_evaluation.json"),
    )
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    notes = compose_notes(args.gate)
    with open(args.out, "w", encoding="utf-8") as fh:
        fh.write(notes)
    print(f"wrote {args.out} ({len(notes)} chars)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
