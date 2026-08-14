SHELL := /bin/bash
PYTHON_VER := 3.12
PYTHON_BIN := /usr/local/opt/python@$(PYTHON_VER)/bin/python$(PYTHON_VER)
VENV_DIR := backend/.venv
FRONTEND_DIR := frontend
BACKEND_PORT := 8000
FRONTEND_PORT := 5173
PID_DIR := /tmp/ai-tutor-pids

.PHONY: setup install install-system install-python install-uv install-ffmpeg install-ollama install-ollama-models install-backend install-frontend download-stt-model download-tts-model dev dev-backend dev-frontend restart restart-backend restart-frontend stop stop-backend stop-frontend status test test-all smoke bench clean help db-upgrade db-downgrade db-revision db-current db-history db-check

help:
	@echo "AI English Tutor — available targets:"
	@echo ""
	@echo "  make setup          — full setup: system deps + Python + models + frontend"
	@echo "  make install        — install backend + frontend dependencies"
	@echo "  make dev            — start both backend and frontend in foreground"
	@echo "  make dev-backend    — start backend only (http://localhost:8000)"
	@echo "  make dev-frontend   — start frontend only (http://localhost:5173)"
	@echo "  make restart        — restart both backend and frontend (background)"
	@echo "  make restart-backend  — restart backend only"
	@echo "  make restart-frontend — restart frontend only"
	@echo "  make stop           — stop both backend and frontend"
	@echo "  make stop-backend   — stop backend only"
	@echo "  make stop-frontend  — stop frontend only"
	@echo "  make status         — show running processes and port status"
	@echo "  make test           — run backend unit tests"
	@echo "  make smoke          — run smoke test (auto-starts backend on port 8011)"
	@echo "  make test-all       — unit tests + smoke test"
	@echo "  make bench          — benchmark latency (requires running backend)"
	@echo "  make db-upgrade     — run Alembic migrations up to head"
	@echo "  make db-downgrade   — revert Alembic migrations to base"
	@echo "  make db-revision    — generate a new Alembic migration (MESSAGE=...)"
	@echo "  make db-current     — show current Alembic revision"
	@echo "  make db-history     — show Alembic migration history"
	@echo "  make db-check       — check for model/migration drift"
	@echo "  make clean          — remove build artifacts"
	@echo "  make help           — show this help"

# ─── Full setup: everything from scratch ───
setup: install-system install install-ollama-models download-stt-model download-tts-model
	@echo ""
	@echo "========================================"
	@echo "  Setup complete!"
	@echo "  Run: make dev"
	@echo "  Open: http://localhost:5173"
	@echo "========================================"

# ─── System dependencies ───
install-system: install-python install-uv install-ffmpeg install-ollama install-node

install-python:
	@if ! command -v python$(PYTHON_VER) >/dev/null 2>&1; then \
		echo "Installing Python $(PYTHON_VER) via brew…"; \
		brew install python@$(PYTHON_VER); \
	else \
		echo "Python $(PYTHON_VER) already installed."; \
	fi

install-uv:
	@if ! command -v uv >/dev/null 2>&1; then \
		echo "Installing uv…"; \
		curl -LsSf https://astral.sh/uv/install.sh | sh; \
	else \
		echo "uv already installed."; \
	fi

install-ffmpeg:
	@if ! command -v ffmpeg >/dev/null 2>&1; then \
		echo "Installing ffmpeg…"; \
		brew install ffmpeg; \
	else \
		echo "ffmpeg already installed."; \
	fi

install-ollama:
	@if ! command -v ollama >/dev/null 2>&1; then \
		echo "Installing Ollama…"; \
		brew install ollama; \
	else \
		echo "Ollama already installed."; \
	fi

install-node:
	@if ! command -v node >/dev/null 2>&1; then \
		echo "Installing Node.js…"; \
		brew install node; \
	else \
		echo "Node.js already installed ($(shell node --version))."; \
	fi

# ─── Ollama cloud model ───
install-ollama-models:
	@echo "Checking Ollama service…"
	@if ! curl -s http://localhost:11434/api/health >/dev/null 2>&1; then \
		echo "Starting Ollama service…"; \
		ollama serve > /tmp/ollama.log 2>&1 & \
		sleep 3; \
	fi
	@echo "Pulling cloud model (glm-5.2:cloud)…"
	@ollama show glm-5.2:cloud >/dev/null 2>&1 && echo "Model glm-5.2:cloud already available." || ollama pull glm-5.2:cloud

