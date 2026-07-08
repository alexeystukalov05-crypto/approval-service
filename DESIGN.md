# DESIGN.md — approval-service

## Data Model

### `approval_requests`

| Column | Type | Notes |
|--------|------|-------|
| `id` | UUID (string) | Primary key |
| `workspace_id` | string | Partition key; all queries filter by this |
| `source_type` | enum | `publication`, `scenario`, `edit`, `external` |
| `source_id` | string | External reference — not validated here |
| `title` | string | Human-readable label |
| `description` | text | Optional detail |
| `reviewer_user_ids` | JSON array | External user references |
| `status` | enum | `pending` → `approved` / `rejected` / `cancelled` |
| `created_by` | string | User ID from auth context |
| `idempotency_key` | string (nullable) | Unique per workspace; used for dedup |
| `created_at` | datetime (UTC) | Immutable |
| `updated_at` | datetime (UTC) | Updated on every status change |

### `approval_events`

Each row is an immutable record of a single action. This is the audit trail.

| Column | Type | Notes |
|--------|------|-------|
| `id` | UUID | Primary key |
| `request_id` | UUID FK | Parent request |
| `action` | string | `created`, `approved`, `rejected`, `cancelled` |
| `actor_user_id` | string | Who performed the action |
| `comment` | text | For approve |
| `reason` | text | For reject / cancel |
| `created_at` | datetime (UTC) | Immutable |

---

## Service Boundaries

`approval-service` owns only approval workflow state. It does **not**:
- Validate that `source_id` exists in another service
- Validate that `reviewer_user_ids` are real users
- Enforce review quorum (single approve/reject is sufficient)
- Send notifications

External IDs (`source_id`, `reviewer_user_ids`, `workspace_id`) are treated as opaque strings. Integration is via events.

---

## State Machine

```
            ┌─────────────────────────────┐
            │                             │
     POST /approve              ┌─────────▼──────────┐
  ──────────────────────►       │      APPROVED       │  (final)
                                └────────────────────-┘
  ┌──────────┐
  │ PENDING  │
  └──────────┘
     POST /reject               ┌─────────────────────┐
  ──────────────────────►       │      REJECTED        │  (final)
                                └─────────────────────┘

     POST /cancel               ┌─────────────────────┐
  ──────────────────────►       │      CANCELLED       │  (final)
                                └─────────────────────┘
```

Any attempt to transition from a final state returns **409 Conflict**.

---

## Idempotency

Client sends `Idempotency-Key: <uuid>` header on POST create.  
The key is stored with the request and is unique per `(workspace_id, idempotency_key)`.  
A repeated request with the same key returns the existing record — no duplicate is created.  
Keys without a value are treated as "no idempotency" and create a new record each time.

---

## Events / Integration

Events are currently logged to stdout as structured JSON. The publisher module (`app/events/publisher.py`) has a single `_publish(event_type, payload)` function that can be swapped for any broker (Kafka, RabbitMQ, SNS, etc.) without changing calling code.

**Events emitted:**

| Event | When |
|-------|------|
| `approval_request.created` | Request created |
| `approval_request.approved` | Approved |
| `approval_request.rejected` | Rejected |
| `approval_request.cancelled` | Cancelled |

**Security:** events contain only IDs and action metadata. No emails, tokens, signed URLs, storage keys, or raw provider payloads are included.

---

## Known Compromises

1. **Single reviewer decides.** The first `/approve` or `/reject` closes the request. A quorum/multi-reviewer flow would require a separate vote table and a configurable threshold.

2. **No pagination cursor.** List endpoint uses offset/limit. For large datasets a cursor-based approach (keyset pagination on `created_at + id`) would be preferable.

3. **Auth stub.** The current stub trusts all headers. Production would verify a signed JWT and check workspace membership against an auth service.

4. **SQLite in dev.** SQLite doesn't support all PostgreSQL features (e.g., `FOR UPDATE SKIP LOCKED`). The concurrent idempotency protection relies on the unique constraint, which works on both, but a production deployment should use PostgreSQL.
