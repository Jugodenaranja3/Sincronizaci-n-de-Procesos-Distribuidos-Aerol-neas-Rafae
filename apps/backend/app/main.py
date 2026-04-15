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
)

app.include_router(business_router)
app.include_router(internal_router)


@app.get("/health")
def health() -> dict:
    cfg = get_config()
    out: dict = {
        "nodeId": cfg.node_id,
        "postgres": None,
        "mongo": False,
        "publicRoutesLoaded": True,
        "internalRoutesLoaded": True,
    }

    factory = get_session_factory()
    if factory is None:
        out["postgres"] = None
    else:
        try:
            with factory() as s:
                s.execute(text("SELECT 1"))
            out["postgres"] = True
        except Exception as e:
            out["postgres"] = False
            out["postgresError"] = str(e)

    try:
        mongo_client().admin.command("ping")
        out["mongo"] = True
    except Exception as e:
        out["mongo"] = False
        out["mongoError"] = str(e)

    return out