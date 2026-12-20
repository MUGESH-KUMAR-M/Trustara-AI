"""Compatibility alias for research scripts (do not import from product code).
The module now lives in the engine: trustara_engine.fairness.pareto"""
import sys

from trustara_engine import fairness as _pkg  # noqa: F401
import trustara_engine.fairness.pareto as _module

sys.modules[__name__] = _module
