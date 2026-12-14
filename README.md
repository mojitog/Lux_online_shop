# Lux Online Shop

## Project objectives

Lux Online Shop is a storefront and REST API for managing a product catalog and taking orders. It lets shoppers browse products, create an account, reserve stock in a cart, and check out. Catalog managers can update prices, inventory, and product photos through the same web app.

Adding an item to a cart immediately reduces available stock. Checkout records the order at current prices and clears the cart without deducting stock a second time. Checkout does not process payments.

## Technology stack

| Layer | Technologies |
| --- | --- |
| Storefront | HTML, CSS, and vanilla JavaScript served by FastAPI |
| API | Python 3.13+, FastAPI, Uvicorn, and Pydantic |
| Storage | SQLAlchemy 2 with SQLite or PostgreSQL via Psycopg 3 |
| Authentication | PyJWT for bearer tokens and pwdlib with Argon2 for password hashing |
| Product images | Pillow for upload validation |
| Development | uv for dependencies, pytest for tests, Docker Compose for the app and PostgreSQL |

## API reference

After [starting the app](#how-to-run), open [Swagger UI](http://127.0.0.1:8000/docs) to try requests or download the [OpenAPI schema](http://127.0.0.1:8000/openapi.json). All paths are relative to the storefront origin.

| Method | Path | Purpose | Access |
| --- | --- | --- | --- |
| GET | `/items` | List products and available stock | Public |
| POST | `/items` | Create a product with a photo URL | Public |
| POST | `/items/with-photo` | Create a product with an uploaded photo | Public |
| PUT | `/items/{item_id}` | Update a product using JSON | Public |
| PUT | `/items/{item_id}/with-photo` | Update a product and optionally replace its photo | Public |
| GET | `/items/{item_id}/photo` | Retrieve an uploaded photo | Public |
| DELETE | `/items/{item_id}` | Delete a product unless it is in a cart | Public |
| POST | `/users` | Register an account | Public |
| POST | `/token` | Exchange credentials for a bearer token | Public |
| GET | `/users/me` | Get the signed-in user's profile and ID | Signed in |
| GET | `/users/{user_id}/cart/items` | List cart contents | Cart owner |
| POST | `/users/{user_id}/cart/items` | Reserve stock and add it to the cart | Cart owner |
| POST | `/users/{user_id}/cart/checkout` | Create an order and empty the cart | Cart owner |

## Project tree

```text
.
|-- src/lux_online_shop/
|   |-- __init__.py       # Command-line entry point
|   |-- api.py            # App startup, routers, and static files
|   |-- auth.py           # Passwords and bearer tokens
|   |-- constants.py      # Stock limit and token lifetime
|   |-- database.py       # Connections, sessions, and schema setup
|   |-- dependencies.py   # Shared database dependency
|   |-- models.py         # SQLAlchemy tables
|   |-- photos.py         # Image validation
|   |-- frontend/         # index.html, shop.css, and shop.js
|   |-- routes/           # Catalog, user, and cart endpoints
|   `-- schemas/          # Pydantic request and response models
|-- tests/
|   |-- conftest.py       # Test fixtures
|   `-- test_shop.py      # API tests
|-- .env.example          # Local configuration template
|-- compose.yaml          # App and PostgreSQL services
|-- Dockerfile            # App image
|-- pyproject.toml        # Dependencies and commands
`-- uv.lock              # Locked dependency versions
```

## Requirements

Choose one setup. Both serve the frontend and API together, with no separate frontend build.

- **Local** — Install [uv](https://docs.astral.sh/uv/). The project pins Python 3.13, which uv can install automatically. SQLite is the default.
- **Docker** — Install Docker Desktop or Docker Engine with Docker Compose v2. The containers include Python and PostgreSQL 17.

## How to run

Run commands from the repository root. Both setups use port 8000 by default.

### 1. Configure sign-in

If you don't already have a `.env` file, copy `.env.example` to `.env`. Generate a random signing key using the command for your setup.

**Local**

```sh
uv run python -c "import secrets; print(secrets.token_urlsafe(32))"
```

**Docker**

```sh
docker run --rm python:3.13-slim-bookworm python -c "import secrets; print(secrets.token_urlsafe(32))"
```

Paste the output after `JWT_SECRET=` in `.env`. Keep the key private. Compose requires a nonempty value to start. Sign-in requires at least 32 bytes in either setup.

### 2. Start the shop

**Local with SQLite**

```sh
uv sync --locked
uv run lux-online-shop
```

The app creates its tables on startup. By default, data lives in `shop.db` in the project root. Press Ctrl+C to stop the server.

**Docker with PostgreSQL**

```sh
docker compose up --build -d --wait
```

Compose starts a separate database on its private network and stores data in the `postgres_data` volume. The first run starts with an empty database. Use `docker compose logs -f app` to follow application logs and `docker compose down` to stop the services while keeping the data.

### 3. Try the storefront

Open [Lux Online Shop](http://127.0.0.1:8000/). On a fresh database, use **Manage catalog** to add a product with stock greater than zero. Create an account, sign in, add the product to your cart, and check out.

## API walkthrough

Use [Swagger UI](http://127.0.0.1:8000/docs) and select **Try it out** on each endpoint.

### Create a product

Send this JSON to `POST /items` and save the returned `id`. Replace the example URL with a direct link to your image.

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

Prices must be positive and are returned as decimal strings. Currency codes use three uppercase letters. Stock must be a nonnegative integer. Omitting stock on creation sets it to zero. Omitting it on update preserves the current count.

To upload a photo, use the `/with-photo` endpoints with `multipart/form-data`. Put the product JSON without `photo` in the `details` field and the image file in `photo`. The app stores still JPEG, PNG, or WebP images up to 5 MB and 20 megapixels in the database. Omit the file on PUT to keep the existing photo.

### Register and sign in

Send this JSON to `POST /users`. Passwords must contain 8 to 1,024 characters.

```json
{
  "name": "Anna",
  "lastname": "Muller",
  "email": "anna@example.com",
  "password": "example-password"
}
```

Select **Authorize** and enter the email as `username` and the password as `password`. For other clients, send those fields as form data to `POST /token` and use `Authorization: Bearer <access_token>` on protected requests. Tokens expire after 30 minutes.

### Reserve stock and check out

1. Call `GET /users/me` and use the returned `id` as `{user_id}` in the cart paths.
2. Send `{"item_id": 1, "quantity": 2}` to `POST /users/{user_id}/cart/items`, replacing `1` with the product ID. For a new wallet with 12 units, the response should show `quantity` of 2 and `remaining_stock` of 10.
3. Call `GET /users/{user_id}/cart/items` to review the cart.
4. Call `POST /users/{user_id}/cart/checkout` with no body. A successful response returns `201` with the order ID, user ID, and purchased items.

## Configuration and troubleshooting

| Variable | Applies to | Purpose |
| --- | --- | --- |
| `JWT_SECRET` | Both | Signs tokens. Restart the app after changing it. |
| `DATABASE_URL` | Local | Defaults to `sqlite:///./shop.db`. Compose supplies its own URL. |
| `SHOP_PORT` | Compose | Host port. Set to `8001` if port 8000 is busy and update the browser URL accordingly. |
| `SHOP_DB_PASSWORD` | Compose | Optional URL-safe database password. Set it before the first database startup. |

To use PostgreSQL locally, create the database first and set `DATABASE_URL` in `.env` using your own credentials.

```dotenv
DATABASE_URL=postgresql+psycopg://shop_user:your_password@localhost:5432/lux_shop
```

- **401 Unauthorized** — Sign in again and check the bearer token.
- **409 Conflict** — Check available stock, make sure the cart contains items before checkout, or check whether a product you want to delete is in a cart. A failed reservation leaves stock and cart quantities unchanged.
- **503 during login** — Check that `JWT_SECRET` is set and at least 32 bytes long, then restart the app.

## Tests

```sh
uv run pytest
```

The tests use FastAPI's test client and a fresh in-memory SQLite database for each test. They cover catalog changes, photo uploads, authentication, stock reservations, and checkout.

## Continuous integration (CI)

The [GitHub Actions workflow](.github/workflows/ci.yml) runs on pull requests targeting `main` and pushes to `main`. It runs `uv run --locked pytest` and starts the shop with Docker Compose to check the storefront, JavaScript bundle, and catalog API.

On pushes to `main`, once both checks pass, the workflow publishes the Docker image to GitHub Container Registry (GHCR) with the commit SHA as its tag.

![ci_screenshot](imgs/ci.png)

## Examples

Here are some examples of the application UI:

### Login User

![login user](imgs/login.png)

### Adding an Item

![adding an item](imgs/item%20registration.png)

### Adding an Item to Cart

![adding an item to cart](imgs/adding%20item%20to%20cart.png)