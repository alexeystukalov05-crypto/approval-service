import pytest
from httpx import AsyncClient

from tests.conftest import AUTH_ALL, AUTH_READ, AUTH_CREATE

pytestmark = pytest.mark.asyncio

WS = "ws_abc"
BASE = f"/api/v1/workspaces/{WS}/approval-requests"

PAYLOAD = {
    "source_type": "publication",
    "source_id": "pub_123",
    "title": "Instagram reel draft",
    "description": "Needs final approval",
    "reviewer_user_ids": ["usr_1", "usr_2"],
}


# ── HEALTH ────────────────────────────────────────────────────────────

async def test_health(client: AsyncClient):
    r = await client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


async def test_ready(client: AsyncClient):
    r = await client.get("/ready")
    assert r.status_code == 200
    assert r.json()["status"] == "ready"


# ── CREATE ────────────────────────────────────────────────────────────

async def test_create_approval_request(client: AsyncClient):
    r = await client.post(BASE, json=PAYLOAD, headers=AUTH_ALL)
    assert r.status_code == 201
    data = r.json()
    assert data["status"] == "pending"
    assert data["workspace_id"] == WS
    assert data["source_id"] == "pub_123"
    assert data["created_by"] == "usr_tester"
    assert len(data["events"]) == 1
    assert data["events"][0]["action"] == "created"


async def test_create_requires_permission(client: AsyncClient):
    r = await client.post(BASE, json=PAYLOAD, headers=AUTH_READ)
    assert r.status_code == 403


async def test_create_requires_auth(client: AsyncClient):
    r = await client.post(BASE, json=PAYLOAD)
    assert r.status_code == 422  # missing required headers


# ── IDEMPOTENCY ───────────────────────────────────────────────────────

async def test_idempotency_same_key_returns_same_request(client: AsyncClient):
    headers = {**AUTH_ALL, "Idempotency-Key": "idem-key-001"}
    r1 = await client.post(BASE, json=PAYLOAD, headers=headers)
    r2 = await client.post(BASE, json=PAYLOAD, headers=headers)
    assert r1.status_code == 201
    assert r2.status_code == 201
    assert r1.json()["id"] == r2.json()["id"]


async def test_idempotency_different_keys_create_two_requests(client: AsyncClient):
    r1 = await client.post(BASE, json=PAYLOAD, headers={**AUTH_ALL, "Idempotency-Key": "key-A"})
    r2 = await client.post(BASE, json=PAYLOAD, headers={**AUTH_ALL, "Idempotency-Key": "key-B"})
    assert r1.json()["id"] != r2.json()["id"]


# ── LIST ──────────────────────────────────────────────────────────────

async def test_list_requests(client: AsyncClient):
    await client.post(BASE, json=PAYLOAD, headers=AUTH_ALL)
    await client.post(BASE, json={**PAYLOAD, "title": "second"}, headers=AUTH_ALL)
    r = await client.get(BASE, headers=AUTH_ALL)
    assert r.status_code == 200
    data = r.json()
    assert data["total"] == 2
    assert len(data["items"]) == 2


async def test_list_requires_permission(client: AsyncClient):
    # Use headers with only create permission (no read)
    headers = {"X-Auth-User": "usr_tester", "X-Auth-Permissions": "approval:create"}
    r = await client.get(BASE, headers=headers)
    assert r.status_code == 403


# ── GET ONE ───────────────────────────────────────────────────────────

async def test_get_one(client: AsyncClient):
    r = await client.post(BASE, json=PAYLOAD, headers=AUTH_ALL)
    req_id = r.json()["id"]
    r2 = await client.get(f"{BASE}/{req_id}", headers=AUTH_ALL)
    assert r2.status_code == 200
    assert r2.json()["id"] == req_id


async def test_get_one_not_found(client: AsyncClient):
    r = await client.get(f"{BASE}/nonexistent-id", headers=AUTH_ALL)
    assert r.status_code == 404


# ── WORKSPACE ISOLATION ───────────────────────────────────────────────

async def test_workspace_isolation(client: AsyncClient):
    r = await client.post(BASE, json=PAYLOAD, headers=AUTH_ALL)
    req_id = r.json()["id"]

    other_base = "/api/v1/workspaces/ws_other/approval-requests"
    r2 = await client.get(f"{other_base}/{req_id}", headers=AUTH_ALL)
    assert r2.status_code == 404

    r3 = await client.get(other_base, headers=AUTH_ALL)
    assert r3.json()["total"] == 0


# ── APPROVE ───────────────────────────────────────────────────────────

