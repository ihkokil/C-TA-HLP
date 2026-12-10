"""Verify tracked data inputs against their committed SHA-256 manifest."""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MANIFEST = ROOT / "config" / "data_manifest.json"


def tracked_data_paths() -> set[str]:
    output = subprocess.check_output(
        ["git", "ls-files", "-z", "--", "data"], cwd=ROOT
    )
    return {
        path.decode("utf-8").replace("\\", "/")
        for path in output.split(b"\0")
        if path
    }


def verify(manifest_path: Path) -> list[str]:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    entries = manifest["files"]
    expected_paths = {entry["path"] for entry in entries}
    tracked_paths = tracked_data_paths()
    errors = []

    if expected_paths != tracked_paths:
        missing = sorted(tracked_paths - expected_paths)
        stale = sorted(expected_paths - tracked_paths)
        if missing:
            errors.append(f"Unmanifested tracked data paths: {missing}")
        if stale:
            errors.append(f"Manifest paths are not tracked: {stale}")

    for entry in entries:
        path = (ROOT / entry["path"]).resolve()
        try:
            path.relative_to(ROOT)
        except ValueError:
            errors.append(f"Manifest path escapes repository: {entry['path']}")
            continue
        if not path.is_file():
            errors.append(f"Manifest file is missing: {entry['path']}")
            continue
        content = path.read_bytes()
        digest = hashlib.sha256(content).hexdigest()
        if len(content) != entry["bytes"] or digest != entry["sha256"]:
            errors.append(f"Manifest content mismatch: {entry['path']}")
    return errors


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    args = parser.parse_args()
    errors = verify(args.manifest.resolve())
    if errors:
        raise SystemExit("\n".join(errors))
    print(f"Verified tracked data manifest: {args.manifest}")


if __name__ == "__main__":
    main()
