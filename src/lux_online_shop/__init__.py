import uvicorn


def main() -> None:
    uvicorn.run("lux_online_shop.api:app")
