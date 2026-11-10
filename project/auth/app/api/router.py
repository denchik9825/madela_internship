from app.schemas.auth import TokenResponse, UserIn, UserCreate
from app.service.main import login_user, REFRESH_TOKEN_EXPIRE, logout_user, register_user, refresh_user
from app.database.db import get_db

from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import APIRouter, Depends, HTTPException, Cookie, status, Response

from typing import Annotated


api_router = APIRouter()

@api_router.post("/login", response_model=TokenResponse)
async def login(session:Annotated[AsyncSession, Depends(get_db)], user:UserIn, response: Response):
    res, access_token, refresh_token = await login_user(user=user, session=session)
    response.set_cookie(key="refresh_token", value=refresh_token, httponly=True, max_age=int(REFRESH_TOKEN_EXPIRE.total_seconds()), path="/api/auth")
    return TokenResponse(token_type="bearer", access_token=access_token,user=res)

@api_router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(session:Annotated[AsyncSession, Depends(get_db)], response: Response, refresh_token:Annotated[str|None,Cookie(alias="refresh_token")]=None):
    if refresh_token:
        await logout_user(session=session, refresh_token=refresh_token)
    response.delete_cookie(key="refresh_token", httponly=True, path="/api/auth")

@api_router.post("/register", status_code=status.HTTP_201_CREATED, response_model=TokenResponse)
async def register(user: UserCreate, response: Response, session:Annotated[AsyncSession, Depends(get_db)]):
    res, access_token, refresh_token = await register_user(user=user, session=session)
    response.set_cookie(key="refresh_token", value=refresh_token, httponly=True, max_age=int(REFRESH_TOKEN_EXPIRE.total_seconds()), path="/api/auth")
    return TokenResponse(token_type="bearer", access_token=access_token,user=res)

@api_router.post("/refresh", response_model=TokenResponse)
async def refresh(session:Annotated[AsyncSession, Depends(get_db)], response: Response, refresh_token:Annotated[str|None,Cookie(alias="refresh_token")]=None):
    res, access_token, new_refresh_token = await refresh_user(refresh_token, session=session)
    response.set_cookie(key="refresh_token", value=new_refresh_token, httponly=True, max_age=int(REFRESH_TOKEN_EXPIRE.total_seconds()), path="/api/auth")
    return TokenResponse(token_type="bearer", access_token=access_token, user=res)