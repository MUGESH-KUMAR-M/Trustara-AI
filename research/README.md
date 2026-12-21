# research/ — the explanation-drift study (paper workspace)

Everything behind the IEEE paper on explanation drift, kept apart from the product code.
**Do not edit files here** except to move them (CLAUDE.md rule 10): paper reproducibility depends on them.

| Path | Contents |
|---|---|
| `scripts/` | Experiment scripts (benchmarks, ablations, closed-loop studies, paper build helpers) |
| `results/` | CSV/JSON outputs the paper's tables and figures are built from |
| `data/` | Benchmark, synthetic-drift and real-world datasets used by the scripts |
| `synthetic_benchmark_release/` | The released synthetic drift benchmark |
| `notebooks/` | Exploration and figure notebooks |
| `docs/` | Paper and chapter drafts (Markdown/LaTeX/Word/PDF), submission notes |
| `paper/` | Manuscript and compiled PDFs |
| `submission/` | Submission package |
| `docx/` | Earlier write-ups |
| `notes/` | Analysis notes (`ML_WORKFLOW_ANALYSIS.md`, `PAPER_FIXES.md`) |
| `scratch/` | One-off experiment scripts and sample files that used to sit at the repository root |
| `backend` | Link to `../backend`, so the unchanged scripts still import `src.*` (now aliases to the engine) |
| `requirements.txt` | The research environment |

How to reproduce the results: [`REPRODUCE.md`](REPRODUCE.md). Publication checklist: [`README_PUBLISH.md`](README_PUBLISH.md).

Run scripts from this folder, e.g. `python scripts/evaluate_drift_detection.py`.
