import asyncio
import os
import logging
import uuid
from datetime import timedelta, datetime, timezone
import hashlib

from app.schemas.auth import UserCreate, UserOut, UserIn
from app.models.main import User, UserToken

import jwt
import bcrypt
from sqlalchemy.orm import selectinload
from sqlalchemy.exc import IntegrityError
from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, delete
from fastapi import status

log = logging.getLogger(__name__)
SECRET_KEY = os.getenv("SECRET_KEY")
ALGORITHM = os.getenv("ALGORITHM")
ACCESS_TOKEN_EXPIRE = timedelta(minutes=15)
REFRESH_TOKEN_EXPIRE = timedelta(days=7)

def _hash_password(password: str) -> str:
    password_encode = password.encode("utf-8")
    return bcrypt.hashpw(password_encode, bcrypt.gensalt(12)).decode("utf-8")

def _check_password(password: str, hashed_password: str) -> bool:
    return bcrypt.checkpw(password.encode("utf-8"), hashed_password.encode("utf-8"))

def create_tokens(user_id:str, role: str,tg_chat_id:str|None, expires_delta: timedelta | None = None):
    now = datetime.now(timezone.utc)
    expire_acc = now + (expires_delta or ACCESS_TOKEN_EXPIRE)
    expire_refresh = now + REFRESH_TOKEN_EXPIRE
    payload_acc = {"sub": str(user_id), "role": role,"tg_chat_id":tg_chat_id, "type":"access", "iat":now, "exp":expire_acc}
    payload_refresh = {"sub": str(user_id), "role": role, "type":"refresh", "iat":now, "exp":expire_refresh}
    access_token = jwt.encode(payload_acc, SECRET_KEY, algorithm=ALGORITHM)
    refresh_token = jwt.encode(payload_refresh, SECRET_KEY, algorithm=ALGORITHM)
    return access_token, refresh_token

async def register_user(user: UserCreate, session: AsyncSession):
        data = await session.scalar(select(User).where(User.username == user.username))
        if data:
            raise HTTPException(status.HTTP_409_CONFLICT, detail="Username already taken")
        hash_password = _hash_password(user.password)
        user_obj = User(username=user.username, password_hash=hash_password, role=user.role)
        if user.tg_chat_id:
            user_obj.tg_chat_id = user.tg_chat_id
        session.add(user_obj)
        try:
            await session.flush()
        except IntegrityError:
            raise HTTPException(status.HTTP_409_CONFLICT, "Username already taken")
        access_token, refresh_token = create_tokens(user_obj.id, user.role, user_obj.tg_chat_id)
        refresh_token_hash = hashlib.sha256(refresh_token.encode()).hexdigest()
        session.add(UserToken(
            user_id=user_obj.id,
            refresh_token_hash=refresh_token_hash,
            expires_at=datetime.now(timezone.utc) + REFRESH_TOKEN_EXPIRE,
        ))
        try:
            await session.commit()
        except IntegrityError:
            raise HTTPException(status_code=409, detail="Username already exists")
        return UserOut.model_validate(user_obj), access_token, refresh_token

async def login_user(user: UserIn, session: AsyncSession):
    data = await session.scalar(select(User).where(User.username == user.username))
    if data is None or not _check_password(user.password, data.password_hash):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Login or password is incorrect")
    access_token, refresh_token = create_tokens(str(data.id), data.role, data.tg_chat_id)

    refresh_hash = hashlib.sha256(refresh_token.encode()).hexdigest()
    session.add(
        UserToken(
            user_id=data.id,
            refresh_token_hash=refresh_hash,
            expires_at=datetime.now(timezone.utc) + REFRESH_TOKEN_EXPIRE,
        )
    )
    await session.flush()
    await session.execute(delete(UserToken).where(UserToken.user_id ==data.id, UserToken.expires_at < datetime.now(timezone.utc)))
    await session.commit()

    return UserOut.model_validate(data), access_token, refresh_token

async def logout_user(refresh_token, session: AsyncSession):
    if not refresh_token:
        return
    refresh_hash = hashlib.sha256(refresh_token.encode()).hexdigest()
    await  session.execute(delete(UserToken).where(UserToken.refresh_token_hash == refresh_hash))
    await session.commit()
    return {"Logout":"Successfully logged out"}

async def refresh_user(refresh_token:str|None, session: AsyncSession):
    if not refresh_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="No refresh token",
        )
    refresh_hash = hashlib.sha256(refresh_token.encode()).hexdigest()
    try:
        payload = jwt.decode(refresh_token, SECRET_KEY, algorithms=[ALGORITHM])
    except jwt.ExpiredSignatureError:
        await session.execute(delete(UserToken).where(UserToken.refresh_token_hash == refresh_hash))
        await session.commit()
        raise HTTPException(401, "Refresh token expired")
    except jwt.InvalidTokenError:
        raise HTTPException(401, "Invalid refresh token")
    if payload.get("type") != "refresh":
        raise HTTPException(401, "Invalid token type")
    res = await session.scalar(select(UserToken).where(UserToken.refresh_token_hash == refresh_hash).options(selectinload(UserToken.user)))
    if res is None:
        raise HTTPException(status_code=401, detail="Refresh token expired")
    user = res.user
    new_access_token, new_refresh_token = create_tokens(str(user.id), user.role, user.tg_chat_id)
    res.refresh_token_hash = hashlib.sha256(new_refresh_token.encode()).hexdigest()
    res.expires_at = datetime.now(timezone.utc) + REFRESH_TOKEN_EXPIRE
    await session.commit()
    return UserOut.model_validate(user), new_access_token, new_refresh_token


