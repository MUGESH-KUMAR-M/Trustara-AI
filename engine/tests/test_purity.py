"""M3-01: the engine stays pure — no web, database, network or app imports."""

import ast
from pathlib import Path

FORBIDDEN = {"fastapi", "starlette", "sqlalchemy", "asyncpg", "alembic", "redis", "celery", "boto3",
             "botocore", "httpx", "requests", "urllib3", "app", "src", "uvicorn", "pydantic_settings"}
ROOT = Path(__file__).resolve().parents[1] / "src" / "trustara_engine"


def test_engine_has_no_forbidden_imports():
    offenders = []
    for path in ROOT.rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            names = []
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
                names = [node.module]
            offenders += [f"{path.relative_to(ROOT)}: {n}" for n in names if n.split(".")[0] in FORBIDDEN]
    assert not offenders, "engine must stay pure:\n" + "\n".join(offenders)
