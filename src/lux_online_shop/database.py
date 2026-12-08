import os

from dotenv import load_dotenv
from sqlalchemy import BigInteger, CheckConstraint, ForeignKey, Text, create_engine, inspect, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

load_dotenv()
database_url = make_url(os.getenv("DATABASE_URL", "sqlite:///./shop.db"))
if database_url.drivername in {"postgres", "postgresql"}:
    database_url = database_url.set(drivername="postgresql+psycopg")

engine = create_engine(database_url)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)
MAX_STOCK = 2_147_483_647
STOCK_CHECK = f"stock BETWEEN 0 AND {MAX_STOCK}"


class Base(DeclarativeBase):
    pass


class ItemRecord(Base):
    __tablename__ = "items"
    __table_args__ = (CheckConstraint(STOCK_CHECK, name="items_stock_range"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(Text)
    # Store decimal strings so both SQLite and PostgreSQL preserve exact values.
    price: Mapped[str] = mapped_column(Text)
    currency: Mapped[str] = mapped_column(Text)
    description: Mapped[str] = mapped_column(Text)
    photo: Mapped[str] = mapped_column(Text)
    stock: Mapped[int] = mapped_column(server_default=text("0"))


class UserRecord(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(Text)
    lastname: Mapped[str] = mapped_column(Text)
    email: Mapped[str] = mapped_column(Text)
    password_hash: Mapped[str] = mapped_column(Text)


class CartItemRecord(Base):
    __tablename__ = "cart_items"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    item_id: Mapped[int] = mapped_column(ForeignKey("items.id"), primary_key=True)
    quantity: Mapped[int] = mapped_column(BigInteger)


class OrderRecord(Base):
    __tablename__ = "orders"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))


class OrderItemRecord(Base):
    __tablename__ = "order_items"

    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id"), primary_key=True)
    # Keep a snapshot so an order survives catalog changes and deletions.
    item_id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(Text)
    price: Mapped[str] = mapped_column(Text)
    currency: Mapped[str] = mapped_column(Text)
    quantity: Mapped[int] = mapped_column(BigInteger)


def initialize_database() -> None:
    with engine.begin() as connection:
        Base.metadata.create_all(connection)
        if not any(column["name"] == "stock" for column in inspect(connection).get_columns("items")):
            connection.exec_driver_sql(
                "ALTER TABLE items ADD COLUMN stock INTEGER NOT NULL DEFAULT 0 "
                f"CONSTRAINT items_stock_range CHECK ({STOCK_CHECK})"
            )
