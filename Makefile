# Your keys live in secrets.local (git-ignored, never committed): KEY=value lines, loaded into every make target.
ifneq (,$(wildcard secrets.local))
include secrets.local
export
endif

export PYTHONPATH := src:.
RUN := uv run --python 3.12

.PHONY: test lint typecheck coverage evals demo api mock check console console-api console-check voice call db realtime
test:
	$(RUN) pytest -q
lint:
	$(RUN) ruff check src mock_api evals tests demo.py
typecheck:
	$(RUN) mypy
coverage:
	$(RUN) pytest -q --cov=aftercall.dialogue --cov=aftercall.safety --cov=aftercall.scheduler \
	  --cov-report=term-missing --cov-fail-under=90
evals:
	$(RUN) python -m evals.run_evals
demo:
	$(RUN) python demo.py
api:
	$(RUN) uvicorn aftercall.api.app:create_app --factory --port 8000
mock:
	$(RUN) uvicorn mock_api.server:create_app --factory --port 8001
check: lint typecheck coverage evals
console-api:
	CONSOLE_DEMO=1 CONSOLE_TOKEN=dev-only-token $(RUN) uvicorn aftercall.api.app:create_app --factory --port 8000
console:
	cd console && API_URL=http://localhost:8000 CONSOLE_TOKEN=dev-only-token npm run dev
console-check:
	cd console && npx next typegen && npx tsc --noEmit && npm run lint && npx playwright test

call:  ## make call TO=+44... (run `make api` and ngrok first)
	$(RUN) python -m aftercall.voice.twilio $(TO)

voice:  ## call page http://localhost:8000/voice; run `make console` too and staff see each call live at :3000
	VOICE_DEMO=1 CONSOLE_DEMO=1 CONSOLE_TOKEN=dev-only-token LLM_PROVIDER=open $(RUN) --group voice uvicorn aftercall.api.app:create_app --factory --port 8000

db:  ## local Postgres in Docker; then: export DATABASE_URL=postgresql+psycopg://postgres:devpw@localhost:55432/postgres
	docker start aftercall-pg 2>/dev/null || docker run -d --name aftercall-pg -e POSTGRES_PASSWORD=devpw \
	  -p 55432:5432 -v aftercall-pg:/var/lib/postgresql/data postgres:17-alpine

realtime:  ## phone calls over Twilio Media Streams with barge-in; needs Azure + Twilio env vars and ngrok (README)
	REALTIME=1 CONSOLE_DEMO=1 CONSOLE_TOKEN=dev-only-token LLM_PROVIDER=open $(RUN) --group realtime --group voice \
	  uvicorn aftercall.api.app:create_app --factory --port 8000
