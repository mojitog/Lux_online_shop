from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from .database import initialize_database
from .routes import cart, items, users


@asynccontextmanager
async def lifespan(app: FastAPI):
    initialize_database()
    yield


app = FastAPI(title="Lux Online Shop", lifespan=lifespan)
frontend = Path(__file__).with_name("frontend")
app.mount("/assets", StaticFiles(directory=frontend), name="assets")
app.include_router(items.router)
app.include_router(users.router)
app.include_router(cart.router)


@app.exception_handler(RequestValidationError)
async def handle_validation_error(request: Request, exc: RequestValidationError):
    if request.scope.get("endpoint") in {users.create_user, users.login}:
        errors = [
            {key: value for key, value in error.items() if key != "input"}
            for error in exc.errors()
        ]
        return JSONResponse(status_code=422, content={"detail": jsonable_encoder(errors)})

    return await request_validation_exception_handler(request, exc)


@app.get("/", include_in_schema=False)
def shop() -> FileResponse:
    return FileResponse(frontend / "index.html")
