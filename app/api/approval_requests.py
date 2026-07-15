from fastapi import APIRouter, Depends, Header, Query
from sqlalchemy.orm import Session

from app.auth import (
    AuthContext,
    Permission,
    require_action,
    require_workspace_match,
)
from app.database import get_db
from app.schemas import (
    ApprovalRequestListResponse,
    ApprovalRequestResponse,
    ApproveRequest,
    CancelRequest,
    CreateApprovalRequest,
    RejectRequest,
)
from app.services.approval_service import ApprovalService, to_list_item, to_response

router = APIRouter(prefix="/api/v1/workspaces/{workspace_id}/approval-requests", tags=["approval-requests"])


@router.post("", response_model=ApprovalRequestResponse, status_code=201)
def create_approval_request(
    workspace_id: str,
    payload: CreateApprovalRequest,
    auth: AuthContext = Depends(require_action(Permission.CREATE)),
    db: Session = Depends(get_db),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
) -> ApprovalRequestResponse:
    require_workspace_match(workspace_id, auth)
    service = ApprovalService(db)
    request = service.create_request(
        workspace_id=workspace_id,
        user_id=auth.user_id,
        payload=payload,
        idempotency_key=idempotency_key,
    )
    return to_response(request)


@router.get("", response_model=ApprovalRequestListResponse)
def list_approval_requests(
    workspace_id: str,
    auth: AuthContext = Depends(require_action(Permission.READ)),
    db: Session = Depends(get_db),
    status_filter: str | None = Query(default=None, alias="status"),
) -> ApprovalRequestListResponse:
    require_workspace_match(workspace_id, auth)
    service = ApprovalService(db)
    items, total = service.list_requests(workspace_id)
    if status_filter:
        items = [item for item in items if item.status.value == status_filter]
        total = len(items)
    return ApprovalRequestListResponse(
        items=[to_list_item(item) for item in items],
        total=total,
    )


@router.get("/{request_id}", response_model=ApprovalRequestResponse)
def get_approval_request(
    workspace_id: str,
    request_id: str,
    auth: AuthContext = Depends(require_action(Permission.READ)),
    db: Session = Depends(get_db),
) -> ApprovalRequestResponse:
    require_workspace_match(workspace_id, auth)
    service = ApprovalService(db)
    request = service.get_request(workspace_id, request_id)
    return to_response(request)


@router.post("/{request_id}/approve", response_model=ApprovalRequestResponse)
def approve_approval_request(
    workspace_id: str,
    request_id: str,
    payload: ApproveRequest,
    auth: AuthContext = Depends(require_action(Permission.DECIDE)),
    db: Session = Depends(get_db),
) -> ApprovalRequestResponse:
    require_workspace_match(workspace_id, auth)
    service = ApprovalService(db)
    request = service.approve(
        workspace_id=workspace_id,
        request_id=request_id,
        user_id=auth.user_id,
        comment=payload.comment,
    )
    return to_response(request)


@router.post("/{request_id}/reject", response_model=ApprovalRequestResponse)
def reject_approval_request(
    workspace_id: str,
    request_id: str,
    payload: RejectRequest,
    auth: AuthContext = Depends(require_action(Permission.DECIDE)),
    db: Session = Depends(get_db),
) -> ApprovalRequestResponse:
    require_workspace_match(workspace_id, auth)
    service = ApprovalService(db)
    request = service.reject(
        workspace_id=workspace_id,
        request_id=request_id,
        user_id=auth.user_id,
        reason=payload.reason,
    )
    return to_response(request)


@router.post("/{request_id}/cancel", response_model=ApprovalRequestResponse)
def cancel_approval_request(
    workspace_id: str,
    request_id: str,
    payload: CancelRequest,
    auth: AuthContext = Depends(require_action(Permission.CANCEL)),
    db: Session = Depends(get_db),
) -> ApprovalRequestResponse:
    require_workspace_match(workspace_id, auth)
    service = ApprovalService(db)
    request = service.cancel(
        workspace_id=workspace_id,
        request_id=request_id,
        user_id=auth.user_id,
        reason=payload.reason,
    )
    return to_response(request)
