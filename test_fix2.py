"""Quick test to verify the fix works on failing cells - optimized."""
import sys
sys.path.insert(0, 'C:\\Users\\ihkok\\GitHub\\papers\\hybrid-link-protection')

from src.evaluator import load_topology_with_traffic, build_topology_data, select_cta_hlp, select_hlp_2020, compute_estimands
from src.utils import stable_seed

# Test on just one failing cell first
topo = 'abilene'
budget = 8

print(f"=== {topo} budget={budget} ===")
for seed in [42, 43, 44, 45, 46]:
    graph, traffic = load_topology_with_traffic(topo, seed=seed, headroom_factor=1.5, dataset='sndlib')
    topology = build_topology_data(graph, traffic, topo)
    
    hlp_links = select_hlp_2020(topology, budget)
    cta_links = select_cta_hlp(topology, budget)
    
    hlp_res = compute_estimands(topology, hlp_links, ['unconditional'])['unconditional']
    cta_res = compute_estimands(topology, cta_links, ['unconditional'])['unconditional']
    
    delta = cta_res.traffic_availability - hlp_res.traffic_availability
    status = "OK" if delta >= -0.001 else "FAIL"
    print(f"  seed={seed}: HLP={hlp_res.traffic_availability:.6f} ({len(hlp_links)} links), CTA={cta_res.traffic_availability:.6f} ({len(cta_links)} links), delta={delta:.6f} {status}")

print("\n=== Test complete ===")