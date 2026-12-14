# Convenience targets. Backend uses apps/backend/.venv, frontend uses npm.
BACKEND  := apps/backend
FRONTEND := apps/frontend
PY       := $(BACKEND)/.venv/bin
COMPOSE  := docker compose -f infra/docker-compose.yml --env-file .env

.PHONY: setup dev-backend dev-frontend check check-docs check-backend check-frontend up down logs kill android-sync

setup:            ## create venv + install all dependencies
	python3 -m venv $(BACKEND)/.venv
	$(PY)/pip install -e "$(BACKEND)[dev,brokers]"
	cd $(FRONTEND) && npm ci

dev-backend:      ## API + engine with auto-reload on :8000
	cd $(BACKEND) && .venv/bin/uvicorn app.main:app --reload

dev-frontend:     ## Vite dev server on :5173
	cd $(FRONTEND) && npm run dev

check: check-docs check-backend check-frontend   ## everything CI runs

check-docs:
	python3 docs/ciber-trade/roadmap.py --check

check-backend:
	cd $(BACKEND) && .venv/bin/ruff check . && .venv/bin/ruff format --check . && .venv/bin/mypy app && .venv/bin/pytest -q
	cd $(BACKEND) && TEST_DB_DRIVER=sqlite .venv/bin/pytest -q -o addopts=""   # thread-free mode (on-device build)

check-frontend:
	cd $(FRONTEND) && npm run typecheck && npm test && npm run build

up:               ## start the Docker stack (needs .env)
	$(COMPOSE) up -d --build

down:
	$(COMPOSE) down

logs:
	$(COMPOSE) logs -f backend

kill:             ## EMERGENCY: engage the kill switch in the running container
	$(COMPOSE) exec backend sh -c 'echo "{}" > /data/KILL_SWITCH'

android-sync:     ## build the web app and copy it into the Android project (needs Node >= 24)
	cd $(FRONTEND) && npm run build && npx cap sync android
