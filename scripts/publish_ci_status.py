"""Publish workflow status and bounded failure logs to the ci-results branch."""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
MAX_PAYLOAD_BYTES = 50 * 1024 * 1024
PUBLISH_JOB_NAME = "publish-ci-results"


def command(args: list[str], *, cwd: Path | None = None, check: bool = True) -> str:
    completed = subprocess.run(
        args, cwd=cwd, check=check, capture_output=True, text=True
    )
    return completed.stdout.strip()


def run_id() -> str:
    return os.environ["GITHUB_RUN_ID"]


def ref_slug() -> str:
    return os.environ["GITHUB_REF_NAME"].replace("/", "__")


def results_repo() -> Path:
    return Path(os.environ["RUNNER_TEMP"]) / "ci-results-repo"


def prepare_results_repo() -> Path:
    path = results_repo()
    if not (path / ".git").exists():
        path.mkdir(parents=True, exist_ok=True)
        command(["git", "init", "--initial-branch=ci-results", str(path)])
        command(
            ["git", "-C", str(path), "remote", "add", "origin",
             f"{os.environ['GITHUB_SERVER_URL']}/{os.environ['GITHUB_REPOSITORY']}.git"]
        )
    command(["gh", "auth", "setup-git"])
    remote = command(
        ["git", "-C", str(path), "ls-remote", "--heads", "origin", "ci-results"],
        check=False,
    )
    if remote:
        command(["git", "-C", str(path), "fetch", "origin", "ci-results"])
        command(["git", "-C", str(path), "checkout", "-B", "ci-results", "FETCH_HEAD"])
    return path


def run_path(repo: Path) -> Path:
    return repo / "runs" / ref_slug() / run_id()


def code_hashes() -> dict[str, object]:
    output = command(
        [sys.executable, str(ROOT / "scripts" / "code_hash.py")], cwd=ROOT
    )
    return json.loads(output)


def environment() -> dict[str, str]:
    return {
        "runner_image": os.environ.get("ImageOS", "unknown"),
        "runner_image_version": os.environ.get("ImageVersion", "unknown"),
        "python": sys.version.split()[0],
        "os": sys.platform,
    }


def initial_status() -> dict[str, object]:
    return {
        "state": "running",
        "workflow": os.environ["GITHUB_WORKFLOW"],
        "run_id": int(run_id()),
        "run_url": (
            f"{os.environ['GITHUB_SERVER_URL']}/{os.environ['GITHUB_REPOSITORY']}"
            f"/actions/runs/{run_id()}"
        ),
        "ref": os.environ["GITHUB_REF"],
        "sha": os.environ["GITHUB_SHA"],
        "started_at": datetime.now(timezone.utc).isoformat(),
        "finished_at": None,
        "jobs": {},
        "failed_steps": [],
        "environment": environment(),
        **code_hashes(),
    }


def save_and_push(repo: Path, paths: list[Path], message: str) -> None:
    repo_paths = [str(path.relative_to(repo)) for path in paths]
    for path in repo_paths:
        command(["git", "-C", str(repo), "add", "--", path])
    command(
        ["git", "-C", str(repo), "-c", "user.name=github-actions[bot]",
         "-c", "user.email=41898282+github-actions[bot]@users.noreply.github.com",
         "commit", "-m", message],
        check=False,
    )
    for attempt in range(3):
        pushed = subprocess.run(
            ["git", "-C", str(repo), "push", "origin", "HEAD:ci-results"],
            capture_output=True, text=True,
        )
        if pushed.returncode == 0:
            return
        command(["git", "-C", str(repo), "fetch", "origin", "ci-results"], check=False)
        rebase = subprocess.run(
            ["git", "-C", str(repo), "rebase", "FETCH_HEAD"],
            capture_output=True, text=True,
        )
        if rebase.returncode != 0:
            raise RuntimeError(
                f"Unable to rebase ci-results after push conflict: {rebase.stderr}"
            )
        if attempt == 2:
            raise RuntimeError(f"Unable to push ci-results: {pushed.stderr}")


def gh_run_details() -> dict[str, object]:
    output = command([
        "gh", "run", "view", run_id(), "--json",
        "conclusion,status,jobs",
    ])
    return json.loads(output)


def wait_for_other_jobs() -> dict[str, object]:
    while True:
        details = gh_run_details()
        jobs = details.get("jobs", [])
        pending = [
            job for job in jobs
            if job.get("name") != PUBLISH_JOB_NAME
            and job.get("status") != "completed"
        ]
        if not pending:
            return details
        time.sleep(20)


