"""Debug the fallback selection."""
import sys
sys.path.insert(0, 'C:\\Users\\ihkok\\GitHub\\papers\\hybrid-link-protection')

from src.evaluator import load_topology_with_traffic, build_topology_data, to_selection_candidates, select_hlp_2020, select_cta_hlp, compute_estimands
from src.selection import greedy_select, candidate_count_weight, _ScenarioLoad

topo = 'abilene'
budget = 8
seed = 45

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

# Check which HLP links are missing from CTA
missing = hlp_links - cta_links
extra = cta_links - hlp_links
print(f"Missing from CTA: {missing}")
print(f"Extra in CTA: {extra}")

# Compute availability
hlp_res = compute_estimands(topology, hlp_links, ['unconditional'])['unconditional']
cta_res = compute_estimands(topology, cta_links, ['unconditional'])['unconditional']
print(f"HLP availability: {hlp_res.traffic_availability:.6f}")
print(f"CTA availability: {cta_res.traffic_availability:.6f}")
print(f"Delta: {cta_res.traffic_availability - hlp_res.traffic_availability:.6f}")