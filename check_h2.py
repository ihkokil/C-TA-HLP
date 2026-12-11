import json
data = json.load(open('paper_gate_evaluation.json'))
h2 = data['h2']
print('H2 supported:', h2['h2_supported'])
print('All non-inferior:', h2['all_non_inferior'])
print()
for c in h2['comparisons']:
    print(f"{c['topology']} budget={c['budget']}: mean_delta={c['mean_delta']:.6f}, min_delta={c['min_delta']:.6f}, all_non_inferior={c['all_non_inferior']}, p={c['p_value_non_inferiority']:.6f}")