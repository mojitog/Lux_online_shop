from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from ..auth import AuthenticatedUser
from ..dependencies import DatabaseSession
from ..models import CartItemRecord, ItemRecord, OrderItemRecord, OrderRecord, UserRecord
from ..schemas.cart import CartItem, CartItemInput, Order, OrderItem

router = APIRouter()


def require_cart_owner(user_id: int, user: AuthenticatedUser) -> None:
    if user.id != user_id:
        raise HTTPException(status_code=403, detail="This cart belongs to another user")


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


@router.post("/users/{user_id}/cart/items", dependencies=[Depends(require_cart_owner)])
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


@router.get("/users/{user_id}/cart/items", dependencies=[Depends(require_cart_owner)])
def list_cart_items(user_id: int, session: DatabaseSession) -> list[OrderItem]:
    statement = (
        select(
            ItemRecord.id,
            ItemRecord.name,
            ItemRecord.price,
            ItemRecord.currency,
            CartItemRecord.quantity,
        )
        .join(ItemRecord, CartItemRecord.item_id == ItemRecord.id)
        .where(CartItemRecord.user_id == user_id)
        .order_by(ItemRecord.id)
    )
    return [
        OrderItem(item_id=item_id, name=name, price=price, currency=currency, quantity=quantity)
        for item_id, name, price, currency, quantity in session.execute(statement)
    ]


@router.post(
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
