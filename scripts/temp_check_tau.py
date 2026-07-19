import json
with open('results/drift_detection_raw.json') as f:
    d = json.load(f)
for r in d['results']:
    if r['benchmark_id'] == 'drift_001':
        print('Drift at:', r.get('injection_epoch'))
        print('Tau trajectory:', r['tau_trajectory'])
        break
