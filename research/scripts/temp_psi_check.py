import sys
from pathlib import Path
import json
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
with open(ROOT / "results" / "drift_detection_raw.json", encoding="utf-8") as f:
    data = json.load(f)

print("--- Negative Controls ---")
for r in data["results"]:
    if "control" in r["benchmark_id"]:
        psi_vals = r.get("psi_trajectory", [])
        if psi_vals:
            print(f"{r['benchmark_id']} (seed {r['seed']}) PSI: min={np.min(psi_vals):.4f}, max={np.max(psi_vals):.4f}, mean={np.mean(psi_vals):.4f}")