async def test_approve_request(client: AsyncClient):
    r = await client.post(BASE, json=PAYLOAD, headers=AUTH_ALL)
    req_id = r.json()["id"]

    r2 = await client.post(f"{BASE}/{req_id}/approve", json={"comment": "LGTM"}, headers=AUTH_ALL)
    assert r2.status_code == 200
    data = r2.json()
    assert data["status"] == "approved"
    actions = [e["action"] for e in data["events"]]
    assert "approved" in actions
    approved_event = next(e for e in data["events"] if e["action"] == "approved")
    assert approved_event["comment"] == "LGTM"


async def test_approve_requires_decide_permission(client: AsyncClient):
    r = await client.post(BASE, json=PAYLOAD, headers=AUTH_ALL)
    req_id = r.json()["id"]
    r2 = await client.post(f"{BASE}/{req_id}/approve", json={}, headers=AUTH_CREATE)
    assert r2.status_code == 403


# ── REJECT ────────────────────────────────────────────────────────────

async def test_reject_request(client: AsyncClient):
    r = await client.post(BASE, json=PAYLOAD, headers=AUTH_ALL)
    req_id = r.json()["id"]

    r2 = await client.post(f"{BASE}/{req_id}/reject", json={"reason": "Brand tone is wrong"}, headers=AUTH_ALL)
    assert r2.status_code == 200
    data = r2.json()
    assert data["status"] == "rejected"
    rejected_event = next(e for e in data["events"] if e["action"] == "rejected")
    assert rejected_event["reason"] == "Brand tone is wrong"


# ── CANCEL ────────────────────────────────────────────────────────────

async def test_cancel_request(client: AsyncClient):
    r = await client.post(BASE, json=PAYLOAD, headers=AUTH_ALL)
    req_id = r.json()["id"]

    r2 = await client.post(f"{BASE}/{req_id}/cancel", json={"reason": "Draft was removed"}, headers=AUTH_ALL)
    assert r2.status_code == 200
    assert r2.json()["status"] == "cancelled"


# ── STATE MACHINE ─────────────────────────────────────────────────────

async def test_cannot_approve_after_rejection(client: AsyncClient):
    r = await client.post(BASE, json=PAYLOAD, headers=AUTH_ALL)
    req_id = r.json()["id"]

    await client.post(f"{BASE}/{req_id}/reject", json={"reason": "Nope"}, headers=AUTH_ALL)
    r2 = await client.post(f"{BASE}/{req_id}/approve", json={}, headers=AUTH_ALL)
    assert r2.status_code == 409


async def test_cannot_reject_after_approval(client: AsyncClient):
    r = await client.post(BASE, json=PAYLOAD, headers=AUTH_ALL)
    req_id = r.json()["id"]

    await client.post(f"{BASE}/{req_id}/approve", json={}, headers=AUTH_ALL)
    r2 = await client.post(f"{BASE}/{req_id}/reject", json={"reason": "Late"}, headers=AUTH_ALL)
    assert r2.status_code == 409


async def test_cannot_cancel_after_cancel(client: AsyncClient):
    r = await client.post(BASE, json=PAYLOAD, headers=AUTH_ALL)
    req_id = r.json()["id"]

    await client.post(f"{BASE}/{req_id}/cancel", json={"reason": "x"}, headers=AUTH_ALL)
    r2 = await client.post(f"{BASE}/{req_id}/cancel", json={"reason": "again"}, headers=AUTH_ALL)
    assert r2.status_code == 409


async def test_cannot_approve_after_cancel(client: AsyncClient):
    r = await client.post(BASE, json=PAYLOAD, headers=AUTH_ALL)
    req_id = r.json()["id"]

    await client.post(f"{BASE}/{req_id}/cancel", json={"reason": "removed"}, headers=AUTH_ALL)
    r2 = await client.post(f"{BASE}/{req_id}/approve", json={}, headers=AUTH_ALL)
    assert r2.status_code == 409


# ── AUDIT TRAIL ───────────────────────────────────────────────────────

async def test_audit_trail_full_lifecycle(client: AsyncClient):
    r = await client.post(BASE, json=PAYLOAD, headers=AUTH_ALL)
    req_id = r.json()["id"]

    await client.post(f"{BASE}/{req_id}/approve", json={"comment": "All good"}, headers=AUTH_ALL)
    r2 = await client.get(f"{BASE}/{req_id}", headers=AUTH_ALL)
    events = r2.json()["events"]

    assert len(events) == 2
    assert events[0]["action"] == "created"
    assert events[1]["action"] == "approved"
    assert events[1]["actor_user_id"] == "usr_tester"
    assert events[1]["comment"] == "All good"
