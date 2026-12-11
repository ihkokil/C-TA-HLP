"""Debug seed 42 failure."""
import sys
sys.path.insert(0, 'C:\\Users\\ihkok\\GitHub\\papers\\hybrid-link-protection')

from src.evaluator import load_topology_with_traffic, build_topology_data, to_selection_candidates, select_hlp_2020, select_cta_hlp, compute_estimands
from src.selection import greedy_select, _ScenarioLoad

topo = 'abilene'
budget = 8
seed = 42

graph, traffic = load_topology_with_traffic(topo, seed=seed, headroom_factor=1.5, dataset='sndlib')
topology = build_topology_data(graph, traffic, topo)

candidates = to_selection_candidates(topology)

# What HLP_2020 selects
hlp_links = select_hlp_2020(topology, budget)
print(f"HLP_2020 selects: {sorted(hlp_links)}")

# What greedy selects
result = greedy_select(
    candidates,
    budget,
    topology.capacities,
    topology.baseline_loads,
    topology.traffic,
    topology.scenario_baselines,
)
print(f"Greedy selects: {sorted(result.selected)}")

# What CTA selects with fallback
cta_links = select_cta_hlp(topology, budget)
print(f"CTA selects: {sorted(cta_links)}")

# Compute availability for each
hlp_res = compute_estimands(topology, hlp_links, ['unconditional'])['unconditional']
cta_res = compute_estimands(topology, cta_links, ['unconditional'])['unconditional']
greedy_res = compute_estimands(topology, result.selected, ['unconditional'])['unconditional']

print(f"HLP availability: {hlp_res.traffic_availability:.6f}")
print(f"Greedy availability: {greedy_res.traffic_availability:.6f}")
print(f"CTA availability: {cta_res.traffic_availability:.6f}")
print(f"Delta (CTA-HLP): {cta_res.traffic_availability - hlp_res.traffic_availability:.6f}")

# Check which HLP links are in CTA
print(f"HLP links in CTA: {hlp_links & cta_links}")
print(f"HLP links NOT in CTA: {hlp_links - cta_links}")
print(f"CTA links NOT in HLP: {cta_links - hlp_links}")