"""Compatibility alias for research scripts (do not import from product code).
The module now lives at trustara_engine.data.eda"""
import sys

import trustara_engine.data.eda as _module

sys.modules[__name__] = _module
