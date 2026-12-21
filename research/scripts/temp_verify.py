import json

with open('results/drift_detection_raw.json') as f:
    d = json.load(f)['results']

print("--- RAW TRAJECTORIES FOR NEGATIVE CONTROLS ---")
neg_controls = [r for r in d if not r['has_drift']]
for r in neg_controls:
    print(f"{r['benchmark_id']} (seed {r['seed']}):")
    print(f"  Tau Trajectory: {r.get('tau_trajectory', [])}")
    print(f"  PSI Trajectory: {r.get('psi_trajectory', [])}")
    print()
