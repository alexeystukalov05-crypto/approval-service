from typing import Optional

from fastapi import APIRouter, Depends, Header, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import AuthContext, get_auth, require
from app.database import get_db
from app.schemas import (
    ApprovalRequestCreate, ApprovalRequestOut, ApprovalRequestListOut,
    ApproveBody, RejectBody, CancelBody,
)
from app.services import approval_service as svc

router = APIRouter(tags=["approvals"])

PREFIX = "/workspaces/{workspace_id}/approval-requests"


@router.post(
    PREFIX,
    response_model=ApprovalRequestOut,
    status_code=status.HTTP_201_CREATED,
    summary="Create approval request",
)
async def create(
    workspace_id: str,
    body: ApprovalRequestCreate,
    idempotency_key: Optional[str] = Header(None, alias="Idempotency-Key"),
    db: AsyncSession = Depends(get_db),
    auth: AuthContext = Depends(get_auth),
) -> ApprovalRequestOut:
    require(auth, "approval:create")
    req = await svc.create_request(db, workspace_id, body, auth.user_id, idempotency_key)
    return ApprovalRequestOut.model_validate(req)


@router.get(
    PREFIX,
    response_model=ApprovalRequestListOut,
    summary="List approval requests in workspace",
)
async def list_requests(
    workspace_id: str,
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
    auth: AuthContext = Depends(get_auth),
) -> ApprovalRequestListOut:
    require(auth, "approval:read")
    items, total = await svc.list_requests(db, workspace_id, offset, limit)
    return ApprovalRequestListOut(
        items=[ApprovalRequestOut.model_validate(r) for r in items],
        total=total,
    )


@router.get(
    PREFIX + "/{request_id}",
    response_model=ApprovalRequestOut,
    summary="Get single approval request",
)
async def get_one(
    workspace_id: str,
    request_id: str,
    db: AsyncSession = Depends(get_db),
    auth: AuthContext = Depends(get_auth),
) -> ApprovalRequestOut:
    require(auth, "approval:read")
    req = await svc.get_request(db, workspace_id, request_id)
    return ApprovalRequestOut.model_validate(req)


@router.post(
    PREFIX + "/{request_id}/approve",
    response_model=ApprovalRequestOut,
    summary="Approve a request",
)
async def approve(
    workspace_id: str,
    request_id: str,
    body: ApproveBody,
    db: AsyncSession = Depends(get_db),
    auth: AuthContext = Depends(get_auth),
) -> ApprovalRequestOut:
    require(auth, "approval:decide")
    req = await svc.approve_request(db, workspace_id, request_id, body, auth.user_id)
    return ApprovalRequestOut.model_validate(req)


@router.post(
    PREFIX + "/{request_id}/reject",
    response_model=ApprovalRequestOut,
    summary="Reject a request",
)
async def reject(
    workspace_id: str,
    request_id: str,
    body: RejectBody,
    db: AsyncSession = Depends(get_db),
    auth: AuthContext = Depends(get_auth),
) -> ApprovalRequestOut:
    require(auth, "approval:decide")
    req = await svc.reject_request(db, workspace_id, request_id, body, auth.user_id)
    return ApprovalRequestOut.model_validate(req)


@router.post(
    PREFIX + "/{request_id}/cancel",
    response_model=ApprovalRequestOut,
    summary="Cancel a request",
)
async def cancel(
    workspace_id: str,
    request_id: str,
    body: CancelBody,
    db: AsyncSession = Depends(get_db),
    auth: AuthContext = Depends(get_auth),
) -> ApprovalRequestOut:
    require(auth, "approval:cancel")
    req = await svc.cancel_request(db, workspace_id, request_id, body, auth.user_id)
    return ApprovalRequestOut.model_validate(req)
