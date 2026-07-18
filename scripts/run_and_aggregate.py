import os
import subprocess
import pandas as pd
import json

SEEDS = [42, 100, 999, 7, 2024]
results_all = []

for seed in SEEDS:
    print(f"Running benchmark for seed {seed}...")
    cmd = ["python", "scripts/run_world_class_benchmarks.py", "--seed", str(seed)]
    subprocess.run(cmd, check=True)
    
    # Read the output CSV
    csv_file = f"results/world_class_benchmarks_seed_{seed}.csv"
    if os.path.exists(csv_file):
        df = pd.read_csv(csv_file)
        df['seed'] = seed
        results_all.append(df)

if results_all:
    combined_df = pd.concat(results_all, ignore_index=True)
    
    # Calculate mean and std for each dataset
    metrics = ['di_before', 'di_passive', 'di_active']
    agg_funcs = {m: ['mean', 'std'] for m in metrics}
    
    summary = combined_df.groupby('dataset').agg(agg_funcs)
    
    # Format as mean ± std
    formatted_summary = {}
    for ds in summary.index:
        formatted_summary[ds] = {}
        for m in metrics:
            mean = summary.loc[ds, (m, 'mean')]
            std = summary.loc[ds, (m, 'std')]
            if pd.notna(mean):
                formatted_summary[ds][m] = f"{mean:.3f}±{std:.3f}"
            else:
                formatted_summary[ds][m] = "N/A"
    
    with open("results/5_seed_summary.json", "w") as f:
        json.dump(formatted_summary, f, indent=2)
    
    print("\n5-Seed Aggregated Summary:")
    print(json.dumps(formatted_summary, indent=2))
else:
    print("No results found!")
