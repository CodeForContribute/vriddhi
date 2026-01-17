# Repository Guidelines

## Project Structure & Module Organization

- `src/tensor_portfolio/`: Python backend (FastAPI) and core math/finance modules.
  - `api/`: routes, schemas, middleware
  - `core/`: tensor-network optimization (MPS/MPO/DMRG)
  - `risk/`, `tax/`, `execution/`, `services/`, `workers/`: domain modules and Celery tasks
- `tests/`: backend tests (`unit/`, `integration/`, plus `load/` for k6).
- `alembic/` + `alembic.ini`: database migrations.
- `frontend/`: Next.js 14 app (`src/app/`, `src/components/`, `src/lib/`, `tests/`).
- `docker-compose*.yml`, `Dockerfile.api`, `Dockerfile.worker`: local/dev/prod containers.
- `android/`, `ios/`, `k8s/`, `monitoring/`, `nginx/`, `docs/`: platform + deployment/supporting assets.

## Build, Test, and Development Commands

- **Docker (recommended):** `cp .env.example .env` then `docker-compose up -d` (add `--profile frontend` / `--profile dev` as needed).
- **Backend (local):** `pip install -e ".[dev]"` then `alembic upgrade head` then `uvicorn tensor_portfolio.api.main:app --reload --port 8000`.
- **Worker:** `celery -A tensor_portfolio.workers.celery_app worker --loglevel=info`.
- **Frontend:** `cd frontend && npm ci && npm run dev` (build with `npm run build`).
- **Lint/type checks:** `pre-commit run -a` (or `ruff check src/ tests/`, `ruff format`, `mypy src/`; frontend: `npm run lint`, `npm run type-check`).

## Coding Style & Naming Conventions

- **Python:** 4-space indent, type hints expected (mypy is strict); line length is 100 (`pyproject.toml`); format/lint via Ruff.
- **TypeScript/Next.js:** `strict: true`; use the `@/*` import alias; React components in `PascalCase`, hooks `useThing`; keep server/client boundaries explicit in `src/app/`.

## Testing Guidelines

- **Backend:** `pytest` (paths: `tests/unit/`, `tests/integration/`; files `test_*.py`). Coverage is enabled by default in `pyproject.toml`.
- **Frontend:** `npm run test` (Jest; `frontend/tests/**/*.test.tsx`) and `npm run test:e2e` (Playwright; `frontend/tests/e2e/*.spec.ts`).
- **Load tests:** `./tests/load/run_tests.sh quick local` (requires `k6`).

## Commit & Pull Request Guidelines

- **Commits:** history is mostly free-form; prefer Conventional Commits going forward (e.g., `feat: add broker sync`, `fix: handle empty holdings`). Pre-commit includes a Commitizen hook and blocks direct commits to `main`/`master`.
- **PRs:** include a clear description, testing notes, and screenshots for UI changes; call out migrations/env var changes and update docs when behavior changes.

## Security & Configuration Tips

- Use `.env` locally; do not commit secrets. Follow `SECURITY.md` for vulnerability reporting and security expectations.

