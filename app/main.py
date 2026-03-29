from __future__ import annotations

from fastapi import FastAPI
from prometheus_client import make_asgi_app
from dotenv import load_dotenv

from app.api.auto_apply import router as auto_apply_router
from app.database import Base, engine

load_dotenv()


def create_app() -> FastAPI:
    app = FastAPI(title="AI Job Auto-Apply API", version="1.0.0")
    app.include_router(auto_apply_router)
    app.mount("/metrics", make_asgi_app())
    return app


app = create_app()
Base.metadata.create_all(bind=engine)

