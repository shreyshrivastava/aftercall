export PYTHONPATH := src:.
RUN := uv run --python 3.12

.PHONY: test lint typecheck coverage evals demo api mock check
test:
	$(RUN) pytest -q
lint:
	$(RUN) ruff check src mock_api evals tests demo.py
typecheck:
	$(RUN) mypy
coverage:
	$(RUN) pytest -q --cov=patientflow.dialogue --cov=patientflow.safety --cov=patientflow.scheduler \
	  --cov-report=term-missing --cov-fail-under=90
evals:
	$(RUN) python -m evals.run_evals
demo:
	$(RUN) python demo.py
api:
	$(RUN) uvicorn patientflow.api.app:create_app --factory --port 8000
mock:
	$(RUN) uvicorn mock_api.server:create_app --factory --port 8001
check: lint typecheck coverage evals
