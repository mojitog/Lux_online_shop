from typing import Annotated

from fastapi import APIRouter, Depends, Response, status
from fastapi.security import OAuth2PasswordRequestForm

from ..auth import AuthenticatedUser, issue_access_token, password_hasher
from ..dependencies import DatabaseSession
from ..models import UserRecord
from ..schemas.users import AccessToken, User, UserInput

router = APIRouter()


@router.post("/users", status_code=status.HTTP_201_CREATED)
def create_user(data: UserInput, session: DatabaseSession) -> User:
    user = UserRecord(
        name=data.name,
        lastname=data.lastname,
        email=data.email,
        password_hash=password_hasher.hash(data.password.get_secret_value()),
    )
    session.add(user)
    session.commit()
    return User.model_validate(user)


@router.post("/token")
def login(
    form: Annotated[OAuth2PasswordRequestForm, Depends()],
    response: Response,
    session: DatabaseSession,
) -> AccessToken:
    token = issue_access_token(form.username, form.password, session)
    response.headers["Cache-Control"] = "no-store"
    response.headers["Pragma"] = "no-cache"
    return AccessToken(access_token=token)


@router.get("/users/me")
def get_current_user(user: AuthenticatedUser) -> User:
    return User.model_validate(user)