def write_job_logs(repo: Path, jobs: list[dict[str, object]]) -> list[dict[str, str]]:
    logs_dir = run_path(repo) / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)
    failed_steps = []
    for job in jobs:
        if job.get("conclusion") not in {"failure", "cancelled", "timed_out"}:
            continue
        job_name = str(job.get("name", "unknown-job"))
        failed_steps.extend(
            {
                "job": job_name,
                "step": str(step.get("name", "unknown-step")),
                "conclusion": str(step.get("conclusion")),
            }
            for step in job.get("steps", [])
            if step.get("conclusion") in {"failure", "cancelled", "timed_out"}
        )
        job_id = str(job.get("databaseId", ""))
        log_content = ""
        if job_id:
            output = subprocess.run(
                ["gh", "run", "view", run_id(), "--job", job_id, "--log"],
                capture_output=True, text=True,
            )
            log_content = output.stdout if output.returncode == 0 else output.stderr
        filename = "".join(
            char.lower() if char.isalnum() else "-"
            for char in job_name
        ).strip("-")
        (logs_dir / f"{filename}.tail.txt").write_text(
            "\n".join(log_content.splitlines()[-300:]) + "\n",
            encoding="utf-8",
        )
    return failed_steps


def checksum_files(directory: Path) -> None:
    entries = []
    for path in sorted(directory.rglob("*")):
        if path.is_file() and path.name != "SHA256SUMS":
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            entries.append(f"{digest}  {path.relative_to(directory).as_posix()}")
    (directory / "SHA256SUMS").write_text("\n".join(entries) + "\n", encoding="utf-8")


def finish_status(repo: Path) -> None:
    status_file = run_path(repo) / "status.json"
    status = json.loads(status_file.read_text(encoding="utf-8"))
    details = wait_for_other_jobs()
    jobs = details.get("jobs", [])
    status["jobs"] = {
        str(job.get("name", "unknown")): str(job.get("conclusion") or job.get("status"))
        for job in jobs
        if job.get("name") != PUBLISH_JOB_NAME
    }
    status["failed_steps"] = write_job_logs(repo, jobs)
    conclusions = {
        str(job.get("conclusion") or job.get("status"))
        for job in jobs
        if job.get("name") != PUBLISH_JOB_NAME
    }
    if conclusions & {"failure", "timed_out"}:
        status["state"] = "failure"
    elif "cancelled" in conclusions:
        status["state"] = "cancelled"
    else:
        status["state"] = "success"
    status["finished_at"] = datetime.now(timezone.utc).isoformat()

    status_file.write_text(
        json.dumps(status, sort_keys=True, indent=2) + "\n", encoding="utf-8"
    )
    run_directory = run_path(repo)
    payload_size = sum(
        path.stat().st_size for path in run_directory.rglob("*") if path.is_file()
    )
    if payload_size > MAX_PAYLOAD_BYTES:
        status["payload_guard"] = (
            f"payload size {payload_size} exceeds {MAX_PAYLOAD_BYTES} bytes"
        )
        status["state"] = "failure"
        status_file.write_text(
            json.dumps(status, sort_keys=True, indent=2) + "\n", encoding="utf-8"
        )

    checksum_files(run_directory)
    index = repo / "index.jsonl"
    index.parent.mkdir(parents=True, exist_ok=True)
    with index.open("a", encoding="utf-8", newline="\n") as stream:
        stream.write(json.dumps(status, sort_keys=True, separators=(",", ":")) + "\n")
    save_and_push(repo, [run_directory, index], f"Record Actions run {run_id()}")


def main() -> None:
    if len(sys.argv) != 2 or sys.argv[1] not in {"start", "end"}:
        raise SystemExit("usage: publish_ci_status.py start|end")
    repo = prepare_results_repo()
    if sys.argv[1] == "start":
        run_directory = run_path(repo)
        run_directory.mkdir(parents=True, exist_ok=True)
        status_file = run_directory / "status.json"
        status_file.write_text(
            json.dumps(initial_status(), sort_keys=True, indent=2) + "\n",
            encoding="utf-8",
        )
        save_and_push(repo, [run_directory], f"Start Actions run {run_id()}")
    else:
        finish_status(repo)


if __name__ == "__main__":
    main()
