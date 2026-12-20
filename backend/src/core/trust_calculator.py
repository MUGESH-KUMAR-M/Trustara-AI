"""Compatibility alias for research scripts (do not import from product code).
The module now lives in the engine: trustara_engine.trust.score"""
import sys

from trustara_engine import trust as _pkg  # noqa: F401
import trustara_engine.trust.score as _module

sys.modules[__name__] = _module
