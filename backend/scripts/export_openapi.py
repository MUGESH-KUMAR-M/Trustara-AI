"""Write the API's OpenAPI document to openapi/v1.yaml (M1-09).

    python scripts/export_openapi.py          # write
    python scripts/export_openapi.py --check  # exit 1 if the file is stale

Runs without a database: importing the app does not connect.
"""

import argparse
import os
import sys
from pathlib import Path

os.environ.setdefault("ENVIRONMENT", "test")

import yaml  # noqa: E402

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))
OUT = BACKEND / "openapi" / "v1.yaml"


def render() -> str:
    from app.main import app

    spec = app.openapi()
    return yaml.safe_dump(spec, sort_keys=True, allow_unicode=True, width=120)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="fail if openapi/v1.yaml is out of date")
    args = parser.parse_args()

    current = render()
    if args.check:
        if not OUT.exists() or OUT.read_text(encoding="utf-8") != current:
            sys.stderr.write("openapi/v1.yaml is out of date: run `make openapi` and commit the result\n")
            return 1
        return 0
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(current, encoding="utf-8")
    sys.stdout.write(f"wrote {OUT.relative_to(BACKEND)}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
