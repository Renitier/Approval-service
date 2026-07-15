import enum


class SourceType(str, enum.Enum):
    publication = "publication"
    scenario = "scenario"
    edit = "edit"
    external = "external"


class ApprovalStatus(str, enum.Enum):
    pending = "pending"
    approved = "approved"
    rejected = "rejected"
    cancelled = "cancelled"


class AuditAction(str, enum.Enum):
    created = "created"
    approved = "approved"
    rejected = "rejected"
    cancelled = "cancelled"


class OutboxEventType(str, enum.Enum):
    approval_request_created = "approval_request.created"
    approval_request_approved = "approval_request.approved"
    approval_request_rejected = "approval_request.rejected"
    approval_request_cancelled = "approval_request.cancelled"
