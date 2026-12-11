import pandas as pd

df = pd.read_csv('results/canonical/raw_results.csv')
slf_main = df[(df['campaign']=='main') & (df['failure_model']=='SLF') & (df['is_canonical'])]

# Check failing cells
failing = [
    ('abilene', 6), ('abilene', 8),
    ('germany50', 2), ('germany50', 4), ('germany50', 6), ('germany50', 8),
    ('nobel-eu', 4), ('nobel-eu', 6), ('nobel-eu', 8),
]

for topo, budget in failing:
    hlp = slf_main[(slf_main['topology']==topo) & (slf_main['budget']==budget) & (slf_main['baseline']=='HLP_2020')]
    cta = slf_main[(slf_main['topology']==topo) & (slf_main['budget']==budget) & (slf_main['baseline']=='C_TA_HLP')]
    
    if len(hlp) > 0 and len(cta) > 0:
        hlp_sorted = hlp.sort_values('base_seed')
        cta_sorted = cta.sort_values('base_seed')
        n = min(len(hlp_sorted), len(cta_sorted))
        
        for i in range(n):
            hlp_row = hlp_sorted.iloc[i]
            cta_row = cta_sorted.iloc[i]
            print(f"{topo} budget={budget} seed={hlp_row['base_seed']}:")
            print(f"  HLP_2020:  avail={hlp_row['unconditional_traffic_availability']:.6f}, links={hlp_row['protected_links']}")
            print(f"  C_TA_HLP:  avail={cta_row['unconditional_traffic_availability']:.6f}, links={cta_row['protected_links']}")
            print(f"  Delta: {cta_row['unconditional_traffic_availability'] - hlp_row['unconditional_traffic_availability']:.6f}")
            print()