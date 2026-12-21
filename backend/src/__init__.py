"""
Legacy package kept only so research scripts (research/scripts/, research/synthetic_benchmark_release/)
reproduce unchanged (they reach it through the research/backend link). Product code imports `trustara_engine`.
Modules that moved to the engine are aliased from their old paths.
"""
try:
    import trustara_engine  # noqa: F401
except ImportError:  # research run without `pip install -e engine`
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "engine" / "src"))
