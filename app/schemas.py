from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel

from app.enums import ApprovalStatus, AuditAction, SourceType


class ApiModel(BaseModel):
    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
        from_attributes=True,
    )


class CreateApprovalRequest(ApiModel):
    source_type: SourceType
    source_id: str = Field(min_length=1, max_length=128)
    title: str = Field(min_length=1, max_length=512)
    description: str | None = Field(default=None, max_length=4096)
    reviewer_user_ids: list[str] = Field(min_length=1)


class ApproveRequest(ApiModel):
    comment: str | None = Field(default=None, max_length=4096)


class RejectRequest(ApiModel):
    reason: str = Field(min_length=1, max_length=4096)


class CancelRequest(ApiModel):
    reason: str = Field(min_length=1, max_length=4096)


class ReviewerResponse(ApiModel):
    reviewer_user_id: str


class AuditEntryResponse(ApiModel):
    id: str
    action: AuditAction
    actor_user_id: str
    details: str | None
    created_at: datetime


class ApprovalRequestResponse(ApiModel):
    id: str
    workspace_id: str
    source_type: SourceType
    source_id: str
    title: str
    description: str | None
    status: ApprovalStatus
    created_by_user_id: str
    reviewers: list[ReviewerResponse]
    audit_trail: list[AuditEntryResponse]
    created_at: datetime
    updated_at: datetime


class ApprovalRequestListItem(ApiModel):
    id: str
    workspace_id: str
    source_type: SourceType
    source_id: str
    title: str
    status: ApprovalStatus
    created_by_user_id: str
    created_at: datetime
    updated_at: datetime


class ApprovalRequestListResponse(ApiModel):
    items: list[ApprovalRequestListItem]
    total: int


class HealthResponse(ApiModel):
    status: str


class ReadyResponse(ApiModel):
    status: str
    database: str
