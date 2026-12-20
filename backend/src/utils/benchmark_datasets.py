"""Compatibility alias for research scripts (do not import from product code).
The module now lives in the engine: trustara_engine.data.benchmarks"""
import sys

from trustara_engine import data as _pkg  # noqa: F401
import trustara_engine.data.benchmarks as _module

sys.modules[__name__] = _module
