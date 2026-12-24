import os
from hmac import compare_digest
from datetime import UTC, datetime, timedelta

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

USER_ID = 1
JWT_ALGORITHM = "HS256"
TOKEN_LIFETIME = timedelta(seconds=120)

USERNAME = os.environ["APP_USERNAME"]
PASSWORD = os.environ["APP_PASSWORD"]
JWT_SECRET = os.environ["JWT_SECRET"]

if not all(value.strip() for value in (USERNAME, PASSWORD, JWT_SECRET)):
    raise RuntimeError("APP_USERNAME, APP_PASSWORD and JWT_SECRET must be non-empty")

bearer = HTTPBearer(bearerFormat="JWT", auto_error=False)


def unauthorized(detail: str) -> HTTPException:
    return HTTPException(status_code=401, detail=detail, headers={"WWW-Authenticate": "Bearer"})


async def current_user(credentials: HTTPAuthorizationCredentials | None = Depends(bearer)) -> int:
    if credentials is None:
        raise unauthorized("Not authenticated")
    try:
        payload = jwt.decode(credentials.credentials, JWT_SECRET, algorithms=[JWT_ALGORITHM], options={"require": ["sub", "exp"]})
    except (jwt.InvalidTokenError, TypeError, ValueError, OverflowError):
        raise unauthorized("Invalid token") from None
    if payload["sub"] != str(USER_ID):
        raise unauthorized("Invalid token")
    return USER_ID


def authenticate(username: str, password: str) -> str:
    if not (compare_digest(username.encode(), USERNAME.encode()) and compare_digest(password.encode(), PASSWORD.encode())):
        raise unauthorized("Bad credentials")

    return jwt.encode(
        {"sub": str(USER_ID), "exp": datetime.now(UTC) + TOKEN_LIFETIME},
        JWT_SECRET,
        algorithm=JWT_ALGORITHM,
    )
