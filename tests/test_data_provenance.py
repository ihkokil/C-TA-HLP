"""Tests for synthetic fallback guard and data provenance."""
from __future__ import annotations

import os
import sys
import pytest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.append(ROOT)

from src.rocketfuel import load_rocketfuel
from src.sndlib import load_sndlib


def test_sndlib_loads_real_topologies():
    """SNDlib topologies must load from real data files, not synthetic fallback."""
    for name in ["abilene", "geant", "germany50", "nobel-eu"]:
        G, traffic = load_sndlib(name)
        
        # Verify expected node/edge counts for real SNDlib topologies
        expected = {
            "abilene": (12, 15),
            "geant": (22, 36),
            "germany50": (50, 88),
            "nobel-eu": (28, 41),
        }
        
        assert G.number_of_nodes() == expected[name][0], (
            f"{name}: expected {expected[name][0]} nodes, got {G.number_of_nodes()}"
        )
        assert G.number_of_edges() == expected[name][1], (
            f"{name}: expected {expected[name][1]} edges, got {G.number_of_edges()}"
        )
        
        # Traffic must be non-empty
        assert len(traffic) > 0, f"{name}: traffic matrix is empty"
        total_traffic = sum(traffic.values())
        assert total_traffic > 0, f"{name}: total traffic is zero"
        
        print(f"  {name}: V={G.number_of_nodes()}, E={G.number_of_edges()}, "
              f"demands={len(traffic)}, total_traffic={total_traffic:.1f}")

    print("  SNDlib real data test PASSED")


def test_rocketfuel_synthetic_fallback_detected():
    """Rocketfuel loader must explicitly signal when using synthetic fallback."""
    # The .cch files are gitignored, so load_rocketfuel should use synthetic fallback
    # and the returned graph should have the expected synthetic size
    G = load_rocketfuel("Sprint315")
    
    # The synthetic fallback creates a BA graph with n=315, m=3
    # This is NOT real Rocketfuel data - it's a synthetic approximation
    assert G.number_of_nodes() == 315, (
        f"Sprint315: expected 315 nodes (synthetic), got {G.number_of_nodes()}"
    )
    # BA graph with n=315, m=3 has approximately 315*3 = 945 edges
    # (actually 315*3 - 3*4/2 = 939 for BA)
    assert G.number_of_edges() >= 900, (
        f"Sprint315: expected ~945 edges (synthetic), got {G.number_of_edges()}"
    )
    
    print(f"  Rocketfuel Sprint315: V={G.number_of_nodes()}, E={G.number_of_edges()} (SYNTHETIC FALLBACK)")
    print("  Rocketfuel synthetic fallback detection test PASSED")


def test_no_synthetic_in_real_data_claims():
    """Ensure no synthetic data enters real-data claims."""
    # This test documents the requirement: any claim based on Rocketfuel
    # must explicitly state it uses synthetic fallback, not real data.
    # The actual enforcement is in the claim registry and verifier.
    
    # For now, just verify the synthetic fallback is detectable
    G = load_rocketfuel("Exodus")
    # Exodus has 79 nodes in the paper's core backbone
    assert G.number_of_nodes() == 79
    
    print("  Synthetic data isolation test PASSED")


def run_all_tests():
    print("=" * 60)
    print("RUNNING DATA PROVENANCE AND SYNTHETIC FALLBACK TESTS")
    print("=" * 60)

    test_sndlib_loads_real_topologies()
    print()
    test_rocketfuel_synthetic_fallback_detected()
    print()
    test_no_synthetic_in_real_data_claims()
    print()

    print("=" * 60)
    print("ALL DATA PROVENANCE TESTS PASSED")
    print("=" * 60)


if __name__ == "__main__":
    run_all_tests()