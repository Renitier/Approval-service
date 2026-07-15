from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas import HealthResponse, ReadyResponse
from app.services.approval_service import check_database_ready

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(status="ok")


@router.get("/ready", response_model=ReadyResponse)
def ready(db: Session = Depends(get_db)) -> ReadyResponse:
    if check_database_ready(db):
        return ReadyResponse(status="ready", database="ok")
    return ReadyResponse(status="not_ready", database="unavailable")
