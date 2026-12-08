from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from ..constants import MAX_STOCK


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
