"""Compatibility alias for research scripts (do not import from product code).
The module now lives in the engine: trustara_engine.explain.temporal"""
import sys

from trustara_engine import explain as _pkg  # noqa: F401
import trustara_engine.explain.temporal as _module

sys.modules[__name__] = _module
