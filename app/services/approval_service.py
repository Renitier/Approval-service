import json
from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.enums import ApprovalStatus, AuditAction, OutboxEventType
from app.models import ApprovalAuditEntry, ApprovalRequest, ApprovalRequestReviewer, OutboxEvent
from app.schemas import (
    ApprovalRequestListItem,
    ApprovalRequestResponse,
    CreateApprovalRequest,
)


class ApprovalService:
    FINAL_STATUSES = {
        ApprovalStatus.approved,
        ApprovalStatus.rejected,
        ApprovalStatus.cancelled,
    }
    FINAL_STATUS_VALUES = {status.value for status in FINAL_STATUSES}

    def __init__(self, db: Session):
        self.db = db

    def create_request(
        self,
        *,
        workspace_id: str,
        user_id: str,
        payload: CreateApprovalRequest,
        idempotency_key: str | None,
    ) -> ApprovalRequest:
        if idempotency_key:
            existing = self._get_by_idempotency_key(workspace_id, idempotency_key)
            if existing:
                return existing

        request = ApprovalRequest(
            workspace_id=workspace_id,
            source_type=payload.source_type,
            source_id=payload.source_id,
            title=payload.title,
            description=payload.description,
            status=ApprovalStatus.pending,
            created_by_user_id=user_id,
            idempotency_key=idempotency_key,
        )
        self.db.add(request)
        self.db.flush()

        for reviewer_id in dict.fromkeys(payload.reviewer_user_ids):
            self.db.add(
                ApprovalRequestReviewer(
                    request_id=request.id,
                    reviewer_user_id=reviewer_id,
                )
            )

        self._add_audit(
            request_id=request.id,
            action=AuditAction.created,
            actor_user_id=user_id,
            details=json.dumps({"title": payload.title, "source_id": payload.source_id}),
        )
        self._enqueue_event(
            event_type=OutboxEventType.approval_request_created,
            request=request,
            payload={
                "request_id": request.id,
                "source_type": request.source_type.value,
                "source_id": request.source_id,
                "title": request.title,
                "reviewer_user_ids": payload.reviewer_user_ids,
            },
        )
        self.db.commit()
        self.db.refresh(request)
        return self.get_request(workspace_id, request.id)

    def list_requests(self, workspace_id: str) -> tuple[list[ApprovalRequest], int]:
        stmt = (
            select(ApprovalRequest)
            .where(ApprovalRequest.workspace_id == workspace_id)
            .order_by(ApprovalRequest.created_at.desc())
        )
        items = list(self.db.scalars(stmt).all())
        return items, len(items)

    def get_request(self, workspace_id: str, request_id: str) -> ApprovalRequest:
        request = self._load_request(request_id)
        if request is None or request.workspace_id != workspace_id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Approval request not found")
        return request

    def approve(self, *, workspace_id: str, request_id: str, user_id: str, comment: str | None) -> ApprovalRequest:
        request = self.get_request(workspace_id, request_id)
        self._ensure_pending(request)
        request.status = ApprovalStatus.approved
        self._add_audit(
            request_id=request.id,
            action=AuditAction.approved,
            actor_user_id=user_id,
            details=json.dumps({"comment": comment}) if comment else None,
        )
        self._enqueue_event(
            event_type=OutboxEventType.approval_request_approved,
            request=request,
            payload={"request_id": request.id, "comment": comment},
        )
        self.db.commit()
        return self.get_request(workspace_id, request_id)

    def reject(self, *, workspace_id: str, request_id: str, user_id: str, reason: str) -> ApprovalRequest:
        request = self.get_request(workspace_id, request_id)
        self._ensure_pending(request)
        request.status = ApprovalStatus.rejected
        self._add_audit(
            request_id=request.id,
            action=AuditAction.rejected,
            actor_user_id=user_id,
            details=json.dumps({"reason": reason}),
        )
        self._enqueue_event(
            event_type=OutboxEventType.approval_request_rejected,
            request=request,
            payload={"request_id": request.id, "reason": reason},
        )
        self.db.commit()
        return self.get_request(workspace_id, request_id)

    def cancel(self, *, workspace_id: str, request_id: str, user_id: str, reason: str) -> ApprovalRequest:
        request = self.get_request(workspace_id, request_id)
        self._ensure_pending(request)
        request.status = ApprovalStatus.cancelled
        self._add_audit(
            request_id=request.id,
            action=AuditAction.cancelled,
            actor_user_id=user_id,
            details=json.dumps({"reason": reason}),
        )
        self._enqueue_event(
            event_type=OutboxEventType.approval_request_cancelled,
            request=request,
            payload={"request_id": request.id, "reason": reason},
        )
        self.db.commit()
        return self.get_request(workspace_id, request_id)

    def _get_by_idempotency_key(self, workspace_id: str, idempotency_key: str) -> ApprovalRequest | None:
        stmt = select(ApprovalRequest).where(
            ApprovalRequest.workspace_id == workspace_id,
            ApprovalRequest.idempotency_key == idempotency_key,
        )
        request = self.db.scalar(stmt)
        if request:
            return self._load_request(request.id)
        return None

    def _load_request(self, request_id: str) -> ApprovalRequest | None:
        stmt = (
            select(ApprovalRequest)
            .where(ApprovalRequest.id == request_id)
            .options(
                selectinload(ApprovalRequest.reviewers),
                selectinload(ApprovalRequest.audit_entries),
            )
        )
        return self.db.scalar(stmt)

    def _ensure_pending(self, request: ApprovalRequest) -> None:
        current_status = self._enum_value(request.status)
        if current_status in self.FINAL_STATUS_VALUES:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Request already in final state: {current_status}",
            )

    @staticmethod
    def _enum_value(value) -> str:
        return value.value if hasattr(value, "value") else value

    def _add_audit(
        self,
        *,
        request_id: str,
        action: AuditAction,
        actor_user_id: str,
        details: str | None,
    ) -> None:
        self.db.add(
            ApprovalAuditEntry(
                request_id=request_id,
                action=action,
                actor_user_id=actor_user_id,
                details=details,
            )
        )

    def _enqueue_event(
        self,
        *,
        event_type: OutboxEventType,
        request: ApprovalRequest,
        payload: dict,
    ) -> None:
        source_type = self._enum_value(request.source_type)
        status = self._enum_value(request.status)
        safe_payload = {
            **payload,
            "workspace_id": request.workspace_id,
            "source_type": source_type,
            "source_id": request.source_id,
            "status": status,
            "occurred_at": datetime.now(timezone.utc).isoformat(),
        }
        self.db.add(
            OutboxEvent(
                event_type=event_type,
                aggregate_id=request.id,
                workspace_id=request.workspace_id,
                payload=json.dumps(safe_payload),
            )
        )


def to_response(request: ApprovalRequest) -> ApprovalRequestResponse:
    audit_trail = sorted(request.audit_entries, key=lambda entry: entry.created_at)
    return ApprovalRequestResponse(
        id=request.id,
        workspace_id=request.workspace_id,
        source_type=request.source_type,
        source_id=request.source_id,
        title=request.title,
        description=request.description,
        status=request.status,
        created_by_user_id=request.created_by_user_id,
        reviewers=[{"reviewer_user_id": r.reviewer_user_id} for r in request.reviewers],
        audit_trail=audit_trail,
        created_at=request.created_at,
        updated_at=request.updated_at,
    )


def to_list_item(request: ApprovalRequest) -> ApprovalRequestListItem:
    return ApprovalRequestListItem.model_validate(request)


def check_database_ready(db: Session) -> bool:
    try:
        db.scalar(select(func.count()).select_from(ApprovalRequest))
        return True
    except Exception:
        return False
