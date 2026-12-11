"""Quick test to verify the fix works on failing cells."""
import sys
sys.path.insert(0, 'C:\\Users\\ihkok\\GitHub\\papers\\hybrid-link-protection')

from src.evaluator import load_topology_with_traffic, build_topology_data, select_cta_hlp, select_hlp_2020
from src.selection import candidate_count_weight
from src.utils import stable_seed

# Test on failing cells
failing_cells = [
    ('abilene', 6), ('abilene', 8),
    ('germany50', 2), ('germany50', 4), ('germany50', 6), ('germany50', 8),
    ('nobel-eu', 4), ('nobel-eu', 6), ('nobel-eu', 8),
]

for topo, budget in failing_cells:
    print(f"\n=== {topo} budget={budget} ===")
    for seed in [42, 43, 44, 45, 46]:
        graph, traffic = load_topology_with_traffic(topo, seed=seed, headroom_factor=1.5, dataset='sndlib')
        topology = build_topology_data(graph, traffic, topo)
        
        hlp_links = select_hlp_2020(topology, budget)
        cta_links = select_cta_hlp(topology, budget)
        
        # Compute availability for both
        from src.evaluator import compute_estimands
        hlp_res = compute_estimands(topology, hlp_links, ['unconditional'])['unconditional']
        cta_res = compute_estimands(topology, cta_links, ['unconditional'])['unconditional']
        
        delta = cta_res.traffic_availability - hlp_res.traffic_availability
        status = "OK" if delta >= -0.001 else "FAIL"
        print(f"  seed={seed}: HLP={hlp_res.traffic_availability:.6f} ({len(hlp_links)} links), CTA={cta_res.traffic_availability:.6f} ({len(cta_links)} links), delta={delta:.6f} {status}")

print("\n=== Test complete ===")