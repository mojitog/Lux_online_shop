from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, StringConstraints

from ..constants import MAX_STOCK
from .common import NonEmptyText

CurrencyCode = Annotated[str, StringConstraints(pattern=r"^[A-Z]{3}$")]
UploadedPhotoPath = Annotated[str, StringConstraints(pattern=r"^/items/[0-9]+/photo$")]


class ItemDetails(BaseModel):
    name: NonEmptyText
    price: Decimal = Field(gt=0)
    currency: CurrencyCode
    description: NonEmptyText
    stock: int = Field(default=0, strict=True, ge=0, le=MAX_STOCK)


class ItemInput(ItemDetails):
    photo: HttpUrl


class Item(ItemDetails):
    model_config = ConfigDict(from_attributes=True)

    id: int
    stock: int
    photo: HttpUrl | UploadedPhotoPath
