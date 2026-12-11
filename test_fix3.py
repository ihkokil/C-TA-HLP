"""Debug the fallback logic."""
import sys
sys.path.insert(0, 'C:\\Users\\ihkok\\GitHub\\papers\\hybrid-link-protection')

from src.evaluator import load_topology_with_traffic, build_topology_data, to_selection_candidates
from src.selection import greedy_select, candidate_count_weight, _ScenarioLoad

topo = 'abilene'
budget = 8
seed = 42

graph, traffic = load_topology_with_traffic(topo, seed=seed, headroom_factor=1.5, dataset='sndlib')
topology = build_topology_data(graph, traffic, topo)

candidates = to_selection_candidates(topology)
result = greedy_select(
    candidates,
    budget,
    topology.capacities,
    topology.baseline_loads,
    topology.traffic,
    topology.scenario_baselines,
)

print(f"Greedy selected: {len(result.selected)} links (budget={budget})")
print(f"Selected: {result.selected}")

selected = set(result.selected)

# Fallback logic
if len(selected) < budget:
    print(f"Fallback triggered: {len(selected)} < {budget}")
    loads = _ScenarioLoad(topology.capacities, topology.baseline_loads, topology.scenario_baselines)
    for cand in candidates:
        if cand.key_link in selected:
            for variant in cand.variants:
                loads.add(variant)
    
    remaining = [c for c in candidates if c.key_link not in selected and c.feasible and c.weight > 0.0]
    remaining.sort(key=lambda c: (-candidate_count_weight(c), c.key_link))
    
    print(f"Remaining candidates: {len(remaining)}")
    for candidate in remaining:
        if len(selected) >= budget:
            break
        violates = loads.violates(candidate.variants)
        print(f"  Candidate {candidate.key_link}: weight={candidate.weight:.4f}, count_weight={candidate_count_weight(candidate):.4f}, violates={violates}")
        if not violates:
            selected.add(candidate.key_link)
            for variant in candidate.variants:
                loads.add(variant)
            print(f"    -> ADDED")
    
    print(f"Final selected: {len(selected)} links")
    print(f"Selected: {selected}")
else:
    print("No fallback needed")