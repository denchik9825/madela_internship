import json
import os

import jwt

from fastapi import Request, HTTPException


# Должны совпадать с настройками auth-сервиса, иначе подпись не сойдётся.
SECRET_KEY = os.getenv("SECRET_KEY")
ALGORITHM = os.getenv("ALGORITHM", "HS256")
ACCESS_TOKEN_TYPE = "access"


async def _optional_json(req: Request):
    """Тело запроса может отсутствовать (например, cancel/refund без payload)."""
    raw = await req.body()
    return json.loads(raw) if raw else None


def _decode_token(req: Request) -> dict | None:
    """Декодирует access-токен. None — если заголовка нет.

    Битый/просроченный токен или refresh вместо access — 401.
    """
    auth = req.headers.get("Authorization", "")
    if not auth.lower().startswith("bearer "):
        return None
    if not SECRET_KEY:
        raise HTTPException(status_code=500, detail="Gateway is misconfigured: SECRET_KEY is not set")

    token = auth[7:].strip()
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Access token expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid access token")

    if payload.get("type") != ACCESS_TOKEN_TYPE:
        raise HTTPException(status_code=401, detail="Access token required")
    return payload


def _headers_from_claims(payload: dict) -> dict:
    headers = {}
    if payload.get("sub"):
        headers["X-User-Id"] = str(payload["sub"])
    if payload.get("tg_chat_id") is not None:
        headers["X-Chat-Id"] = str(payload["tg_chat_id"])
    return headers


def _identity_headers(req: Request) -> dict:
    """Опциональная авторизация: без токена вернёт пустые заголовки."""
    payload = _decode_token(req)
    return _headers_from_claims(payload) if payload else {}


def check_auth(req: Request) -> dict:
    """Dependency: доступ только авторизованным (валидный access-токен)."""
    payload = _decode_token(req)
    if payload is None:
        raise HTTPException(status_code=401, detail="Authorization header is required")
    return payload


def check_role(req: Request) -> dict:
    """Dependency: доступ только админам."""
    payload = check_auth(req)
    if payload.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Admin access token required")
    return payload


def _forward_cookie(req: Request) -> dict:
    cookie = req.headers.get("cookie")
    return {"Cookie": cookie} if cookie else {}