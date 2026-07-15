from tests.conftest import SAMPLE_CREATE_PAYLOAD, auth_header


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_ready(client):
    response = client.get("/ready")
    assert response.status_code == 200
    assert response.json()["status"] == "ready"
    assert response.json()["database"] == "ok"


def test_create_and_get_request(client):
    headers = auth_header()
    create_response = client.post(
        "/api/v1/workspaces/ws_1/approval-requests",
        json=SAMPLE_CREATE_PAYLOAD,
        headers=headers,
    )
    assert create_response.status_code == 201
    created = create_response.json()
    assert created["status"] == "pending"
    assert created["workspaceId"] == "ws_1"
    assert len(created["reviewers"]) == 2
    assert created["auditTrail"][0]["action"] == "created"

    get_response = client.get(
        f"/api/v1/workspaces/ws_1/approval-requests/{created['id']}",
        headers=headers,
    )
    assert get_response.status_code == 200
    assert get_response.json()["id"] == created["id"]


def test_list_requests(client):
    headers = auth_header()
    client.post(
        "/api/v1/workspaces/ws_1/approval-requests",
        json=SAMPLE_CREATE_PAYLOAD,
        headers=headers,
    )
    list_response = client.get(
        "/api/v1/workspaces/ws_1/approval-requests",
        headers=headers,
    )
    assert list_response.status_code == 200
    body = list_response.json()
    assert body["total"] == 1
    assert len(body["items"]) == 1


def test_approve_request(client):
    headers = auth_header(user_id="usr_reviewer")
    created = client.post(
        "/api/v1/workspaces/ws_1/approval-requests",
        json=SAMPLE_CREATE_PAYLOAD,
        headers=headers,
    ).json()

    approve_response = client.post(
        f"/api/v1/workspaces/ws_1/approval-requests/{created['id']}/approve",
        json={"comment": "Approved"},
        headers=headers,
    )
    assert approve_response.status_code == 200
    body = approve_response.json()
    assert body["status"] == "approved"
    assert body["auditTrail"][-1]["action"] == "approved"
    assert body["auditTrail"][-1]["actorUserId"] == "usr_reviewer"


def test_reject_request(client):
    headers = auth_header(user_id="usr_reviewer")
    created = client.post(
        "/api/v1/workspaces/ws_1/approval-requests",
        json=SAMPLE_CREATE_PAYLOAD,
        headers=headers,
    ).json()

    reject_response = client.post(
        f"/api/v1/workspaces/ws_1/approval-requests/{created['id']}/reject",
        json={"reason": "Brand tone is wrong"},
        headers=headers,
    )
    assert reject_response.status_code == 200
    assert reject_response.json()["status"] == "rejected"


def test_cancel_request(client):
    headers = auth_header(user_id="usr_author")
    created = client.post(
        "/api/v1/workspaces/ws_1/approval-requests",
        json=SAMPLE_CREATE_PAYLOAD,
        headers=headers,
    ).json()

    cancel_response = client.post(
        f"/api/v1/workspaces/ws_1/approval-requests/{created['id']}/cancel",
        json={"reason": "Draft was removed"},
        headers=auth_header(user_id="usr_author"),
    )
    assert cancel_response.status_code == 200
    assert cancel_response.json()["status"] == "cancelled"


def test_final_state_conflict(client):
    headers = auth_header()
    created = client.post(
        "/api/v1/workspaces/ws_1/approval-requests",
        json=SAMPLE_CREATE_PAYLOAD,
        headers=headers,
    ).json()
    client.post(
        f"/api/v1/workspaces/ws_1/approval-requests/{created['id']}/approve",
        json={"comment": "Approved"},
        headers=headers,
    )

    second_approve = client.post(
        f"/api/v1/workspaces/ws_1/approval-requests/{created['id']}/approve",
        json={"comment": "Again"},
        headers=headers,
    )
    assert second_approve.status_code == 409


def test_workspace_isolation(client):
    headers_ws1 = auth_header(workspace_id="ws_1")
    created = client.post(
        "/api/v1/workspaces/ws_1/approval-requests",
        json=SAMPLE_CREATE_PAYLOAD,
        headers=headers_ws1,
    ).json()

    headers_ws2 = auth_header(workspace_id="ws_2")
    response = client.get(
        f"/api/v1/workspaces/ws_2/approval-requests/{created['id']}",
        headers=headers_ws2,
    )
    assert response.status_code == 404


def test_workspace_mismatch_forbidden(client):
    headers = auth_header(workspace_id="ws_1")
    response = client.get(
        "/api/v1/workspaces/ws_2/approval-requests",
        headers=headers,
    )
    assert response.status_code == 403


def test_idempotency(client):
    headers = {**auth_header(), "Idempotency-Key": "key-123"}
    first = client.post(
        "/api/v1/workspaces/ws_1/approval-requests",
        json=SAMPLE_CREATE_PAYLOAD,
        headers=headers,
    )
    second = client.post(
        "/api/v1/workspaces/ws_1/approval-requests",
        json=SAMPLE_CREATE_PAYLOAD,
        headers=headers,
    )
    assert first.status_code == 201
    assert second.status_code == 201
    assert first.json()["id"] == second.json()["id"]

    list_response = client.get(
        "/api/v1/workspaces/ws_1/approval-requests",
        headers=auth_header(),
    )
    assert list_response.json()["total"] == 1


def test_missing_permission(client):
    headers = auth_header(actions=["approval:read"])
    response = client.post(
        "/api/v1/workspaces/ws_1/approval-requests",
        json=SAMPLE_CREATE_PAYLOAD,
        headers=headers,
    )
    assert response.status_code == 403


def test_outbox_event_created(client, db_session):
    headers = auth_header()
    client.post(
        "/api/v1/workspaces/ws_1/approval-requests",
        json=SAMPLE_CREATE_PAYLOAD,
        headers=headers,
    )
    from app.models import OutboxEvent

    events = db_session.query(OutboxEvent).all()
    assert len(events) == 1
    event_type = events[0].event_type
    if hasattr(event_type, "value"):
        event_type = event_type.value
    assert event_type == "approval_request.created"
