# Developer and CI entry points (M1-06). Run from the repository root.
#   make check      lint + types + tests for backend and frontend
#   make openapi    regenerate backend/openapi/v1.yaml
#
# PYTHON can point at any interpreter with backend/requirements-dev.txt installed,
# e.g. `make check PYTHON=~/miniconda3/envs/trustai/bin/python`.

PYTHON ?= python
BACKEND := backend
FRONTEND := frontend

.PHONY: check engine-check backend-check frontend-check backend-lint backend-types backend-test \
        frontend-lint frontend-types frontend-test e2e openapi openapi-check migrate

check: backend-check frontend-check

backend-check: engine-check backend-lint backend-types backend-test openapi-check

engine-check:
	cd engine && $(PYTHON) -m ruff check src tests && $(PYTHON) -m pytest -q tests

backend-lint:
	cd $(BACKEND) && $(PYTHON) -m ruff check app tests

backend-types:
	cd $(BACKEND) && $(PYTHON) -m mypy

backend-test:
	cd $(BACKEND) && ENVIRONMENT=test $(PYTHON) -m pytest -q

openapi:
	cd $(BACKEND) && $(PYTHON) scripts/export_openapi.py

openapi-check:
	cd $(BACKEND) && $(PYTHON) scripts/export_openapi.py --check

migrate:
	cd $(BACKEND) && $(PYTHON) -m alembic upgrade head

frontend-check: frontend-lint frontend-types frontend-test

frontend-lint:
	cd $(FRONTEND) && npm run lint

frontend-types:
	cd $(FRONTEND) && npm run typecheck

frontend-test:
	cd $(FRONTEND) && npm test

e2e:
	cd $(FRONTEND) && npm run test:e2e
