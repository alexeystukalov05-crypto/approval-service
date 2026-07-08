from datetime import datetime, timezone
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models import ApprovalRequest, ApprovalEvent, ApprovalStatus, FINAL_STATUSES
from app.schemas import ApprovalRequestCreate, ApproveBody, RejectBody, CancelBody
from app.events import publisher


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


async def create_request(
    db: AsyncSession,
    workspace_id: str,
    body: ApprovalRequestCreate,
    created_by: str,
    idempotency_key: Optional[str],
) -> ApprovalRequest:
    # Idempotency — return existing if same key already used in this workspace
    if idempotency_key:
        existing = await db.scalar(
            select(ApprovalRequest)
            .where(
                ApprovalRequest.workspace_id == workspace_id,
                ApprovalRequest.idempotency_key == idempotency_key,
            )
            .options(selectinload(ApprovalRequest.events))
        )
        if existing:
            return existing

    req = ApprovalRequest(
        workspace_id=workspace_id,
        source_type=body.source_type.value,
        source_id=body.source_id,
        title=body.title,
        description=body.description,
        reviewer_user_ids=body.reviewer_user_ids,
        status=ApprovalStatus.pending.value,
        created_by=created_by,
        idempotency_key=idempotency_key,
    )
    db.add(req)
    await db.flush()  # get the id before adding event

    event = ApprovalEvent(
        request_id=req.id,
        action="created",
        actor_user_id=created_by,
    )
    db.add(event)
    await db.flush()
    await db.refresh(req, ["events"])

    publisher.emit_created(
        request_id=req.id,
        workspace_id=workspace_id,
        source_type=req.source_type,
        source_id=req.source_id,
        title=req.title,
        created_by=created_by,
    )

    return req


async def list_requests(
    db: AsyncSession,
    workspace_id: str,
    offset: int = 0,
    limit: int = 50,
) -> tuple[list[ApprovalRequest], int]:
    base = select(ApprovalRequest).where(ApprovalRequest.workspace_id == workspace_id)

    total = await db.scalar(
        select(func.count()).select_from(base.subquery())
    )

    rows = await db.scalars(
        base.options(selectinload(ApprovalRequest.events))
        .order_by(ApprovalRequest.created_at.desc())
        .offset(offset)
        .limit(limit)
    )
    return list(rows), total or 0


async def get_request(
    db: AsyncSession,
    workspace_id: str,
    request_id: str,
) -> ApprovalRequest:
    req = await db.scalar(
        select(ApprovalRequest)
        .where(
            ApprovalRequest.id == request_id,
            ApprovalRequest.workspace_id == workspace_id,
        )
        .options(selectinload(ApprovalRequest.events))
    )
    if req is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Approval request not found")
    return req


async def _assert_pending(req: ApprovalRequest) -> None:
    if req.status in {s.value for s in FINAL_STATUSES}:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot change request with final status '{req.status}'",
        )


async def approve_request(
    db: AsyncSession,
    workspace_id: str,
    request_id: str,
    body: ApproveBody,
    actor_user_id: str,
) -> ApprovalRequest:
    req = await get_request(db, workspace_id, request_id)
    await _assert_pending(req)

    req.status = ApprovalStatus.approved.value
    req.updated_at = _utcnow()

    event = ApprovalEvent(
        request_id=req.id,
        action="approved",
        actor_user_id=actor_user_id,
        comment=body.comment,
    )
    db.add(event)
    await db.flush()
    await db.refresh(req, ["events"])

    publisher.emit_decided(req.id, workspace_id, "approved", actor_user_id)
    return req


async def reject_request(
    db: AsyncSession,
    workspace_id: str,
    request_id: str,
    body: RejectBody,
    actor_user_id: str,
) -> ApprovalRequest:
    req = await get_request(db, workspace_id, request_id)
    await _assert_pending(req)

    req.status = ApprovalStatus.rejected.value
    req.updated_at = _utcnow()

    event = ApprovalEvent(
        request_id=req.id,
        action="rejected",
        actor_user_id=actor_user_id,
        reason=body.reason,
    )
    db.add(event)
    await db.flush()
    await db.refresh(req, ["events"])

    publisher.emit_decided(req.id, workspace_id, "rejected", actor_user_id)
    return req


async def cancel_request(
    db: AsyncSession,
    workspace_id: str,
    request_id: str,
    body: CancelBody,
    actor_user_id: str,
) -> ApprovalRequest:
    req = await get_request(db, workspace_id, request_id)
    await _assert_pending(req)

    req.status = ApprovalStatus.cancelled.value
    req.updated_at = _utcnow()

    event = ApprovalEvent(
        request_id=req.id,
        action="cancelled",
        actor_user_id=actor_user_id,
        reason=body.reason,
    )
    db.add(event)
    await db.flush()
    await db.refresh(req, ["events"])

    publisher.emit_decided(req.id, workspace_id, "cancelled", actor_user_id)
    return req
