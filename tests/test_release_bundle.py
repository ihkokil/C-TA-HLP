"""Tests for the GitHub release evidence bundle builder."""
from __future__ import annotations

import hashlib
import json
import os
import sys
import tempfile
import zipfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.append(ROOT)

from scripts.build_release_bundle import build_bundle, collect_files


def _sha256(path: str) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def test_bundle_file_selection():
    """The bundle must contain the canonical results and evidence, and nothing else."""
    files = collect_files()
    assert any(f.startswith("results/canonical/") for f in files)
    assert "results/canonical/raw_results.csv" in files
    assert "results/canonical/environment_metadata.json" in files
    assert "results/evidence/paper_gate_evaluation.json" in files
    assert "results/evidence/PROVENANCE.md" in files
    assert "docs/preregistration.md" in files
    assert "docs/prereg_freeze.json" in files
    # Scratch and generated directories must never leak into the bundle.
    assert not any(f.startswith("ci-run-results/") for f in files)
    assert not any(f.startswith("submission/") for f in files)
    assert not any(f.startswith("archive/") for f in files)


def test_bundle_zip_and_manifest():
    """The zip is valid, complete, and its manifest hashes match the content."""
    with tempfile.TemporaryDirectory() as tmp:
        zip_path = os.path.join(tmp, "bundle.zip")
        manifest = build_bundle(zip_path, "release/test")
        assert os.path.exists(zip_path)
        with zipfile.ZipFile(zip_path) as zf:
            names = set(zf.namelist())
            assert "RELEASE_MANIFEST.json" in names
            for required in (
                "results/canonical/raw_results.csv",
                "results/evidence/paper_gate_evaluation.json",
                "docs/preregistration.md",
                "docs/prereg_freeze.json",
            ):
                assert required in names, f"missing from bundle: {required}"
            manifest_json = json.loads(zf.read("RELEASE_MANIFEST.json"))
            assert manifest_json["tag"] == "release/test"
            # Every listed file hash must match the zip content byte-for-byte.
            assert set(manifest_json["files"]) == names - {"RELEASE_MANIFEST.json"}
            for rel, expected in manifest_json["files"].items():
                assert _sha256_bytes(zf.read(rel)) == expected, rel
        # Manifest code hashes must equal the freeze record (nothing in the
        # results/reporting hash paths may drift for the confirmatory freeze).
        with open(os.path.join(ROOT, "docs", "prereg_freeze.json"), encoding="utf-8") as fh:
            freeze = json.load(fh)
        assert manifest["frozen_results_code_hash"] == freeze["results_code_hash"]
        assert manifest["frozen_reporting_code_hash"] == freeze["reporting_code_hash"]


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def test_release_notes_quote_gate_verdict():
    """The release notes must quote the committed gate verdict, not literals."""
    from scripts.write_release_notes import compose_notes

    gate_path = os.path.join(ROOT, "results", "evidence", "paper_gate_evaluation.json")
    notes = compose_notes(gate_path)
    with open(gate_path, encoding="utf-8") as fh:
        gate = json.load(fh)["gate"]
    h1 = gate["h1_details"]
    assert f"{h1['significant_bonferroni']}/{h1['family_size']} frozen SLF cells" in notes
    assert "all-non-inferior: true" in notes
    assert "H1 supported" in notes and "H2 supported" in notes and "H3 supported" in notes
