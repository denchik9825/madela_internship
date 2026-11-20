import hashlib
import os
from datetime import datetime, timedelta, timezone
from typing import Annotated

import jwt
from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel

SECRET_KEY = os.getenv(
    "JWT_SECRET",
    "dev-secret-change-me-0123456789abcdef",
)
ALGORITHM = "HS256"
ACCESS_TOKEN_TTL = timedelta(minutes=30)


def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode()).hexdigest()


USERS = {
    "anna": {
        "username": "anna",
        "password_hash": hash_password("user123"),
        "role": "user",
    },
    "admin": {
        "username": "admin",
        "password_hash": hash_password("admin123"),
        "role": "admin",
    },
}


class LoginRequest(BaseModel):
    username: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: str


class UserRead(BaseModel):
    username: str
    role: str


app = FastAPI(title="JWT Auth API")
bearer_scheme = HTTPBearer(auto_error=False)


def create_access_token(username: str, role: str) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": username,
        "role": role,
        "type": "access",
        "iat": now,
        "exp": now + ACCESS_TOKEN_TTL,
    }
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)


def get_current_user(
    credentials: Annotated[
        HTTPAuthorizationCredentials | None,
        Depends(bearer_scheme),
    ],
) -> dict:
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="нужен Bearer-токен",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        payload = jwt.decode(
            credentials.credentials,
            SECRET_KEY,
            algorithms=[ALGORITHM],
        )
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="токен истёк",
            headers={"WWW-Authenticate": "Bearer"},
        )
    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="неверный токен",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if payload.get("type") != "access":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="нужен access-токен",
        )

    user = USERS.get(payload.get("sub"))
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="пользователь не найден",
        )

    return user


def require_role(role: str):
    def checker(user: Annotated[dict, Depends(get_current_user)]) -> dict:
        if user["role"] != role:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"нужна роль {role}",
            )
        return user

    return checker


@app.get("/")
async def root():
    return {"name": "JWT Auth API", "docs": "/docs"}


@app.post("/login", response_model=TokenResponse)
async def login(payload: LoginRequest):
    user = USERS.get(payload.username)
    if user is None or user["password_hash"] != hash_password(payload.password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="неверный логин или пароль",
        )

    token = create_access_token(user["username"], user["role"])
    return {
        "access_token": token,
        "token_type": "bearer",
        "role": user["role"],
    }


@app.get("/me", response_model=UserRead)
async def me(user: Annotated[dict, Depends(get_current_user)]):
    return user


@app.get("/profile")
async def profile(user: Annotated[dict, Depends(get_current_user)]):
    return {
        "message": f"привет, {user['username']}",
        "role": user["role"],
    }


@app.get("/admin/users")
async def admin_users(
    admin: Annotated[dict, Depends(require_role("admin"))],
):
    return [
        {"username": user["username"], "role": user["role"]}
        for user in USERS.values()
    ]


@app.delete("/admin/users/{username}")
async def delete_user(
    username: str,
    admin: Annotated[dict, Depends(require_role("admin"))],
):
    if username not in USERS:
        raise HTTPException(status_code=404, detail="пользователь не найден")
    if username == admin["username"]:
        raise HTTPException(status_code=400, detail="нельзя удалить себя")

    del USERS[username]
    return {"deleted": username}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("task11:app", host="0.0.0.0", port=8005)
