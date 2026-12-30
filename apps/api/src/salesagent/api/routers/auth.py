"""Auth endpoints: password login issuing a tenant-scoped JWT."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from salesagent.api.deps import get_db
from salesagent.api.schemas import TokenResponse
from salesagent.core.models import User
from salesagent.core.security import create_access_token, verify_password

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1)


@router.post("/login", response_model=TokenResponse)
async def login(body: LoginRequest, session: AsyncSession = Depends(get_db)) -> TokenResponse:
    """Verify credentials and return a signed access token with the tenant claim.

    The user lookup is tenant-unscoped (email is globally unique); everything
    after login is scoped by the tenant_id carried inside the signed token.
    """
    stmt = (
        select(User)
        .where(User.email == body.email.lower())
        .execution_options(tenant_unscoped=True)
    )
    user: User | None = (await session.execute(stmt)).scalar_one_or_none()
    if user is None or not user.is_active or not verify_password(body.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    token = create_access_token(tenant_id=user.tenant_id, user_id=user.id)
    return TokenResponse(access_token=token)
