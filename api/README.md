# hackathon-mistral

FastAPI app with SQLite, bootstrapped with [uv](https://docs.astral.sh/uv/).

## Setup

```bash
uv sync
```

## Run

```bash
uv run python -m uvicorn main:app --reload
```

API: http://127.0.0.1:8000  
Docs: http://127.0.0.1:8000/docs

## Endpoints

- `GET /` — Hello message
- `GET /health` — Health check
- `POST /items` — Create item (body: `{"name": "..."}`)
- `GET /items` — List items
- `GET /items/{id}` — Get item by id

Database file: `app.db` (created on first request).
