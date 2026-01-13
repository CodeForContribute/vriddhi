# Running the Application

## Quick Start with Docker (Recommended)

```bash
docker-compose up -d
```
- Backend API: http://localhost:8000
- Frontend: http://localhost:3000

---

## Manual Setup

### Backend (FastAPI)

```bash
# From project root
source venv/bin/activate  # or: python -m venv venv && source venv/bin/activate
pip install -e ".[dev]"
uvicorn tensor_portfolio.api.main:app --reload --port 8000
```

### Frontend (Next.js)

```bash
cd frontend
npm install
npm run dev
```

### Celery Worker (Background Jobs)

```bash
source venv/bin/activate
celery -A tensor_portfolio.workers.celery_app worker --loglevel=info
```

---

## Services

| Service | URL |
|---------|-----|
| Backend API | http://localhost:8000 |
| API Docs (Swagger) | http://localhost:8000/docs |
| Frontend | http://localhost:3000 |
