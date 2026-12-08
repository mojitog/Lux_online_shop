from decimal import Decimal
from itertools import count
from typing import Annotated

from fastapi import FastAPI, HTTPException, status
from pydantic import BaseModel, EmailStr, Field, HttpUrl, StringConstraints

app = FastAPI(title="Lux Online Shop")

NonEmptyText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
CurrencyCode = Annotated[str, StringConstraints(pattern=r"^[A-Z]{3}$")]


class ItemInput(BaseModel):
    name: NonEmptyText
    price: Decimal = Field(gt=0)
    currency: CurrencyCode
    description: NonEmptyText
    photo: HttpUrl


class Item(ItemInput):
    id: int


class UserInput(BaseModel):
    name: NonEmptyText
    lastname: NonEmptyText
    email: EmailStr


class User(UserInput):
    id: int


items: dict[int, Item] = {}
users: dict[int, User] = {}
item_ids = count(1)
user_ids = count(1)


@app.post("/items", status_code=status.HTTP_201_CREATED)
async def create_item(data: ItemInput) -> Item:
    item = Item(id=next(item_ids), **data.model_dump())
    items[item.id] = item
    return item


@app.get("/items")
async def list_items() -> list[Item]:
    return list(items.values())


@app.put("/items/{item_id}")
async def update_item(item_id: int, data: ItemInput) -> Item:
    if item_id not in items:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Item not found")

    item = Item(id=item_id, **data.model_dump())
    items[item_id] = item
    return item


@app.post("/users", status_code=status.HTTP_201_CREATED)
async def create_user(data: UserInput) -> User:
    user = User(id=next(user_ids), **data.model_dump())
    users[user.id] = user
    return user
