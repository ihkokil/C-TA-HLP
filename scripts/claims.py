"""Machine-readable numeric claims of the manuscript.

A *claim* is a number that appears in the prose of ``submission/C_TA_HLP_Manuscript/bare_jrnl.tex``
and that must be traceable to a cell of the canonical campaign.  Each claim
declares the CSV file it comes from and a small declarative query; the
value is then **recomputed** from the CSV whenever the manuscript is built
or verified, so a number in the prose can never drift away from the
experiment that produced it.

The prose contains the marker ``%%CLAIM:<name>%%``.  ``scripts/resolve_claims.py``
replaces every marker with the recomputed value; ``scripts/verify_canonical_artifacts.py``
re-computes the values and checks that the resolved manuscript is up to date.
"""
from __future__ import annotations

import json
import os
from typing import Any, Dict, List

import numpy as np
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))

CLAIMS_PATH = os.path.join(ROOT, "submission", "C_TA_HLP_Manuscript", "claims.json")
MARKER_TEMPLATE = "%%%%CLAIM:%s%%%%"


def load_claims(path: str = CLAIMS_PATH) -> List[Dict[str, Any]]:
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def _filter(df: pd.DataFrame, where: List[Dict[str, Any]]) -> pd.DataFrame:
    for clause in where:
        for col, cond in clause.items():
            if isinstance(cond, list):
                df = df[df[col].isin(cond)]
            elif isinstance(cond, dict):
                op, val = next(iter(cond.items()))
                if op == "==":
                    df = df[df[col] == val]
                elif op == "!=":
                    df = df[df[col] != val]
                elif op == ">":
                    df = df[df[col] > val]
                elif op == ">=":
                    df = df[df[col] >= val]
                elif op == "<":
                    df = df[df[col] < val]
                elif op == "<=":
                    df = df[df[col] <= val]
                elif op == "between":
                    df = df[(df[col] >= val[0]) & (df[col] <= val[1])]
                elif op == "notna":
                    df = df[df[col].notna()]
                elif op == "isna":
                    df = df[df[col].isna()]
                else:
                    raise ValueError(f"unsupported operator {op!r}")
            else:
                df = df[df[col] == cond]
    return df


def _aggregate(df: pd.DataFrame, column: str, agg: str, query: Dict[str, Any]) -> float:
    if df.empty:
        return float("nan")
    series = pd.to_numeric(df[column], errors="coerce")
    if agg == "mean":
        return float(series.mean())
    if agg == "min":
        return float(series.min())
    if agg == "max":
        return float(series.max())
    if agg == "sum":
        return float(series.sum())
    if agg == "count":
        return float(len(df))
    if agg == "count_nonnull":
        # Number of rows that actually carry a usable value in ``column``.
        # ``count`` counts rows, ``count_nonnull`` counts values -- the
        # difference matters for a derived column such as the optimality
        # ratio, which is ``NaN`` in the rows of a cell that has no MIP
        # counterpart.
        return float(pd.to_numeric(df[column], errors="coerce").notna().sum())
    if agg == "nunique":
        return float(df[column].nunique())
    if agg == "std":
        return float(series.std(ddof=1))
    threshold = query.get("threshold", 0.0)
    if agg == "count_lt":
        return float((series < threshold).sum())
    if agg == "count_gt":
        return float((series > threshold).sum())
    if agg == "count_le":
        return float((series <= threshold).sum())
    if agg == "count_ge":
        return float((series >= threshold).sum())
    if agg == "fraction_gt":
        return float((series > threshold).mean())
    if agg == "fraction_lt":
        return float((series < threshold).mean())
    raise ValueError(f"unsupported aggregate {agg!r}")


def evaluate_claim(claim: Dict[str, Any], cache: Dict[str, pd.DataFrame],
                   results_dir: str) -> float:
    """Recompute the value of a claim from the canonical campaign."""
    csv_rel = claim["csv"]
    if csv_rel not in cache:
        path = os.path.join(results_dir, csv_rel)
        cache[csv_rel] = pd.read_csv(path)
    df = cache[csv_rel]
    query = claim["query"]
    df = _filter(df, query.get("where", []))
    value = _aggregate(df, query["column"], query.get("agg", "mean"), query)
    return float(value) * float(claim.get("scale", 1.0))


def format_value(claim: Dict[str, Any], value: float) -> str:
    fmt = claim.get("format", "{:.4f}")
    if fmt == "raw":
        return str(value)
    if fmt == "pvalue":
        if np.isnan(value):
            return "n/a"
        return "<0.001" if value < 0.001 else f"{value:.3f}"
    return fmt.format(value)


def resolve(
    tex_source: str,
    claims: List[Dict[str, Any]],
    results_dir: str,
) -> Dict[str, Any]:
    """Substitute every ``%%CLAIM:<name>%%`` marker in ``tex_source``."""
    cache: Dict[str, pd.DataFrame] = {}
    values: Dict[str, float] = {}
    out = tex_source
    for claim in claims:
        name = claim["name"]
        value = evaluate_claim(claim, cache, results_dir)
        if np.isnan(value):
            raise ValueError(f"claim {name!r}: the query returned no usable value")
        values[name] = value
        marker = MARKER_TEMPLATE % name
        out = out.replace(marker, format_value(claim, value))
    return {"text": out, "values": values}
