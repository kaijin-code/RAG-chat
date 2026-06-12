from fastapi import APIRouter, Depends
from fastapi.security import OAuth2PasswordRequestForm

from auth.database import get_db
from auth.dependencies import get_current_user
from auth.service import authenticate_user, refresh_tokens, register_user
from models.schemas import RefreshRequest, TokenResponse, UserLogin, UserProfile, UserRegister

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/register")
async def register(body: UserRegister, db=Depends(get_db)):
    return await register_user(db, body.username, body.email, body.password)


@router.post("/login", response_model=TokenResponse)
async def login(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db=Depends(get_db),
):
    return await authenticate_user(db, form_data.username, form_data.password)


@router.post("/login/json", response_model=TokenResponse)
async def login_json(body: UserLogin, db=Depends(get_db)):
    return await authenticate_user(db, body.username, body.password)


@router.post("/refresh", response_model=TokenResponse)
async def refresh(body: RefreshRequest, db=Depends(get_db)):
    return await refresh_tokens(db, body.refresh_token)


@router.get("/me", response_model=UserProfile)
async def me(current_user: dict = Depends(get_current_user)):
    return {
        "id": current_user["id"],
        "username": current_user["username"],
        "email": current_user["email"],
        "created_at": current_user["created_at"],
    }
