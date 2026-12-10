"""Compare generated files with a committed baseline by relative path and bytes."""
from __future__ import annotations

import argparse
import hashlib
from pathlib import Path


def files_with_suffix(directory: Path, suffix: str) -> dict[str, Path]:
    return {
        path.relative_to(directory).as_posix(): path
        for path in directory.rglob(f"*{suffix}")
        if path.is_file()
    }


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expected", type=Path, required=True)
    parser.add_argument("--actual", type=Path, required=True)
    parser.add_argument("--suffix", required=True, choices=(".tex", ".pdf"))
    args = parser.parse_args()
    expected = files_with_suffix(args.expected, args.suffix)
    actual = files_with_suffix(args.actual, args.suffix)
    if set(expected) != set(actual):
        raise SystemExit(
            f"File-set mismatch: missing={sorted(set(expected) - set(actual))}; "
            f"extra={sorted(set(actual) - set(expected))}"
        )

    mismatches = []
    for relative in sorted(expected):
        expected_hash = digest(expected[relative])
        actual_hash = digest(actual[relative])
        if expected_hash != actual_hash:
            mismatches.append((relative, expected_hash, actual_hash))
    if mismatches:
        details = "\n".join(
            f"{path}: expected {expected_hash}, actual {actual_hash}"
            for path, expected_hash, actual_hash in mismatches
        )
        raise SystemExit(f"Generated files differ from committed baseline:\n{details}")
    print(f"Matched {len(actual)} {args.suffix} files byte-for-byte.")


if __name__ == "__main__":
    main()
