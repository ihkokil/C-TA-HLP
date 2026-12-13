import sys
sys.path.insert(0, '.')
from src.evaluator import load_topology_with_traffic, build_topology_data, to_selection_candidates
from src.selection import lrg_select, greedy_select

graph, traffic = load_topology_with_traffic('germany50', seed=42, headroom_factor=1.5, dataset='sndlib')
topo = build_topology_data(graph, traffic, 'germany50')
candidates = to_selection_candidates(topo)

print(f'Total candidates: {len(candidates)}')
print(f'Feasible candidates: {sum(1 for c in candidates if c.feasible)}')
print(f'Candidates with weight > 0: {sum(1 for c in candidates if c.weight > 0)}')

greedy_result = greedy_select(candidates, 8, topo.capacities, topo.baseline_loads, traffic, topo.scenario_baselines)
print(f'Greedy selected: {len(greedy_result.selected)}')
print(f'Greedy objective: {greedy_result.objective:.4f}')

lrg_result = lrg_select(candidates, 8, topo.capacities, topo.baseline_loads, traffic, topo.scenario_baselines, max_iterations=50)
print(f'LRG selected: {len(lrg_result.selected)}')
print(f'LRG objective: {lrg_result.objective:.4f}')
print(f'LRG dual_bound: {lrg_result.dual_bound:.4f}')
print(f'LRG best_iteration: {lrg_result.best_iteration}')
print(f'LRG trace length: {len(lrg_result.trace)}')
if lrg_result.trace:
    print('First 5 trace entries:')
    for t in lrg_result.trace[:5]:
        print('  iter={:.0f}, primal={:.4f}, dual={:.4f}, gap={:.4f}%, feasible={:.0f}'.format(t["iteration"], t["primal_objective"], t["dual_bound"], t["duality_gap_pct"], t["feasible"]))
    print('Last 5 trace entries:')
    for t in lrg_result.trace[-5:]:
        print('  iter={:.0f}, primal={:.4f}, dual={:.4f}, gap={:.4f}%, feasible={:.0f}'.format(t["iteration"], t["primal_objective"], t["dual_bound"], t["duality_gap_pct"], t["feasible"]))