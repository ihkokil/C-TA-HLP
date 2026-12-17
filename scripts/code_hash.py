"""Compute stable code and reporting hashes from tracked Git blobs."""
from __future__ import annotations

import hashlib
import json
import subprocess
from typing import Iterable


RESULTS_PATHS = (
    "src/",
    "experiments/",
    "config/",
    "requirements.lock",
    "scripts/reproduce.py",
)

REPORTING_PATHS = (
    "scripts/build_canonical_tables.py",
    "scripts/build_canonical_figures.py",
    "scripts/claims.py",
    "scripts/resolve_claims.py",
    "scripts/verify_canonical_artifacts.py",
    "scripts/evaluate_paper_gate.py",
    "scripts/reproduce.py",
    "scripts/compare_ci_artifacts.py",
    "scripts/validate_claim_registry.py",
    "scripts/__init__.py",
    "archive/v0_submission/",
)


def tracked_paths() -> list[str]:
    output = subprocess.check_output(
        ["git", "ls-files", "-z"], text=False
    )
    return sorted(path.decode("utf-8") for path in output.split(b"\0") if path)


def matches(path: str, prefixes: Iterable[str]) -> bool:
    return any(path == prefix or path.startswith(prefix) for prefix in prefixes)


def digest_paths(paths: list[str]) -> str:
    digest = hashlib.sha256()
    for path in paths:
        blob = subprocess.check_output(["git", "hash-object", "--", path], text=True).strip()
        digest.update(path.encode("utf-8"))
        digest.update(b"\0")
        digest.update(blob.encode("ascii"))
        digest.update(b"\n")
    return digest.hexdigest()


def main() -> None:
    paths = tracked_paths()
    results_paths = [
        path for path in paths
        if matches(path, RESULTS_PATHS)
        or path == "config/data_manifest.json"
    ]
    reporting_paths = [path for path in paths if matches(path, REPORTING_PATHS)]
    if not results_paths:
        raise SystemExit("No tracked results-code paths found.")
    if not reporting_paths:
        raise SystemExit("No tracked reporting-code paths found.")

    result = {
        "results_code_hash": digest_paths(results_paths),
        "results_code_files": results_paths,
        "reporting_code_hash": digest_paths(reporting_paths),
        "reporting_code_files": reporting_paths,
    }
    print(json.dumps(result, sort_keys=True, separators=(",", ":")))


if __name__ == "__main__":
    main()
