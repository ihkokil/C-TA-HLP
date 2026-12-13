import sys
sys.path.insert(0, '.')
from src.evaluator import load_topology_with_traffic, build_topology_data, to_selection_candidates, select_hlp_2020
from src.selection import lrg_select, greedy_select

graph, traffic = load_topology_with_traffic('germany50', seed=42, headroom_factor=1.5, dataset='sndlib')
topo = build_topology_data(graph, traffic, 'germany50')
candidates = to_selection_candidates(topo)

# Run LRG
lrg_result = lrg_select(candidates, 8, topo.capacities, topo.baseline_loads, traffic, topo.scenario_baselines, max_iterations=50)
print('LRG selected links:', lrg_result.selected)
print('LRG objective (primal):', lrg_result.objective)
print('LRG best_iteration:', lrg_result.best_iteration)

# Run HLP_2020
hlp_links = select_hlp_2020(topo, 8)
print('HLP_2020 selected links:', hlp_links)

# Evaluate both with simulator
from src.evaluator import compute_estimands
lrg_avail = compute_estimands(topo, lrg_result.selected, ['unconditional'])['unconditional'].traffic_availability
hlp_avail = compute_estimands(topo, hlp_links, ['unconditional'])['unconditional'].traffic_availability
print('LRG availability:', lrg_avail)
print('HLP_2020 availability:', hlp_avail)

# Check feasibility of LRG selection
from src.selection import _ScenarioLoad
loads = _ScenarioLoad(topo.capacities, topo.baseline_loads, topo.scenario_baselines)
feasible = True
for key_link in lrg_result.selected:
    c = next(c for c in candidates if c.key_link == key_link)
    if loads.violates(c.variants, 0.0):
        feasible = False
        print(f'  VIOLATION: {key_link}')
    for v in c.variants:
        loads.add(v)
print('LRG selection feasible:', feasible)

# Check feasibility of HLP_2020 selection
loads2 = _ScenarioLoad(topo.capacities, topo.baseline_loads, topo.scenario_baselines)
feasible2 = True
for key_link in hlp_links:
    c = next(c for c in candidates if c.key_link == key_link)
    if loads2.violates(c.variants, 0.0):
        feasible2 = False
        print(f'  VIOLATION: {key_link}')
    for v in c.variants:
        loads2.add(v)
print('HLP_2020 selection feasible:', feasible2)