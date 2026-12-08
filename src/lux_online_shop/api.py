import os
from collections.abc import Iterator
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from secrets import token_urlsafe
from typing import Annotated

import jwt
from fastapi import Depends, FastAPI, HTTPException, Request, Response, status
from fastapi.encoders import jsonable_encoder
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from fastapi.staticfiles import StaticFiles
from pwdlib import PasswordHash
from pydantic import BaseModel, ConfigDict, EmailStr, Field, HttpUrl, SecretStr, StringConstraints
from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from .database import (
    MAX_STOCK,
    CartItemRecord,
    ItemRecord,
    OrderItemRecord,
    OrderRecord,
    SessionLocal,
    UserRecord,
    initialize_database,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    initialize_database()
    yield


def get_session() -> Iterator[Session]:
    with SessionLocal() as session:
        yield session


app = FastAPI(title="Lux Online Shop", lifespan=lifespan)
frontend = Path(__file__).with_name("frontend")
app.mount("/assets", StaticFiles(directory=frontend), name="assets")
DatabaseSession = Annotated[Session, Depends(get_session)]
password_hasher = PasswordHash.recommended()
DUMMY_PASSWORD_HASH = password_hasher.hash(token_urlsafe())
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token")
TOKEN_LIFETIME = timedelta(minutes=30)


@app.exception_handler(RequestValidationError)
async def handle_validation_error(request: Request, exc: RequestValidationError):
    if request.scope.get("endpoint") in {create_user, login}:
        errors = [
            {key: value for key, value in error.items() if key != "input"}
            for error in exc.errors()
        ]
        return JSONResponse(status_code=422, content={"detail": jsonable_encoder(errors)})

    return await request_validation_exception_handler(request, exc)


NonEmptyText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
CurrencyCode = Annotated[str, StringConstraints(pattern=r"^[A-Z]{3}$")]


class ItemInput(BaseModel):
    name: NonEmptyText
    price: Decimal = Field(gt=0)
    currency: CurrencyCode
    description: NonEmptyText
    photo: HttpUrl
    stock: int = Field(default=0, strict=True, ge=0, le=MAX_STOCK)


class Item(ItemInput):
    model_config = ConfigDict(from_attributes=True)

    id: int
    stock: int


class UserDetails(BaseModel):
    name: NonEmptyText
    lastname: NonEmptyText
    email: EmailStr


class UserInput(UserDetails):
    password: SecretStr = Field(min_length=8, max_length=1024)


class User(UserDetails):
    model_config = ConfigDict(from_attributes=True)

    id: int


class AccessToken(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int = int(TOKEN_LIFETIME.total_seconds())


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


def require_cart_owner(user_id: int, user: AuthenticatedUser) -> None:
    if user.id != user_id:
        raise HTTPException(status_code=403, detail="This cart belongs to another user")


class CartItemInput(BaseModel):
    item_id: int = Field(strict=True, gt=0, le=MAX_STOCK)
    quantity: int = Field(strict=True, gt=0, le=MAX_STOCK)


class CartItem(BaseModel):
    item_id: int
    quantity: int
    remaining_stock: int


class OrderItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    item_id: int
    name: str
    price: Decimal
    currency: str
    quantity: int


class Order(BaseModel):
    id: int
    user_id: int
    items: list[OrderItem]


@app.get("/", include_in_schema=False)
def shop() -> FileResponse:
    return FileResponse(frontend / "index.html")


def lock_user_cart(user_id: int, session: Session) -> None:
    # Serialize cart writes for this user on SQLite and PostgreSQL.
    statement = (
        update(UserRecord)
        .where(UserRecord.id == user_id)
        .values(id=UserRecord.id)
        .returning(UserRecord.id)
    )
    if session.scalar(statement) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")


@app.post("/items", status_code=status.HTTP_201_CREATED)
def create_item(data: ItemInput, session: DatabaseSession) -> Item:
    item = ItemRecord(**data.model_dump(mode="json"))
    session.add(item)
    session.commit()
    return Item.model_validate(item)


@app.get("/items")
def list_items(session: DatabaseSession) -> list[Item]:
    items = session.scalars(select(ItemRecord).order_by(ItemRecord.id))
    return [Item.model_validate(item) for item in items]


@app.put("/items/{item_id}")
def update_item(item_id: int, data: ItemInput, session: DatabaseSession) -> Item:
    statement = (
        update(ItemRecord)
        .where(ItemRecord.id == item_id)
        .values(**data.model_dump(mode="json", exclude_unset=True))
        .returning(ItemRecord)
    )
    item = session.scalars(statement).one_or_none()
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Item not found")

    session.commit()
    return Item.model_validate(item)


@app.delete("/items/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_item(item_id: int, session: DatabaseSession) -> None:
    # Lock the item against concurrent cart reservations on both supported databases.
    statement = (
        update(ItemRecord)
        .where(ItemRecord.id == item_id)
        .values(stock=ItemRecord.stock)
        .returning(ItemRecord)
    )
    item = session.scalar(statement)
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Item not found")

    reservation = select(CartItemRecord.item_id).where(CartItemRecord.item_id == item_id).limit(1)
    if session.scalar(reservation) is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Item is in a cart")

    session.delete(item)
    session.commit()


@app.post("/users", status_code=status.HTTP_201_CREATED)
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


@app.post("/token")
def login(
    form: Annotated[OAuth2PasswordRequestForm, Depends()],
    response: Response,
    session: DatabaseSession,
) -> AccessToken:
    secret = signing_key()
    if len(form.password) > 1024:
        raise unauthorized("Incorrect email or password")

    accounts = session.scalars(
        select(UserRecord).where(UserRecord.email == form.username.strip())
    ).all()
    if not accounts:
        password_hasher.verify(form.password, DUMMY_PASSWORD_HASH)
    matches = [user for user in accounts if password_hasher.verify(form.password, user.password_hash)]
    if len(matches) != 1:
        raise unauthorized("Incorrect email or password")

    token = jwt.encode(
        {"sub": str(matches[0].id), "exp": datetime.now(timezone.utc) + TOKEN_LIFETIME},
        secret,
        algorithm="HS256",
    )
    response.headers["Cache-Control"] = "no-store"
    response.headers["Pragma"] = "no-cache"
    return AccessToken(access_token=token)


@app.get("/users/me")
def get_current_user(user: AuthenticatedUser) -> User:
    return User.model_validate(user)


@app.post("/users/{user_id}/cart/items", dependencies=[Depends(require_cart_owner)])
def add_cart_item(user_id: int, data: CartItemInput, session: DatabaseSession) -> CartItem:
    lock_user_cart(user_id, session)

    statement = (
        update(ItemRecord)
        .where(ItemRecord.id == data.item_id, ItemRecord.stock >= data.quantity)
        .values(stock=ItemRecord.stock - data.quantity)
        .returning(ItemRecord.stock)
    )
    remaining_stock = session.scalar(statement)
    if remaining_stock is None:
        if session.get(ItemRecord, data.item_id) is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Item not found")
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Insufficient stock")

    cart_item = session.get(CartItemRecord, (user_id, data.item_id))
    if cart_item is None:
        cart_item = CartItemRecord(user_id=user_id, item_id=data.item_id, quantity=data.quantity)
        session.add(cart_item)
    else:
        cart_item.quantity += data.quantity

    session.commit()
    return CartItem(
        item_id=data.item_id,
        quantity=cart_item.quantity,
        remaining_stock=remaining_stock,
    )


@app.get("/users/{user_id}/cart/items", dependencies=[Depends(require_cart_owner)])
def list_cart_items(user_id: int, session: DatabaseSession) -> list[OrderItem]:
    statement = (
        select(ItemRecord.id, ItemRecord.name, ItemRecord.price, ItemRecord.currency, CartItemRecord.quantity)
        .join(ItemRecord, CartItemRecord.item_id == ItemRecord.id)
        .where(CartItemRecord.user_id == user_id)
        .order_by(ItemRecord.id)
    )
    return [
        OrderItem(item_id=item_id, name=name, price=price, currency=currency, quantity=quantity)
        for item_id, name, price, currency, quantity in session.execute(statement)
    ]


@app.post(
    "/users/{user_id}/cart/checkout",
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_cart_owner)],
)
def checkout(user_id: int, session: DatabaseSession) -> Order:
    lock_user_cart(user_id, session)
    statement = (
        select(CartItemRecord, ItemRecord)
        .join(ItemRecord, CartItemRecord.item_id == ItemRecord.id)
        .where(CartItemRecord.user_id == user_id)
        .order_by(CartItemRecord.item_id)
    )
    cart_lines = session.execute(statement).all()
    if not cart_lines:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Cart is empty")

    order = OrderRecord(user_id=user_id)
    session.add(order)
    session.flush()
    order_lines = [
        OrderItemRecord(
            order_id=order.id,
            item_id=item.id,
            name=item.name,
            price=item.price,
            currency=item.currency,
            quantity=cart_item.quantity,
        )
        for cart_item, item in cart_lines
    ]
    session.add_all(order_lines)
    session.execute(delete(CartItemRecord).where(CartItemRecord.user_id == user_id))
    session.commit()
    return Order(
        id=order.id,
        user_id=user_id,
        items=[OrderItem.model_validate(line) for line in order_lines],
    )
