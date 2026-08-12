SHELL := /bin/bash
PYTHON_VER := 3.12
PYTHON_BIN := /usr/local/opt/python@$(PYTHON_VER)/bin/python$(PYTHON_VER)
VENV_DIR := backend/.venv
FRONTEND_DIR := frontend

.PHONY: setup install install-system install-python install-uv install-ffmpeg install-ollama install-ollama-models install-backend install-frontend download-stt-model download-tts-model dev dev-backend dev-frontend test test-all smoke clean help

help:
	@echo "AI English Tutor — available targets:"
	@echo ""
	@echo "  make setup         — full setup: system deps + Python + models + frontend, then run"
	@echo "  make install       — install backend + frontend dependencies (assumes system deps ready)"
	@echo "  make dev           — start both backend and frontend in parallel"
	@echo "  make dev-backend   — start backend only (http://localhost:8000)"
	@echo "  make dev-frontend  — start frontend only (http://localhost:5173)"
	@echo "  make test          — run backend unit tests"
	@echo "  make smoke         — run smoke test (auto-starts backend on port 8011)"
	@echo "  make test-all      — unit tests + smoke test"
	@echo "  make clean         — remove build artifacts"
	@echo "  make help          — show this help"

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

# ─── Run in development mode ───
dev: dev-backend dev-frontend

dev-backend:
	@export PATH="$$HOME/.local/bin:$$PATH"; \
	echo "Starting backend on http://localhost:8000 …"; \
	cd backend && uv run uvicorn app.main:app --reload --port 8000

dev-frontend:
	@echo "Starting frontend on http://localhost:5173 …"; \
	cd $(FRONTEND_DIR) && npm run dev

# ─── Tests ───
test:
	@export PATH="$$HOME/.local/bin:$$PATH"; \
	cd backend && uv run pytest -v

smoke:
	@export PATH="$$HOME/.local/bin:$$PATH"; \
	cd backend && uv run python ../scripts/smoke_test.py

test-all: test smoke

# ─── Cleanup ───
clean:
	find . -type d -name __pycache__ -exec rm -rf {} +
	rm -rf backend/.pytest_cache frontend/node_modules/.vite
	@echo "Cleaned build artifacts."