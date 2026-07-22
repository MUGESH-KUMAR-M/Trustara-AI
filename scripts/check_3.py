import json

with open('results/drift_detection_raw.json') as f:
    d = json.load(f)['results']

held_out = [r for r in d if r['seed'] != 42 and r['has_drift']]

print("--- PSI VALUES FOR 10 TRUE DRIFT RUNS (HELD-OUT SET) ---")
for i, r in enumerate(held_out[:10]):
    print(f"Run {i+1} ({r['benchmark_id']}, seed {r['seed']}):")
    print(f"  Target PSI Threshold: 0.01")
    print(f"  Actual PSI Trajectory: {r.get('psi_trajectory', [])}")
    print()
