"""Punto de entrada FastAPI (Persona 1 consolida; Persona 2 amplía routers)."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from .backend_business.api import router as business_router
from .backend_data.database import get_session_factory, mongo_client
from .settings import get_config
from .sync_runtime.routes_internal.events import router as internal_router

app = FastAPI(title="Aerolíneas Rafael Pabón — API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://[::1]:5173",
        "http://localhost:5174",
        "http://127.0.0.1:5174",
        "http://[::1]:5174",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["Content-Disposition"],
)

app.include_router(business_router)
app.include_router(internal_router)


@app.on_event("startup")
def startup_ensure_db_tables() -> None:
    """Ensure all required tables exist on startup (PostgreSQL nodes only)."""
    try:
        from .backend_data.models import Base
        cfg = get_config()
        session_factory = get_session_factory()
        if session_factory is None:
            # MongoDB node (NODE_3)
            if cfg.node_id == "NODE_3":
                try:
                    # Verify MongoDB connection
                    client = mongo_client()
                    client.admin.command("ping")
                    print(f"[startup] MongoDB connection verified on {cfg.node_id}")
                except Exception as mongo_exc:
                    print(
                        f"[startup] WARNING: Could not connect to MongoDB on {cfg.node_id}: {mongo_exc}. "
                        "Make sure MongoDB is running at {cfg.mongodb_url}"
                    )
            return

        # PostgreSQL path
        engine = session_factory.kw.get("bind")
        if engine is not None:
            Base.metadata.create_all(engine)
            print(f"[startup] Database tables ensured on {cfg.node_id}")
    except Exception as exc:  # noqa: BLE001
        print(f"[startup] Warning: Could not ensure database tables: {exc}")

