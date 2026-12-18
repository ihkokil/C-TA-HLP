"""Build the versioned evidence bundle attached to GitHub releases.

On ``release/**`` tag pushes the CI workflow attaches one zip to the GitHub
Release so editors and reviewers can verify the paper without rebuilding the
experiments. The bundle packages exactly the committed, tracked evidence:

* ``results/canonical/``  — the confirmatory campaign outputs (single source
  of truth for every number in the paper),
* ``results/evidence/``   — the paper-gate verdict and provenance record,
* ``docs/preregistration.md`` + ``docs/prereg_freeze.json`` — the frozen
  protocol,
* ``RELEASE_MANIFEST.json`` — generated at bundle time: tag, commit, code
  hashes (recomputed with ``scripts/code_hash.py``), seed set, source run
  identity, and the SHA-256 of every bundled file.

The script is dependency-free (standard library only) and deterministic given
its inputs; it never reads or writes anything outside the bundle it produces.

Usage
-----
::

    python -m scripts.build_release_bundle \
        --tag release/v2.0 \
        --zip-out C-TA-HLP-release-v2.0-evidence.zip
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import zipfile
from typing import Dict, List

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.append(ROOT)

from scripts.code_hash import (  # noqa: E402
    REPORTING_PATHS,
    RESULTS_PATHS,
    digest_paths,
    tracked_paths,
)

BUNDLE_DIRS = ("results/canonical", "results/evidence")
BUNDLE_FILES = (
    "docs/preregistration.md",
    "docs/prereg_freeze.json",
)


def _sha256(path: str) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _git(*args: str) -> str:
    return subprocess.check_output(
        ["git", "-C", ROOT, *args], text=True
    ).strip()


def collect_files() -> List[str]:
    """Tracked-path bundle: explicit dirs/files, relative POSIX paths.

    ``tracked_paths()`` returns Git-style (forward-slash) paths, so the
    prefix matching stays forward-slash based; zip arcnames use the same
    relative POSIX paths.
    """
    files: List[str] = []
    tracked = set(tracked_paths())
    for directory in BUNDLE_DIRS:
        prefix = directory + "/"
        for path in sorted(tracked):
            if path.startswith(prefix):
                files.append(path)
    for path in BUNDLE_FILES:
        if path in tracked:
            files.append(path)
        else:
            raise SystemExit(f"required bundle file is not tracked: {path}")
    if not files:
        raise SystemExit("bundle would be empty -- check results/ tracking")
    return files


def build_manifest(tag: str, files: List[str]) -> Dict[str, object]:
    paths = tracked_paths()
    results_paths = [
        p for p in paths
        if any(p == prefix or p.startswith(prefix) for prefix in RESULTS_PATHS)
        or p == "config/data_manifest.json"
    ]
    reporting_paths = [
        p for p in paths
        if any(p == prefix or p.startswith(prefix) for prefix in REPORTING_PATHS)
    ]
    with open(os.path.join(ROOT, "docs", "prereg_freeze.json"), encoding="utf-8") as fh:
        freeze = json.load(fh)
    manifest: Dict[str, object] = {
        "bundle": "C-TA-HLP confirmatory evidence bundle",
        "tag": tag,
        "git_commit": _git("rev-parse", "HEAD"),
        "generated_by": "scripts/build_release_bundle.py",
        "seed_set_id": freeze.get("confirmatory_seed_set_id"),
        "seed_set_seeds": freeze.get("confirmatory_seed_set_seeds"),
        "frozen_results_code_hash": freeze.get("results_code_hash"),
        "frozen_reporting_code_hash": freeze.get("reporting_code_hash"),
        "current_results_code_hash": digest_paths(results_paths),
        "current_reporting_code_hash": digest_paths(reporting_paths),
        "source_evidence": {
            "note": (
                "Committed evidence originates from the confirmatory run "
                "recorded in results/evidence/PROVENANCE.md; the heavy tier "
                "of the tagged run re-verifies it in Actions."
            ),
            "provenance": "results/evidence/PROVENANCE.md",
        },
        "files": {path: _sha256(os.path.join(ROOT, path)) for path in files},
    }
    run_id = os.environ.get("GITHUB_RUN_ID")
    if run_id:
        manifest["source_evidence"]["github_run_id"] = run_id  # type: ignore[index]
        server_url = os.environ.get("GITHUB_SERVER_URL", "https://github.com")
        repository = os.environ.get("GITHUB_REPOSITORY", "")
        if repository:
            manifest["source_evidence"]["github_run_url"] = (  # type: ignore[index]
                f"{server_url}/{repository}/actions/runs/{run_id}"
            )
    return manifest


def build_bundle(zip_out: str, tag: str) -> Dict[str, object]:
    files = collect_files()
    manifest = build_manifest(tag, files)
    os.makedirs(os.path.dirname(os.path.abspath(zip_out)), exist_ok=True)
    with zipfile.ZipFile(zip_out, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for path in files:
            zf.write(os.path.join(ROOT, path), path)
        zf.writestr(
            "RELEASE_MANIFEST.json",
            json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        )
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tag", default=os.environ.get("GITHUB_REF_NAME", "local"),
                        help="release tag recorded in the manifest")
    parser.add_argument("--zip-out", required=True, help="output zip path")
    args = parser.parse_args()
    manifest = build_bundle(args.zip_out, args.tag)
    print(json.dumps({
        "zip": os.path.abspath(args.zip_out),
        "zip_sha256": _sha256(args.zip_out),
        "files": len(manifest["files"]),  # type: ignore[arg-type]
        "tag": manifest["tag"],
        "git_commit": manifest["git_commit"],
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
