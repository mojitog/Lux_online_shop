import os
from datetime import datetime, timezone
from secrets import token_urlsafe
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer
from pwdlib import PasswordHash
from sqlalchemy import select
from sqlalchemy.orm import Session

from .constants import TOKEN_LIFETIME
from .dependencies import DatabaseSession
from .models import UserRecord

password_hasher = PasswordHash.recommended()
DUMMY_PASSWORD_HASH = password_hasher.hash(token_urlsafe())
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token")


def signing_key() -> str:
    secret = os.getenv("JWT_SECRET", "")
    if len(secret.encode()) < 32:
        raise HTTPException(status_code=503, detail="Login signing key is not configured")
    return secret


def unauthorized(detail: str) -> HTTPException:
    return HTTPException(status_code=401, detail=detail, headers={"WWW-Authenticate": "Bearer"})


def current_user(
    token: Annotated[str, Depends(oauth2_scheme)],
    session: DatabaseSession,
) -> UserRecord:
    try:
        claims = jwt.decode(
            token,
            signing_key(),
            algorithms=["HS256"],
            options={"require": ["sub", "exp"]},
        )
        user_id = int(claims["sub"])
    except (jwt.InvalidTokenError, ValueError):
        raise unauthorized("Invalid or expired access token") from None

    user = session.get(UserRecord, user_id)
    if user is None:
        raise unauthorized("Invalid or expired access token")
    return user


AuthenticatedUser = Annotated[UserRecord, Depends(current_user)]


def issue_access_token(username: str, password: str, session: Session) -> str:
    secret = signing_key()
    if len(password) > 1024:
        raise unauthorized("Incorrect email or password")

    accounts = session.scalars(
        select(UserRecord).where(UserRecord.email == username.strip())
    ).all()
    if not accounts:
        password_hasher.verify(password, DUMMY_PASSWORD_HASH)
    matches = [user for user in accounts if password_hasher.verify(password, user.password_hash)]
    if len(matches) != 1:
        raise unauthorized("Incorrect email or password")

    return jwt.encode(
        {"sub": str(matches[0].id), "exp": datetime.now(timezone.utc) + TOKEN_LIFETIME},
        secret,
        algorithm="HS256",
    )
