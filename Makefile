# ThreatLens shortcut targets (optional; Windows users can run the commands directly).
.PHONY: up down logs data migrate seed test lint fmt api worker frontend

up:            ## Full stack
	docker compose up --build

down:          ## Stop, keep volumes
	docker compose down

wipe:          ## Stop and delete data
	docker compose down -v

logs:
	docker compose logs -f api

data:          ## Backing services only
	docker compose up -d postgres redis opensearch

migrate:
	cd backend && alembic upgrade head

seed:
	cd backend && python -m scripts.seed

test:
	cd backend && pytest tests -q --cov=app

lint:
	cd backend && ruff check . && bandit -r app

fmt:
	cd backend && ruff format .

api:
	cd backend && uvicorn app.main:app --reload

worker:
	cd backend && celery -A app.workers.celery_app worker -l info --pool=solo

frontend:
	cd frontend && npm run dev