# ─── Project dependencies ───
install: install-backend install-frontend

install-backend:
	@export PATH="$$HOME/.local/bin:$$PATH"; \
	if [ -d $(VENV_DIR) ]; then \
		echo "Backend venv exists, syncing…"; \
	else \
		echo "Creating backend venv…"; \
	fi; \
	cd backend && uv sync --all-extras

install-frontend:
	@if [ -d $(FRONTEND_DIR)/node_modules ]; then \
		echo "Frontend node_modules exists, running npm install…"; \
	else \
		echo "Installing frontend dependencies…"; \
	fi; \
	cd $(FRONTEND_DIR) && npm install

# ─── Pre-download local AI models (optional, they auto-download on first use) ───
download-stt-model:
	@export PATH="$$HOME/.local/bin:$$PATH"; \
	export KMP_DUPLICATE_LIB_OK=TRUE; \
	echo "Pre-downloading Whisper tiny model (~75MB)…"; \
	cd backend && uv run python -c "from faster_whisper import WhisperModel; WhisperModel('tiny', device='cpu', compute_type='int8'); print('Whisper tiny ready.')"

download-tts-model:
	@export PATH="$$HOME/.local/bin:$$PATH"; \
	export KMP_DUPLICATE_LIB_OK=TRUE; \
	echo "Pre-downloading Silero TTS v3_en model (~54MB)…"; \
	cd backend && uv run python -c "import torch; torch.hub.load('snakers4/silero-models:master','silero_tts',language='en',speaker='v3_en',trust_repo=True); print('Silero TTS ready.')"

# ─── Run in development mode (foreground, blocking) ───
dev: dev-backend dev-frontend

dev-backend:
	@export PATH="$$HOME/.local/bin:$$PATH"; \
	echo "Starting backend on http://localhost:$(BACKEND_PORT) …"; \
	cd backend && uv run uvicorn app.main:app --reload --port $(BACKEND_PORT)

dev-frontend:
	@echo "Starting frontend on http://localhost:$(FRONTEND_PORT) …"; \
	cd $(FRONTEND_DIR) && npm run dev

# ─── Background start / stop / restart ───
$(PID_DIR):
	@mkdir -p $(PID_DIR)

start-backend: stop-backend $(PID_DIR)
	@export PATH="$$HOME/.local/bin:$$PATH"; \
	echo "Starting backend (background) on http://localhost:$(BACKEND_PORT) …"; \
	bash -c 'cd backend && exec uv run uvicorn app.main:app --port $(BACKEND_PORT) > /tmp/ai-tutor-backend.log 2>&1' & \
	backend_pid=$$!; \
	echo $$backend_pid > $(PID_DIR)/backend.pid; \
	for i in $$(seq 1 60); do \
		if curl -s http://localhost:$(BACKEND_PORT)/api/health >/dev/null 2>&1; then \
			echo "  Backend started (PID $$backend_pid)."; \
			exit 0; \
		fi; \
		sleep 1; \
	done; \
	echo "  Backend failed to start — check /tmp/ai-tutor-backend.log"; \
	exit 1

start-frontend: stop-frontend $(PID_DIR)
	@bash -c 'cd $(FRONTEND_DIR) && exec npm run dev > /tmp/ai-tutor-frontend.log 2>&1' & \
	frontend_pid=$$!; \
	echo $$frontend_pid > $(PID_DIR)/frontend.pid; \
	sleep 4; \
	if curl -s http://localhost:$(FRONTEND_PORT)/ >/dev/null 2>&1; then \
		echo "  Frontend started (PID $$frontend_pid)."; \
	else \
		echo "  Frontend failed to start — check /tmp/ai-tutor-frontend.log"; \
		exit 1; \
	fi

