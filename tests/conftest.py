import json

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app


@pytest.fixture()
def db_session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)


@pytest.fixture()
def client(db_session):
    def override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def auth_header(
    *,
    workspace_id: str = "ws_1",
    user_id: str = "usr_1",
    actions: list[str] | None = None,
) -> dict[str, str]:
    if actions is None:
        actions = [
            "approval:read",
            "approval:create",
            "approval:decide",
            "approval:cancel",
        ]
    return {
        "X-Auth-Context": json.dumps(
            {
                "workspace_id": workspace_id,
                "user_id": user_id,
                "actions": actions,
            }
        )
    }


SAMPLE_CREATE_PAYLOAD = {
    "sourceType": "publication",
    "sourceId": "pub_123",
    "title": "Instagram reel draft",
    "description": "Needs final approval",
    "reviewerUserIds": ["usr_1", "usr_2"],
}
