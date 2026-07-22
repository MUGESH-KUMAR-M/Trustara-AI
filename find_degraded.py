import json

with open('results/closed_loop_results.json') as f:
    data = json.load(f)

runs = data['runs']
degraded = []
for run in runs:
    diff = run['active_di'] - run['passive_di']
    degraded.append((diff, run))

degraded.sort(key=lambda x: x[0])
for d, run in degraded[:5]:
    print(f"{run['benchmark_id']} (seed {run['seed']}): diff={d:.4f} passive={run['passive_di']:.4f} active={run['active_di']:.4f}")
