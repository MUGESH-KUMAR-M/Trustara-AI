import os
import subprocess
import pandas as pd
import numpy as np
from pathlib import Path

SEEDS = [42, 100, 999, 7, 2024]
ROOT = Path(__file__).resolve().parent.parent
RESULTS_DIR = ROOT / "results"

def main():
    RESULTS_DIR.mkdir(exist_ok=True)
    
    # 1. Run world class benchmarks across 5 seeds
    print("Running world class benchmarks across 5 seeds...")
    benchmark_dfs = []
    for seed in SEEDS:
        print(f"  Seed {seed}...")
        subprocess.run(["python", str(ROOT / "scripts" / "run_world_class_benchmarks.py"), "--seed", str(seed)], check=True)
        csv_file = RESULTS_DIR / f"world_class_benchmarks_seed_{seed}.csv"
        df = pd.read_csv(csv_file)
        df['seed'] = seed
        benchmark_dfs.append(df)
        
    all_benchmarks = pd.concat(benchmark_dfs, ignore_index=True)
    
    # Group by dataset and compute mean, std
    metrics = ['initial_health', 'di_before', 'di_passive', 'di_active', 'critical_moments']
    agg_dict = {m: ['mean', 'std'] for m in metrics}
    
    summary = all_benchmarks.groupby('dataset').agg(agg_dict).reset_index()
    
    # Flatten multi-index columns for easier reading
    summary.columns = ['dataset'] + [f"{col[0]}_{col[1]}" for col in summary.columns[1:]]
    
    # Format as Mean ± Std
    for m in metrics:
        mean_col = f"{m}_mean"
        std_col = f"{m}_std"
        summary[m] = summary.apply(
            lambda r: f"{r[mean_col]:.3f} ± {r[std_col]:.3f}" if pd.notnull(r[mean_col]) else "NaN", 
            axis=1
        )
    
    display_cols = ['dataset'] + metrics
    final_summary = summary[display_cols]
    
    print("\n" + "="*80)
    print("WORLD CLASS BENCHMARKS - 5-SEED STATISTICAL RIGOR (Mean ± Std)")
    print("="*80)
    print(final_summary.to_string(index=False))
    
    # Save the summary
    final_summary.to_csv(RESULTS_DIR / "world_class_benchmarks_5seed_summary.csv", index=False)
    
    # 2. Run CTS sensitivity across 5 seeds
    print("\nRunning CTS Sensitivity across 5 seeds...")
    cts_dfs = []
    for seed in SEEDS:
        print(f"  Seed {seed}...")
        subprocess.run(["python", str(ROOT / "scripts" / "run_cts_sensitivity.py"), "--seed", str(seed)], check=True)
        csv_file = RESULTS_DIR / f"cts_sensitivity_seed_{seed}.csv"
        df = pd.read_csv(csv_file)
        df['seed'] = seed
        cts_dfs.append(df)
        
    all_cts = pd.concat(cts_dfs, ignore_index=True)
    
    cts_summary = all_cts.groupby('variation').agg({'cts_score': ['mean', 'std']}).reset_index()
    cts_summary.columns = ['variation', 'cts_score_mean', 'cts_score_std']
    cts_summary['cts_score'] = cts_summary.apply(lambda r: f"{r['cts_score_mean']:.3f} ± {r['cts_score_std']:.3f}", axis=1)
    
    print("\n" + "="*80)
    print("CTS SENSITIVITY - 5-SEED STATISTICAL RIGOR (Mean ± Std)")
    print("="*80)
    print(cts_summary[['variation', 'cts_score']].to_string(index=False))
    
    cts_summary.to_csv(RESULTS_DIR / "cts_sensitivity_5seed_summary.csv", index=False)

if __name__ == "__main__":
    main()
