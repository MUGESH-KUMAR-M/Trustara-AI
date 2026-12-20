"""Compatibility alias for research scripts (do not import from product code).
The module now lives at app.services.legacy.trust_auditor"""
import sys

import app.services.legacy.trust_auditor as _module

sys.modules[__name__] = _module
