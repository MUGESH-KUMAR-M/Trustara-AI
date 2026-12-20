"""Compatibility alias for research scripts (do not import from product code).
The module now lives in the engine: trustara_engine.models.automl"""
import sys

from trustara_engine import models as _pkg  # noqa: F401
import trustara_engine.models.automl as _module

sys.modules[__name__] = _module
