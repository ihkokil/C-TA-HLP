"""Reproduce experiment smoke checks or the complete canonical report pipeline."""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
EXPERIMENTS = (
    ("experiments.run_canonical_campaign", "--out"),
    ("experiments.run_mechanism_diagnostics", "--out"),
    ("experiments.run_comprehensive_campaign", "--out"),
    ("experiments.run_statistical_experiments", "--out"),
    ("experiments.run_evaluator_campaign", "--out"),
    ("experiments.run_budget_sweep", "--out"),
    ("experiments.run_compute_time", "--out"),
    ("experiments.run_table_reproduction", "--out"),
    ("experiments.run_demo", "--out"),
)


def run(command: list[str]) -> None:
    env = os.environ.copy()
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    subprocess.run(command, cwd=ROOT, env=env, check=True)


def run_tests() -> None:
    run([sys.executable, "-m", "pytest", "-q", "--no-header", "-p", "no:cacheprovider"])


def run_smoke(output_dir: Path) -> None:
    for module, output_flag in EXPERIMENTS:
        module_output = output_dir / module.rsplit(".", 1)[-1]
        module_output.mkdir(parents=True, exist_ok=True)
        run([
            sys.executable, "-m", module, "--mode", "smoke",
            output_flag, str(module_output),
        ])


def run_all(output_dir: Path) -> None:
    run_tests()
    run_smoke(output_dir / "smoke")

    results_dir = output_dir / "results" / "canonical"
    generated_dir = output_dir / "paper" / "generated"
    figures_dir = output_dir / "paper" / "figures"
    resolved_dir = output_dir / "paper"

    run([
        sys.executable, "-m", "experiments.run_canonical_campaign",
        "--mode", "exploratory", "--out", str(results_dir),
    ])
    run([
        sys.executable, "-m", "scripts.build_canonical_tables",
        "--results-dir", str(results_dir), "--out-dir", str(generated_dir),
    ])
    run([
        sys.executable, "-m", "scripts.build_canonical_figures",
        "--results-dir", str(results_dir), "--out-dir", str(figures_dir),
    ])
    run([
        sys.executable, "-m", "scripts.resolve_claims",
        "--results-dir", str(results_dir),
        "--source", str(ROOT / "archive" / "v0_submission" / "bare_jrnl.tex"),
        "--claims", str(ROOT / "archive" / "v0_submission" / "claims.json"),
        "--output", str(resolved_dir / "bare_jrnl_resolved.tex"),
        "--values-out", str(generated_dir / "claim_values.json"),
    ])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("smoke", "test", "all"))
    parser.add_argument("--out", type=Path, default=Path("reproduction-output"))
    args = parser.parse_args()
    output_dir = args.out if args.out.is_absolute() else ROOT / args.out
    output_dir.mkdir(parents=True, exist_ok=True)

    if args.command == "test":
        run_tests()
    elif args.command == "smoke":
        run_smoke(output_dir)
    else:
        run_all(output_dir)


if __name__ == "__main__":
    main()
