import uuid
from typing import Annotated

from fastapi import Depends, Header, HTTPException, status


def get_requester_id(
    user_id: Annotated[str | None, Header(alias="X-User-Id", max_length=200)] = None,
) -> uuid.UUID:
    """X-User-Id выставляет gateway после проверки access-токена."""
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="X-User-Id header is required",
        )
    try:
        return uuid.UUID(user_id)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid X-User-Id header",
        ) from exc


RequesterId = Annotated[uuid.UUID, Depends(get_requester_id)]
