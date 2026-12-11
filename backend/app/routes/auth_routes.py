from __future__ import annotations

import re
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, status
from pydantic import BaseModel, Field

from backend.app.services.auth_store import authenticate_farmer, create_farmer, create_session, delete_session, get_farmer_for_token, initialize_auth_db, update_farmer

router = APIRouter(prefix="/api/auth", tags=["Farmer accounts"])
initialize_auth_db()


class SignUpRequest(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    email: str = Field(min_length=5, max_length=254)
    password: str = Field(min_length=8, max_length=128)
    village: str = Field(default="", max_length=100)
    farm_name: str = Field(default="", max_length=100)


class LoginRequest(BaseModel):
    email: str = Field(min_length=5, max_length=254)
    password: str = Field(min_length=1, max_length=128)


class ProfileUpdate(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    village: str = Field(default="", max_length=100)
    farm_name: str = Field(default="", max_length=100)


def _valid_email(email: str) -> bool:
    return bool(re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email.strip()))


def _token(authorization: Annotated[str | None, Header()] = None) -> str:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Please sign in to continue.")
    return authorization.removeprefix("Bearer ").strip()


def current_farmer(token: str = Depends(_token)) -> dict:
    farmer = get_farmer_for_token(token)
    if not farmer:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Your session has expired. Please sign in again.")
    return farmer


@router.post("/signup", status_code=status.HTTP_201_CREATED)
def signup(request: SignUpRequest):
    if not _valid_email(request.email):
        raise HTTPException(status_code=422, detail="Enter a valid email address.")
    try:
        farmer = create_farmer(**request.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return {"farmer": farmer, "token": create_session(farmer["id"])}


@router.post("/login")
def login(request: LoginRequest):
    farmer = authenticate_farmer(request.email, request.password)
    if not farmer:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Email or password is incorrect.")
    return {"farmer": farmer, "token": create_session(farmer["id"])}


@router.get("/me")
def me(farmer: dict = Depends(current_farmer)):
    return {"farmer": farmer}


@router.put("/me")
def update_profile(request: ProfileUpdate, farmer: dict = Depends(current_farmer)):
    return {"farmer": update_farmer(farmer["id"], **request.model_dump())}


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(token: str = Depends(_token)):
    delete_session(token)
