"""Shared test configuration.

Sets the environment before any app module is imported: ENVIRONMENT=test is
the only mode in which the app starts without a configured database, and the
signing key below exists only for tests.
"""

import os

os.environ.setdefault("ENVIRONMENT", "test")
os.environ.setdefault("SECRET_KEY", "test-only-secret-key-not-for-production-use-0123456789")
