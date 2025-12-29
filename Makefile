.PHONY: up down logs restart test clean

up:
	docker compose up -d --build

down:
	docker compose down -v

logs:
	docker compose logs -f api

restart:
	docker compose restart api

test:
	@echo "Running tests..."
	cd tests && python -m pytest -v

clean:
	docker compose down -v
	rm -rf __pycache__ app/__pycache__ tests/__pycache__
	find . -type d -name "*.egg-info" -exec rm -rf {} +
	find . -type f -name "*.pyc" -delete

health:
	@echo "Checking health endpoints..."
	@curl -sf http://localhost:8000/health/live && echo "✓ Liveness check passed"
	@curl -sf http://localhost:8000/health/ready && echo "✓ Readiness check passed"

help:
	@echo "Available commands:"
	@echo "  make up       - Start services (build and run)"
	@echo "  make down     - Stop services and remove volumes"
	@echo "  make logs     - Show logs (follow mode)"
	@echo "  make restart  - Restart API service"
	@echo "  make test     - Run tests"
	@echo "  make health   - Check health endpoints"
	@echo "  make clean    - Clean up containers and cache"