from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field

from app.models import SourceType, ApprovalStatus


# ── REQUEST BODIES ──────────────────────────────────────────────────

class ApprovalRequestCreate(BaseModel):
    source_type: SourceType
    source_id: str = Field(..., min_length=1, max_length=255)
    title: str = Field(..., min_length=1, max_length=500)
    description: Optional[str] = None
    reviewer_user_ids: list[str] = Field(default_factory=list)


class ApproveBody(BaseModel):
    comment: Optional[str] = None


class RejectBody(BaseModel):
    reason: str = Field(..., min_length=1)


class CancelBody(BaseModel):
    reason: str = Field(..., min_length=1)


# ── RESPONSE SCHEMAS ─────────────────────────────────────────────────

class ApprovalEventOut(BaseModel):
    id: str
    action: str
    actor_user_id: str
    comment: Optional[str] = None
    reason: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class ApprovalRequestOut(BaseModel):
    id: str
    workspace_id: str
    source_type: str
    source_id: str
    title: str
    description: Optional[str] = None
    reviewer_user_ids: list[str]
    status: str
    created_by: str
    created_at: datetime
    updated_at: datetime
    events: list[ApprovalEventOut] = []

    model_config = {"from_attributes": True}


class ApprovalRequestListOut(BaseModel):
    items: list[ApprovalRequestOut]
    total: int


# ── ERROR SCHEMA ─────────────────────────────────────────────────────

class ErrorOut(BaseModel):
    detail: str
    code: Optional[str] = None
