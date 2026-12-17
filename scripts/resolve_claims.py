"""Resolve the ``%%CLAIM:<name>%%`` markers of the manuscript.

The canonical manuscript ``submission/C_TA_HLP_Manuscript/bare_jrnl.tex`` contains no hand-typed
result numbers.  Every number that comes from an experiment is written as
a marker ``%%CLAIM:<name>%%`` and is declared in ``submission/C_TA_HLP_Manuscript/claims.json``
together with the query that produces it from the canonical campaign.  This
script evaluates those queries against ``results/canonical/`` and writes the
resolved manuscript, which is what is compiled into the PDF.

The resolved copy is a build artefact: it is regenerated from
``bare_jrnl.tex`` + ``claims.json`` + the canonical CSV files and is
verified by ``scripts/verify_canonical_artifacts.py``.

Usage
-----
::

    python scripts/resolve_claims.py \
        --results-dir results/canonical \
        --source submission/C_TA_HLP_Manuscript/bare_jrnl.tex \
        --output submission/C_TA_HLP_Manuscript/bare_jrnl_resolved.tex
"""
from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from claims import load_claims, resolve  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results-dir", default=os.path.join(ROOT, "results", "canonical"))
    parser.add_argument("--source", default=os.path.join(ROOT, "submission", "C_TA_HLP_Manuscript", "bare_jrnl.tex"))
    parser.add_argument("--claims", default=os.path.join(ROOT, "submission", "C_TA_HLP_Manuscript", "claims.json"))
    parser.add_argument("--output", default=os.path.join(ROOT, "submission", "C_TA_HLP_Manuscript", "bare_jrnl_resolved.tex"))
    parser.add_argument("--values-out",
                        default=os.path.join(ROOT, "submission", "C_TA_HLP_Manuscript", "generated", "claim_values.json"))
    args = parser.parse_args()

    claims = load_claims(args.claims)
    if not claims:
        print("ERROR: submission/C_TA_HLP_Manuscript/claims.json is empty or missing")
        return 2
    with open(args.source, encoding="utf-8") as fh:
        source = fh.read()

    result = resolve(source, claims, args.results_dir)
    text = result["text"]

    if "%%CLAIM:" in text:
        missing = sorted(set(
            part.split("%%")[0]
            for part in text.split("%%CLAIM:")[1:]
        ))
        print(f"ERROR: unresolved claim markers remain: {missing}")
        return 1

    os.makedirs(os.path.dirname(args.output), exist_ok=True)
    with open(args.output, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
    print(f"wrote {args.output} ({len(result['values'])} claims resolved)")

    os.makedirs(os.path.dirname(args.values_out), exist_ok=True)
    with open(args.values_out, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(result["values"], fh, indent=2, sort_keys=True)
    print(f"wrote {args.values_out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
