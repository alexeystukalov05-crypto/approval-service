# approval-service

Backend service for content approval workflows. Accepts approval requests, tracks their lifecycle, and records a full audit trail of every decision.

---

## Quick Start (SQLite — no Docker needed)

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
alembic upgrade head
uvicorn app.main:app --reload
```

API docs: http://localhost:8000/docs

---

## Quick Start (Docker + PostgreSQL)

```bash
docker compose up --build
```

Service available at http://localhost:8000

---

## Running Tests

```bash
pip install -r requirements.txt   # if not already installed
pytest -v
```

All 20 tests should pass.

---

## Authentication (Stub)

For local development, pass these HTTP headers with every request:

| Header | Description | Example |
|--------|-------------|---------|
| `X-Auth-User` | Authenticated user ID | `usr_123` |
| `X-Auth-Permissions` | Comma-separated permissions | `approval:read,approval:create` |

**Available permissions:**

| Permission | Grants access to |
|------------|-----------------|
| `approval:read` | GET endpoints |
| `approval:create` | POST (create) |
| `approval:decide` | approve / reject |
| `approval:cancel` | cancel |

The workspace is taken from the URL path (`/workspaces/{workspace_id}/...`).

### Example cURL

```bash
# Create a request
curl -X POST http://localhost:8000/api/v1/workspaces/ws_123/approval-requests \
  -H "Content-Type: application/json" \
  -H "X-Auth-User: usr_1" \
  -H "X-Auth-Permissions: approval:read,approval:create" \
  -d '{
    "source_type": "publication",
    "source_id": "pub_123",
    "title": "Instagram reel draft",
    "description": "Needs final approval",
    "reviewer_user_ids": ["usr_1", "usr_2"]
  }'

# Approve
curl -X POST http://localhost:8000/api/v1/workspaces/ws_123/approval-requests/{id}/approve \
  -H "Content-Type: application/json" \
  -H "X-Auth-User: usr_reviewer" \
  -H "X-Auth-Permissions: approval:read,approval:decide" \
  -d '{"comment": "Looks great!"}'
```

### Idempotency

Pass `Idempotency-Key: <uuid>` header on POST create. Repeating the same key within the same workspace returns the original request without creating a duplicate.

---

## API Reference

| Method | Path | Permission |
|--------|------|------------|
| GET | `/health` | — |
| GET | `/ready` | — |
| POST | `/api/v1/workspaces/{workspace_id}/approval-requests` | `approval:create` |
| GET | `/api/v1/workspaces/{workspace_id}/approval-requests` | `approval:read` |
| GET | `/api/v1/workspaces/{workspace_id}/approval-requests/{id}` | `approval:read` |
| POST | `.../approval-requests/{id}/approve` | `approval:decide` |
| POST | `.../approval-requests/{id}/reject` | `approval:decide` |
| POST | `.../approval-requests/{id}/cancel` | `approval:cancel` |

Full interactive docs: http://localhost:8000/docs
