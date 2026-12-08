import os

from dotenv import load_dotenv
from sqlalchemy import create_engine, inspect
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker

from .models import STOCK_CHECK, Base

load_dotenv()
database_url = make_url(os.getenv("DATABASE_URL", "sqlite:///./shop.db"))
if database_url.drivername in {"postgres", "postgresql"}:
    database_url = database_url.set(drivername="postgresql+psycopg")

engine = create_engine(database_url)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


def initialize_database() -> None:
    with engine.begin() as connection:
        Base.metadata.create_all(connection)
        if not any(column["name"] == "stock" for column in inspect(connection).get_columns("items")):
            connection.exec_driver_sql(
                "ALTER TABLE items ADD COLUMN stock INTEGER NOT NULL DEFAULT 0 "
                f"CONSTRAINT items_stock_range CHECK ({STOCK_CHECK})"
            )
