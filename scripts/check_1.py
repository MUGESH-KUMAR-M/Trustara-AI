import json

with open('results/drift_detection_raw.json') as f:
    new_res = json.load(f)['results']
with open('results/drift_detection_raw_old_psi.json') as f:
    old_res = json.load(f)['results']

def get_key(r):
    return f"{r['benchmark_id']}_{r.get('architecture', '')}_{r['seed']}"

new_res.sort(key=get_key)
old_res.sort(key=get_key)

disagreements = 0
for n, o in zip(new_res, old_res):
    n_flag = any(v > 0.01 for v in n.get('psi_trajectory', []))
    o_flag = any(v > 0.01 for v in o.get('psi_trajectory', []))
    if n_flag != o_flag:
        disagreements += 1

print(f'Total runs compared: {len(new_res)}')
print(f'Disagreements: {disagreements}')
