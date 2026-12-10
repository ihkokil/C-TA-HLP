"""Validate claim declarations, source markers, computed values, and legacy exception."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.claims import evaluate_claim, format_value, load_claims  # noqa: E402


DEFAULT_SOURCE = ROOT / "archive" / "v0_submission" / "bare_jrnl.tex"
DEFAULT_CLAIMS = ROOT / "archive" / "v0_submission" / "claims.json"
DEFAULT_ALLOWLIST = ROOT / "config" / "legacy_numeric_allowlist.json"
MARKER_PATTERN = re.compile(r"%%CLAIM:([A-Za-z0-9_.-]+)%%")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--claims", type=Path, default=DEFAULT_CLAIMS)
    parser.add_argument("--results-dir", type=Path, default=ROOT / "results" / "canonical")
    parser.add_argument("--resolved", type=Path, required=True)
    parser.add_argument("--allowlist", type=Path, default=DEFAULT_ALLOWLIST)
    args = parser.parse_args()

    source_path = args.source.resolve()
    source = source_path.read_text(encoding="utf-8")
    claims = load_claims(str(args.claims.resolve()))
    if not claims:
        raise SystemExit("Claim registry is empty or missing.")

    names = [str(claim["name"]) for claim in claims]
    if len(names) != len(set(names)):
        raise SystemExit("Claim registry contains duplicate names.")
    markers = set(MARKER_PATTERN.findall(source))
    declared = set(names)
    if markers != declared:
        raise SystemExit(
            f"Claim marker mismatch: undeclared={sorted(markers - declared)}, "
            f"unused={sorted(declared - markers)}"
        )

    resolved = args.resolved.resolve().read_text(encoding="utf-8")
    cache = {}
    for claim in claims:
        value = evaluate_claim(claim, cache, str(args.results_dir.resolve()))
        if value != value:
            raise SystemExit(f"Claim {claim['name']!r} evaluates to NaN.")
        rendered = format_value(claim, value)
        if rendered not in resolved:
            raise SystemExit(
                f"Resolved manuscript does not contain claim {claim['name']!r} "
                f"as {rendered!r}."
            )

    allowlist = json.loads(args.allowlist.read_text(encoding="utf-8"))
    source_relative = source_path.relative_to(ROOT).as_posix()
    digest = hashlib.sha256(source_path.read_bytes()).hexdigest()
    if source_relative != allowlist["path"] or digest != allowlist["sha256"]:
        raise SystemExit(
            "The historical numeric-literal exception does not match this source; "
            "new manuscript sources require the strict numeric-claim gate."
        )

    print(
        f"Validated {len(claims)} registered claims; legacy literal exception "
        f"is bound to {source_relative} ({digest})."
    )


if __name__ == "__main__":
    main()
