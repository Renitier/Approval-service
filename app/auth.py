import json
from dataclasses import dataclass

from fastapi import Depends, Header, HTTPException, status
from pydantic import BaseModel, Field, ValidationError


class AuthContext(BaseModel):
    workspace_id: str = Field(min_length=1, max_length=128)
    user_id: str = Field(min_length=1, max_length=128)
    actions: list[str] = Field(min_length=1)


@dataclass(frozen=True)
class Permission:
    READ = "approval:read"
    CREATE = "approval:create"
    DECIDE = "approval:decide"
    CANCEL = "approval:cancel"


def parse_auth_context(x_auth_context: str | None = Header(default=None)) -> AuthContext:
    if not x_auth_context:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing X-Auth-Context header",
        )
    try:
        payload = json.loads(x_auth_context)
        return AuthContext.model_validate(payload)
    except (json.JSONDecodeError, ValidationError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid X-Auth-Context header",
        ) from exc


def require_action(action: str):
    def _dependency(auth: AuthContext = Depends(parse_auth_context)) -> AuthContext:
        if action not in auth.actions:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Missing required action: {action}",
            )
        return auth

    return _dependency


def require_workspace_match(workspace_id: str, auth: AuthContext) -> None:
    if auth.workspace_id != workspace_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Workspace access denied",
        )
