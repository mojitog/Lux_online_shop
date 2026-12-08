# Lux Online Shop

Run `uv run lux-online-shop` to serve the frontend and API together. Open `http://127.0.0.1:8000` to browse the catalog, manage items, sign up, and check out. Set `JWT_SECRET` as described below to enable sign-in. The interactive API docs are available at `http://127.0.0.1:8000/docs`.

### Run with Docker

Start Docker Desktop and set `JWT_SECRET` in `.env` as described under Login. From the project directory, run:

```sh
docker compose up --build -d --wait
```

Open `http://127.0.0.1:8000`. One container serves the storefront and API. A second runs PostgreSQL on the private Compose network. Compose uses its own database and keeps users, products, photos, and orders in the `postgres_data` named volume. It starts with a fresh database the first time.

Set `SHOP_PORT` in `.env` to choose a different host port. To override the local database password, set `SHOP_DB_PASSWORD` to a URL-safe value before the first start. The stack uses its own connection settings in Compose.

Run `docker compose logs -f app` to view app logs and `docker compose down` to stop the stack while keeping its data.

### Project layout

- `api.py` creates the FastAPI app, connects the routers, and serves the storefront.
- `routes/` contains the user, item, and cart endpoints.
- `schemas/` contains the Pydantic request and response models, grouped by feature.
- `models.py` defines the SQLAlchemy tables. `database.py` manages connections, sessions, and startup schema updates.
- `auth.py` handles passwords and bearer tokens. `photos.py` validates uploaded images.
- `frontend/` contains the storefront HTML, CSS, and JavaScript.

### Run the tests

Run `uv run pytest` from the project directory. The tests use FastAPI's test client and a fresh in-memory SQLite database for each test. They cover catalog changes, login, cart reservations and checkout, and photo uploads.

### Database and API

Set `DATABASE_URL` in `.env` or in the environment to use a dedicated PostgreSQL database. The database must already exist. The app creates the `users`, `items`, and `cart_items` tables on startup. If no URL is set, the app uses a local SQLite database at `shop.db`.

```dotenv
DATABASE_URL=postgresql+psycopg://shop_user:your_password@localhost:5432/lux_shop
```

| Method | Path | Purpose |
| --- | --- | --- |
| POST | `/items` | Create an item and return its ID |
| GET | `/items` | List all items |
| PUT | `/items/{item_id}` | Replace an item's fields. Returns 404 if the ID is unknown. |
| DELETE | `/items/{item_id}` | Delete a catalog item. Returns 204 on success, 404 if missing, or 409 if the item is in a cart. |
| POST | `/users` | Create a user and return their ID |
| POST | `/token` | Log in with email and password and get a bearer token |
| GET | `/users/me` | Return the authenticated user's profile |
| GET | `/users/{user_id}/cart/items` | List the signed-in user's cart items |
| POST | `/users/{user_id}/cart/items` | Add an item to the user's cart and deduct stock |
| POST | `/users/{user_id}/cart/checkout` | Confirm the purchase, create an order, and clear the cart |

Both item operations that accept a body use the same fields.

```json
{
  "name": "Leather wallet",
  "price": "39.90",
  "currency": "EUR",
  "description": "A black leather wallet",
  "photo": "https://example.com/wallet.jpg",
  "stock": 12
}
```

Prices must be positive and are returned as decimal strings. Currency uses three uppercase letters. The photo field accepts an HTTP or HTTPS URL.

In **Manage catalog**, use **Upload photo** to choose a still JPEG, PNG, or WebP file up to 5 MB and 20 megapixels. Uploaded photos are stored in the shop database. You can also enter a photo URL. When editing an item with an uploaded photo, leave both photo inputs empty to keep it.

For file uploads through the API, use `POST /items/with-photo` or `PUT /items/{item_id}/with-photo`. Send multipart form data with a `details` field containing the item JSON without `photo`, plus a `photo` file field. The file is optional on PUT to keep the current photo. Uploaded items return a same-origin path such as `/items/1/photo`.

`stock` is the available quantity and must be a non-negative integer. New items without a stock count start at zero. Existing databases receive the new column on startup, with existing items also starting at zero. Omitting `stock` from a PUT request keeps that item's current count.

```json
{
  "name": "Anna",
  "lastname": "Muller",
  "email": "anna@example.com",
  "password": "example-password"
}
```

Passwords must contain 8 to 1,024 characters. The database stores an Argon2id hash, and the user response includes only the ID, name, last name, and email.

To add two units of item 1 to a user's cart, send `{"item_id": 1, "quantity": 2}` to the cart endpoint. It returns `item_id`, the total `quantity` of that item in the cart, and `remaining_stock`. An unknown user or item returns 404. Insufficient stock returns 409 and leaves the cart and stock as they were.

Checkout takes no request body. It returns 201 with the order ID, user ID, and purchased items, including their quantities and prices at checkout. The app creates the `orders` and `order_items` tables on startup. Checkout finalizes the stock already deducted when the items were added to the cart. An unknown user returns 404 and an empty cart returns 409.

### Login

Generate a signing key with `python -c "import secrets; print(secrets.token_urlsafe(32))"` and set it as `JWT_SECRET` in your local `.env` or environment. Restart the app after changing the key.

Use **Authorize** in the API docs, or send form data to `POST /token` with the account email as `username` and the account password as `password`. Use the returned `access_token` in the `Authorization: Bearer <token>` header. Tokens expire after 30 minutes. Use `GET /users/me` to get your user ID. Adding to a cart and checking out require a token for the user ID in the URL.
