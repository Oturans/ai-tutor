# Contributing

Thanks for your interest in contributing to AI English Tutor!

## Getting started

1. Fork the repository and clone it locally.
2. Install dependencies:

   ```bash
   make install
   ```

3. Run the app to verify your environment:

   ```bash
   make dev-backend   # terminal 1
   make dev-frontend  # terminal 2
   ```

   Open http://localhost:5173

## Development workflow

- Create a branch for your change: `git checkout -b feat/my-change`.
- Make focused, well-tested changes.
- Run the checks below before committing.
- Open a pull request against `master`.

## Checks

Backend:

```bash
cd backend
uv run pytest -q
uv run ruff check app tests
```

Frontend:

```bash
cd frontend
npm test
npm run lint
npm run build
```

Smoke test (requires a running backend and Ollama):

```bash
make smoke
```

## Code style

- **Python**: Ruff (line length 120, `E`, `F`, `I`, `W` rules). Run
  `uv run ruff check app tests` and `uv run ruff format app tests`.
- **TypeScript/React**: oxlint. Run `npm run lint`.
- Keep commits small and focused. Use conventional commit messages
  (e.g. `feat:`, `fix:`, `docs:`, `refactor:`).

## Documentation

- User-facing docs live in `docs/` (architecture, decisions, benchmark).
- Internal planning docs live in `docs/planning/`.
- All documentation is written in English.

## Reporting issues

Open a GitHub issue with a clear title and description. Include steps to
reproduce, expected vs actual behavior, and relevant logs if possible.
