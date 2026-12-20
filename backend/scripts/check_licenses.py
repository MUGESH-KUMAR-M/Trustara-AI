"""Fail if an installed runtime dependency is outside the licence allowlist.

Allowlist (CLAUDE.md rule 11, docs/03 §10): MIT, BSD, Apache-2.0, ISC,
MPL-2.0, PSF, Unlicense (+ equivalents such as HPND, Zlib, 0BSD).

    pip-licenses --from=mixed --format=json | python scripts/check_licenses.py
"""

import json
import re
import sys

ALLOWED = re.compile(
    r"\b(MIT|BSD|Apache|ISC|MPL|Mozilla Public License 2\.0|PSF|Python Software Foundation|"
    r"Unlicense|HPND|Historical Permission|Zlib|0BSD)\b",
    re.IGNORECASE,
)
# Tooling that is installed in CI but never shipped in the runtime image.
DEV_ONLY = {"pip-licenses", "setuptools", "pip", "wheel", "pip-audit", "mypy", "ruff", "prettytable", "pip-requirements-parser",
            "license-expression", "boolean.py", "CacheControl", "cyclonedx-python-lib", "py-serializable",
            "sortedcontainers", "defusedxml", "packageurl-python", "pip-api", "toml", "msgpack"}


def main() -> int:
    packages = json.load(sys.stdin)
    bad = [
        f"{p['Name']} {p['Version']}: {p['License'].splitlines()[0][:80]}"
        for p in packages
        if p["Name"] not in DEV_ONLY and not p["Name"].startswith("trustara-")   # first-party
        and not ALLOWED.search(p["License"])
    ]
    if bad:
        sys.stderr.write("Dependencies outside the licence allowlist:\n  " + "\n  ".join(bad) + "\n")
        return 1
    sys.stdout.write(f"licence check: {len(packages)} packages OK\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
