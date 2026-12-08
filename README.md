# Lux Online Shop

Run the FastAPI backend with `uv run lux-online-shop`. Open the interactive API docs at `http://127.0.0.1:8000/docs` to try the endpoints.

| Method | Path | Purpose |
| --- | --- | --- |
| POST | `/items` | Create an item and return its ID |
| GET | `/items` | List all items |
| PUT | `/items/{item_id}` | Replace an item's fields. Returns 404 if the ID is unknown. |
| POST | `/users` | Create a user and return their ID |

Both item operations that accept a body use the same fields.

```json
{
  "name": "Leather wallet",
  "price": "39.90",
  "currency": "EUR",
  "description": "A black leather wallet",
  "photo": "https://example.com/wallet.jpg"
}
```

Prices must be positive and are returned as decimal strings. Currency uses three uppercase letters. The photo field accepts an HTTP or HTTPS URL.

```json
{
  "name": "Anna",
  "lastname": "Muller",
  "email": "anna@example.com"
}
```

Items and users are stored in memory and cleared when the server restarts.
