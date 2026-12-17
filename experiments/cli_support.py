"""Shared execution-mode and cell-selection helpers for experiment CLIs."""
from __future__ import annotations

import argparse
import os
from typing import Iterable


def require_ci_execution(module_name: str) -> None:
    """Refuse to run experiment code outside GitHub Actions.

    All evidence-producing runs must happen in CI so that the editor,
    reviewer, and any verifier can reproduce them from the same locked
    environment and inspect the uploaded artifacts.  Set
    ``HLP_ALLOW_LOCAL_RUN=1`` only for deliberate local development of the
    experiment code itself; such runs are not citable evidence.
    """
    if os.environ.get("GITHUB_ACTIONS") == "true":
        return
    if os.environ.get("HLP_ALLOW_LOCAL_RUN") == "1":
        return
    raise SystemExit(
        f"{module_name} must be run through the GitHub Actions workflow "
        "('C-TA-HLP Reproducibility'). Push a revision/** branch for the fast "
        "tier, or a run/** / release/** tag (or Actions -> Run workflow with "
        "tier=heavy) for the confirmatory campaign. Local execution is only "
        "allowed for development with HLP_ALLOW_LOCAL_RUN=1 and is not "
        " citable evidence."
    )


def add_execution_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--mode",
        choices=("exploratory", "smoke"),
        default="exploratory",
        help="Exploratory run or a reduced deterministic CI smoke run.",
    )
    parser.add_argument(
        "--shard",
        metavar="INDEX/COUNT",
        help="Select a stable 1-based shard, for example 2/8.",
    )
    parser.add_argument(
        "--cell-selector",
        help="Filter cells using comma-separated key=value pairs.",
    )


def parse_cell_selector(value: str | None) -> dict[str, str]:
    if value is None:
        return {}
    selector: dict[str, str] = {}
    for pair in value.split(","):
        key, separator, item = pair.partition("=")
        key = key.strip()
        item = item.strip()
        if not separator or not key or not item or key in selector:
            raise ValueError(
                "Cell selectors must be unique, non-empty key=value pairs."
            )
        selector[key] = item
    return selector


def select_cells(
    cells: Iterable[dict[str, object]],
    selector: str | None = None,
    shard: str | None = None,
) -> list[dict[str, object]]:
    selected = list(cells)
    filters = parse_cell_selector(selector)
    unknown_keys = set(filters) - (
        set().union(*(cell.keys() for cell in selected)) if selected else set()
    )
    if unknown_keys:
        raise ValueError(f"Unknown cell selector keys: {sorted(unknown_keys)}")
    selected = [
        cell for cell in selected
        if all(str(cell[key]) == value for key, value in filters.items())
    ]

    if shard is not None:
        index_text, separator, count_text = shard.partition("/")
        if not separator or not index_text.isdigit() or not count_text.isdigit():
            raise ValueError("Shard must use the INDEX/COUNT format.")
        index = int(index_text)
        count = int(count_text)
        if count < 1 or index < 1 or index > count:
            raise ValueError("Shard index must be between 1 and the shard count.")
        selected = [
            cell for position, cell in enumerate(selected)
            if position % count == index - 1
        ]

    if not selected:
        raise ValueError("Cell selection produced no experiment cells.")
    return selected


def select_topologies(
    topologies: Iterable[str],
    selector: str | None = None,
    shard: str | None = None,
) -> list[str]:
    cells = [{"topology": topology} for topology in topologies]
    return [
        str(cell["topology"])
        for cell in select_cells(cells, selector=selector, shard=shard)
    ]
