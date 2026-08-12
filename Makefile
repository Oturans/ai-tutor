.PHONY: install install-backend install-frontend dev dev-backend dev-frontend test clean

install: install-backend install-frontend

install-backend:
	cd backend && uv sync --all-extras

install-frontend:
	cd frontend && npm install

dev-backend:
	cd backend && uv run uvicorn app.main:app --reload --port 8000

dev-frontend:
	cd frontend && npm run dev

dev:
	@echo "Run in two terminals:"
	@echo "  make dev-backend"
	@echo "  make dev-frontend"

test:
	cd backend && uv run pytest -v

clean:
	find . -type d -name __pycache__ -exec rm -rf {} +
	rm -rf backend/.pytest_cache frontend/node_modules/.vite