# Lux Online Shop

Run `uv run lux-online-shop` to serve the frontend and API together. Open `http://127.0.0.1:8000` to browse the catalog, manage items, sign up, and check out. Set `JWT_SECRET` as described below to enable sign-in. The interactive API docs are available at `http://127.0.0.1:8000/docs`.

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
