import json
import numpy as np

with open('results/closed_loop_results.json') as f:
    d = json.load(f)

runs = d.get('runs', [])

seeds = list(set([r['seed'] for r in runs]))
print(f"Number of seeds used: {len(seeds)}")
print(f"Seeds: {seeds}")

passive_dis = [r['metrics']['passive']['di'] for r in runs]
active_dis = [r['metrics']['active']['di'] for r in runs]

mean_passive = np.mean(passive_dis)
std_passive = np.std(passive_dis)

mean_active = np.mean(active_dis)
std_active = np.std(active_dis)

print(f"Passive DI: {mean_passive:.4f} ± {std_passive:.4f}")
print(f"Active DI: {mean_active:.4f} ± {std_active:.4f}")
