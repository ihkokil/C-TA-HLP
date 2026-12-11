"""Debug candidate differences."""
import sys
sys.path.insert(0, 'C:\\Users\\ihkok\\GitHub\\papers\\hybrid-link-protection')

from src.evaluator import load_topology_with_traffic, build_topology_data, to_selection_candidates, select_hlp_2020
from src.selection import greedy_select, candidate_count_weight, candidate_weight

topo = 'abilene'
budget = 8
seed = 42

graph, traffic = load_topology_with_traffic(topo, seed=seed, headroom_factor=1.5, dataset='sndlib')
topology = build_topology_data(graph, traffic, topo)

candidates = to_selection_candidates(topology)

print(f"Total candidates: {len(candidates)}")
feasible_positive = [c for c in candidates if c.feasible and c.weight > 0.0]
feasible_zero = [c for c in candidates if c.feasible and c.weight <= 0.0]
infeasible = [c for c in candidates if not c.feasible]

print(f"Feasible with weight > 0: {len(feasible_positive)}")
print(f"Feasible with weight <= 0: {len(feasible_zero)}")
print(f"Infeasible: {len(infeasible)}")

# What HLP_2020 selects
hlp_links = select_hlp_2020(topology, budget)
print(f"\nHLP_2020 selects: {hlp_links}")

# What greedy selects
result = greedy_select(
    candidates,
    budget,
    topology.capacities,
    topology.baseline_loads,
    topology.traffic,
    topology.scenario_baselines,
)
print(f"Greedy selects: {result.selected}")

# Check which HLP links are not in greedy
for link in hlp_links:
    if link not in result.selected:
        cand = next((c for c in candidates if c.key_link == link), None)
        if cand:
            print(f"  HLP link {link}: feasible={cand.feasible}, weight={cand.weight:.6f}, count_weight={candidate_count_weight(cand):.6f}")
        else:
            print(f"  HLP link {link}: NOT IN CANDIDATES!")

# Check all candidates with their weights
print("\nAll candidates:")
for c in sorted(candidates, key=lambda x: (-candidate_count_weight(x), x.key_link)):
    print(f"  {c.key_link}: feasible={c.feasible}, weight={c.weight:.6f}, count_weight={candidate_count_weight(c):.6f}")