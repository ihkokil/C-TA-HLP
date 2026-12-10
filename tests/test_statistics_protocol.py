"""Tests for statistical protocol and multiplicity correction."""
from __future__ import annotations

import os
import sys
import numpy as np
import pytest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.append(ROOT)

from experiments.run_canonical_campaign import bonferroni_adjust, holm_adjust, bh_adjust


def test_bonferroni_adjust():
    """Bonferroni adjustment must be conservative."""
    p_values = [0.01, 0.02, 0.03, 0.04, 0.05]
    adjusted = bonferroni_adjust(p_values)
    
    # Bonferroni: p_adj = min(1, m * p)
    m = len(p_values)
    expected = [min(1.0, m * p) for p in p_values]
    
    for a, e in zip(adjusted, expected):
        assert abs(a - e) < 1e-10, f"Bonferroni: {a} != {e}"
    
    # Adjusted must be >= original
    for a, p in zip(adjusted, p_values):
        assert a >= p - 1e-10, f"Adjusted {a} < original {p}"
    
    print("  Bonferroni adjustment test PASSED")


def test_holm_adjust():
    """Holm-Bonferroni step-down adjustment."""
    p_values = [0.01, 0.02, 0.03, 0.04, 0.05]
    adjusted = holm_adjust(p_values)
    
    # Holm is step-down: sort p-values, adjust with decreasing multipliers
    # For sorted p: p_(1) <= p_(2) <= ... <= p_(m)
    # adjusted_(i) = max_{j<=i} (m - j + 1) * p_(j)
    sorted_p = sorted(p_values)
    m = len(p_values)
    running = 0.0
    expected_sorted = []
    for i, p in enumerate(sorted_p):
        running = max(running, (m - i) * p)
        expected_sorted.append(min(1.0, running))
    
    # Map back to original order
    order = np.argsort(p_values)
    expected = np.zeros(m)
    for rank, idx in enumerate(order):
        expected[idx] = expected_sorted[rank]
    
    for a, e in zip(adjusted, expected):
        assert abs(a - e) < 1e-10, f"Holm: {a} != {e}"
    
    # Adjusted must be >= original
    for a, p in zip(adjusted, p_values):
        assert a >= p - 1e-10, f"Adjusted {a} < original {p}"
    
    print("  Holm adjustment test PASSED")


def test_bh_adjust():
    """Benjamini-Hochberg FDR adjustment."""
    p_values = [0.01, 0.02, 0.03, 0.04, 0.05]
    adjusted = bh_adjust(p_values)
    
    # BH: sort p-values, then for i from m down to 1:
    # adjusted_(i) = min(adjusted_(i+1), m * p_(i) / i)
    sorted_p = sorted(p_values)
    m = len(p_values)
    running = 1.0
    expected_sorted = []
    for i in range(m - 1, -1, -1):
        running = min(running, m * sorted_p[i] / (i + 1))
        expected_sorted.insert(0, min(1.0, running))
    
    # Map back to original order
    order = np.argsort(p_values)
    expected = np.zeros(m)
    for rank, idx in enumerate(order):
        expected[idx] = expected_sorted[rank]
    
    for a, e in zip(adjusted, expected):
        assert abs(a - e) < 1e-10, f"BH: {a} != {e}"
    
    # Adjusted must be >= original
    for a, p in zip(adjusted, p_values):
        assert a >= p - 1e-10, f"Adjusted {a} < original {p}"
    
    print("  BH adjustment test PASSED")


def test_nan_handling():
    """NaN p-values must be preserved and excluded from ranking."""
    p_values = [0.01, np.nan, 0.03, np.nan, 0.05]
    
    bonf = bonferroni_adjust(p_values)
    holm = holm_adjust(p_values)
    bh = bh_adjust(p_values)
    
    # NaN positions must remain NaN
    for i, p in enumerate(p_values):
        if np.isnan(p):
            assert np.isnan(bonf[i]), f"Bonferroni: NaN at {i} became {bonf[i]}"
            assert np.isnan(holm[i]), f"Holm: NaN at {i} became {holm[i]}"
            assert np.isnan(bh[i]), f"BH: NaN at {i} became {bh[i]}"
        else:
            assert not np.isnan(bonf[i]), f"Bonferroni: valid at {i} became NaN"
            assert not np.isnan(holm[i]), f"Holm: valid at {i} became NaN"
            assert not np.isnan(bh[i]), f"BH: valid at {i} became NaN"
    
    print("  NaN handling test PASSED")


def test_monotonicity():
    """Adjusted p-values must be monotonic in original p-values."""
    p_values = [0.001, 0.01, 0.05, 0.1, 0.2, 0.5]
    
    for adjust_fn in [bonferroni_adjust, holm_adjust, bh_adjust]:
        adjusted = adjust_fn(p_values)
        # Adjusted p-values should be non-decreasing with original p-values
        for i in range(1, len(adjusted)):
            if not np.isnan(adjusted[i]) and not np.isnan(adjusted[i-1]):
                assert adjusted[i] >= adjusted[i-1] - 1e-10, (
                    f"{adjust_fn.__name__}: not monotonic at {i}"
                )
    
    print("  Monotonicity test PASSED")


def run_all_tests():
    print("=" * 60)
    print("RUNNING STATISTICAL PROTOCOL TESTS")
    print("=" * 60)

    test_bonferroni_adjust()
    print()
    test_holm_adjust()
    print()
    test_bh_adjust()
    print()
    test_nan_handling()
    print()
    test_monotonicity()
    print()

    print("=" * 60)
    print("ALL STATISTICAL PROTOCOL TESTS PASSED")
    print("=" * 60)


if __name__ == "__main__":
    run_all_tests()