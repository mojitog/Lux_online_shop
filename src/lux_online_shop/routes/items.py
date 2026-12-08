from typing import Annotated

from fastapi import APIRouter, File, Form, HTTPException, Response, UploadFile, status
from pydantic import Json
from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from ..dependencies import DatabaseSession
from ..models import CartItemRecord, ItemPhotoRecord, ItemRecord
from ..photos import read_product_photo
from ..schemas.items import Item, ItemDetails, ItemInput

router = APIRouter()


@router.post("/items", status_code=status.HTTP_201_CREATED)
def create_item(data: ItemInput, session: DatabaseSession) -> Item:
    item = ItemRecord(**data.model_dump(mode="json"))
    session.add(item)
    session.commit()
    return Item.model_validate(item)


def store_product_photo(
    item: ItemRecord, upload: tuple[bytes, str], session: Session
) -> None:
    content, media_type = upload
    session.merge(ItemPhotoRecord(item_id=item.id, content=content, media_type=media_type))
    item.photo = f"/items/{item.id}/photo"


@router.post("/items/with-photo", status_code=status.HTTP_201_CREATED)
def create_item_with_photo(
    details: Annotated[Json[ItemDetails], Form()],
    photo: Annotated[UploadFile, File()],
    session: DatabaseSession,
) -> Item:
    upload = read_product_photo(photo)
    item = ItemRecord(**details.model_dump(mode="json"), photo="")
    session.add(item)
    session.flush()
    store_product_photo(item, upload, session)
    session.commit()
    return Item.model_validate(item)


@router.get("/items")
def list_items(session: DatabaseSession) -> list[Item]:
    items = session.scalars(select(ItemRecord).order_by(ItemRecord.id))
    return [Item.model_validate(item) for item in items]


def update_item_record(item_id: int, data: ItemDetails, session: Session) -> ItemRecord:
    statement = (
        update(ItemRecord)
        .where(ItemRecord.id == item_id)
        .values(**data.model_dump(mode="json", exclude_unset=True))
        .returning(ItemRecord)
    )
    item = session.scalars(statement).one_or_none()
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Item not found")

    return item


@router.put("/items/{item_id}")
def update_item(item_id: int, data: ItemInput, session: DatabaseSession) -> Item:
    item = update_item_record(item_id, data, session)
    session.execute(delete(ItemPhotoRecord).where(ItemPhotoRecord.item_id == item_id))
    session.commit()
    return Item.model_validate(item)


@router.put("/items/{item_id}/with-photo")
def update_item_with_photo(
    item_id: int,
    details: Annotated[Json[ItemDetails], Form(media_type="multipart/form-data")],
    session: DatabaseSession,
    photo: Annotated[UploadFile | None, File()] = None,
) -> Item:
    upload = read_product_photo(photo) if photo is not None else None
    item = update_item_record(item_id, details, session)
    if upload is not None:
        store_product_photo(item, upload, session)
    session.commit()
    return Item.model_validate(item)


@router.get("/items/{item_id}/photo")
def get_item_photo(item_id: int, session: DatabaseSession) -> Response:
    photo = session.get(ItemPhotoRecord, item_id)
    if photo is None:
        raise HTTPException(status_code=404, detail="Product photo not found")
    return Response(
        content=photo.content,
        media_type=photo.media_type,
        headers={"X-Content-Type-Options": "nosniff", "Cache-Control": "no-store"},
    )


@router.delete("/items/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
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

    session.execute(delete(ItemPhotoRecord).where(ItemPhotoRecord.item_id == item_id))
    session.delete(item)
    session.commit()