stop-backend:
	@port_pid=$$(lsof -ti :$(BACKEND_PORT) 2>/dev/null); \
	if [ -f $(PID_DIR)/backend.pid ]; then \
		pid=$$(cat $(PID_DIR)/backend.pid); \
		kill $$pid 2>/dev/null && echo "Backend stopped (PID $$pid from pidfile)."; \
		rm -f $(PID_DIR)/backend.pid; \
	elif [ -n "$$port_pid" ]; then \
		kill $$port_pid 2>/dev/null && echo "Backend stopped (PID $$port_pid on port $(BACKEND_PORT))."; \
	else \
		echo "Backend not running."; \
	fi; \
	sleep 1

stop-frontend:
	@port_pid=$$(lsof -ti :$(FRONTEND_PORT) 2>/dev/null); \
	if [ -f $(PID_DIR)/frontend.pid ]; then \
		pid=$$(cat $(PID_DIR)/frontend.pid); \
		kill $$pid 2>/dev/null && echo "Frontend stopped (PID $$pid from pidfile)."; \
		rm -f $(PID_DIR)/frontend.pid; \
	elif [ -n "$$port_pid" ]; then \
		kill $$port_pid 2>/dev/null && echo "Frontend stopped (PID $$port_pid on port $(FRONTEND_PORT))."; \
	else \
		echo "Frontend not running."; \
	fi; \
	sleep 1

stop: stop-backend stop-frontend
	@echo "All services stopped."

restart-backend: stop-backend start-backend

restart-frontend: stop-frontend start-frontend

restart: stop
	@sleep 2
	@$(MAKE) start-backend start-frontend
	@echo ""
	@echo "========================================"
	@echo "  Services restarted!"
	@echo "  Backend:  http://localhost:$(BACKEND_PORT)"
	@echo "  Frontend: http://localhost:$(FRONTEND_PORT)"
	@echo "========================================"

status:
	@echo "AI English Tutor — status:"
	@echo ""
	@echo "Backend (port $(BACKEND_PORT)):"
	@if curl -s http://localhost:$(BACKEND_PORT)/api/health >/dev/null 2>&1; then \
		pid=$$(lsof -ti :$(BACKEND_PORT) 2>/dev/null); \
		echo "  RUNNING (PID $$pid) — health OK"; \
	else \
		echo "  NOT RUNNING"; \
	fi
	@echo ""
	@echo "Frontend (port $(FRONTEND_PORT)):"
	@if curl -s http://localhost:$(FRONTEND_PORT)/ >/dev/null 2>&1; then \
		pid=$$(lsof -ti :$(FRONTEND_PORT) 2>/dev/null); \
		echo "  RUNNING (PID $$pid)"; \
	else \
		echo "  NOT RUNNING"; \
	fi
	@echo ""
	@echo "Ollama (port 11434):"
	@if curl -s http://localhost:11434/api/health >/dev/null 2>&1; then \
		echo "  RUNNING"; \
	else \
		echo "  NOT RUNNING — start with: ollama serve"; \
	fi

# ─── Tests ───
test:
	@export PATH="$$HOME/.local/bin:$$PATH"; \
	cd backend && uv run pytest -v

smoke:
	@export PATH="$$HOME/.local/bin:$$PATH"; \
	cd backend && uv run python ../scripts/smoke_test.py

test-all: test smoke

bench:
	@export PATH="$$HOME/.local/bin:$$PATH"; \
	cd backend && uv run python ../scripts/bench.py --base-url http://localhost:8000 --runs 5

# ─── Database migrations (Alembic) ───
db-upgrade:
	@export PATH="$$HOME/.local/bin:$$PATH"; \
	cd backend && uv run alembic upgrade head

db-downgrade:
	@export PATH="$$HOME/.local/bin:$$PATH"; \
	cd backend && uv run alembic downgrade base

db-revision:
	@export PATH="$$HOME/.local/bin:$$PATH"; \
	cd backend && uv run alembic revision --autogenerate -m "$(MESSAGE)"

db-current:
	@export PATH="$$HOME/.local/bin:$$PATH"; \
	cd backend && uv run alembic current

db-history:
	@export PATH="$$HOME/.local/bin:$$PATH"; \
	cd backend && uv run alembic history --indicate-current

db-check:
	@export PATH="$$HOME/.local/bin:$$PATH"; \
	cd backend && uv run alembic check

# ─── Cleanup ───
clean:
	find . -type d -name __pycache__ -exec rm -rf {} +
	rm -rf backend/.pytest_cache frontend/node_modules/.vite
	@echo "Cleaned build artifacts."