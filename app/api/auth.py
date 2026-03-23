"""Auth endpoints: signup, login, profile, signout."""

import uuid

from fastapi import APIRouter, Depends

from app.dependencies import get_auth_service, get_current_user_id
from app.schemas.auth import (
    LoginRequest,
    ProfileUpdateRequest,
    SignupRequest,
    TokenResponse,
    UserResponse,
)
from app.services.auth import AuthService

router = APIRouter(prefix="/auth", tags=["Auth"])


@router.post("/signup", response_model=UserResponse, status_code=201)
async def signup(
    data: SignupRequest,
    svc: AuthService = Depends(get_auth_service),
) -> UserResponse:
    return await svc.signup(data)


@router.post("/login", response_model=TokenResponse)
async def login(
    data: LoginRequest,
    svc: AuthService = Depends(get_auth_service),
) -> TokenResponse:
    return await svc.login(data)


@router.get("/me", response_model=UserResponse)
async def get_profile(
    user_id: uuid.UUID = Depends(get_current_user_id),
    svc: AuthService = Depends(get_auth_service),
) -> UserResponse:
    return await svc.get_profile(user_id)


@router.put("/me", response_model=UserResponse)
async def update_profile(
    data: ProfileUpdateRequest,
    user_id: uuid.UUID = Depends(get_current_user_id),
    svc: AuthService = Depends(get_auth_service),
) -> UserResponse:
    return await svc.update_profile(user_id, data)


@router.post("/signout", status_code=204)
async def signout(
    _user_id: uuid.UUID = Depends(get_current_user_id),
) -> None:
    """Stateless JWT — client discards the token.

    In a production system with token revocation, we would add the token
    to a blocklist here.
    """
    return None
