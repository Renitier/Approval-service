from fastapi import FastAPI

from app.api.approval_requests import router as approval_router
from app.api.health import router as health_router
from app.config import get_settings

settings = get_settings()

app = FastAPI(title=settings.app_name, version="1.0.0")
app.include_router(health_router)
app.include_router(approval_router)
