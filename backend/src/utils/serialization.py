"""Compatibility alias for research scripts (do not import from product code).
The module now lives in the engine: trustara_engine.serialization"""
import sys

import trustara_engine as _pkg  # noqa: F401
import trustara_engine.serialization as _module

sys.modules[__name__] = _module
