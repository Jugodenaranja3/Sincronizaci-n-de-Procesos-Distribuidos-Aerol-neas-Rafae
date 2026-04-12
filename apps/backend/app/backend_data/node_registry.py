"""
Distributed node topology registry — seed and upsert helpers.

Seeds the 3 project nodes into PostgreSQL (distributed_nodes table) and
MongoDB (distributed_nodes collection).  Both operations are idempotent:
running them multiple times on an already-populated registry is safe.

Node topology:
  NODE_1  La Paz,   Bolivia   — PostgreSQL  port 5432
  NODE_2  Kyiv,     Ukraine   — PostgreSQL  port 5433
  NODE_3  Beijing,  China     — MongoDB     port 27017

API base URLs are resolved from environment variables using the same
names and defaults as sync_runtime.clients.node_http_client:
  NODE_1_BASE_URL  (default http://127.0.0.1:8001)
  NODE_2_BASE_URL  (default http://127.0.0.1:8002)
  NODE_3_BASE_URL  (default http://127.0.0.1:8003)

Public entry points:
  seed_distributed_nodes_pg(session)  → upsert into PostgreSQL, returns # inserted
  seed_distributed_nodes_mongo()      → upsert into MongoDB, returns # inserted
"""

from __future__ import annotations

import os

from sqlalchemy import select
from sqlalchemy.orm import Session

from .database import get_mongo_db
from .models import DistributedNode
from .time_utils import utc_now_ms


# ---------------------------------------------------------------------------
# Static topology definition
# ---------------------------------------------------------------------------

_NODE_TOPOLOGY = [
    {
        "node_id": "NODE_1",
        "db_engine": "postgresql",
        "host": "localhost",
        "port": 5432,
        "description": "La Paz, Bolivia — NODE_1 (PostgreSQL)",
        "base_url_env": "NODE_1_BASE_URL",
        "base_url_default": "http://127.0.0.1:8001",
    },
    {
        "node_id": "NODE_2",
        "db_engine": "postgresql",
        "host": "localhost",
        "port": 5433,
        "description": "Kyiv, Ukraine — NODE_2 (PostgreSQL)",
        "base_url_env": "NODE_2_BASE_URL",
        "base_url_default": "http://127.0.0.1:8002",
    },
    {
        "node_id": "NODE_3",
        "db_engine": "mongodb",
        "host": "localhost",
        "port": 27017,
        "description": "Beijing, China — NODE_3 (MongoDB)",
        "base_url_env": "NODE_3_BASE_URL",
        "base_url_default": "http://127.0.0.1:8003",
    },
]


def _resolved_rows() -> list[dict]:
    """
    Return the 3 node descriptor dicts with API URLs resolved from env.
    `created_at_utc_ms` is set to the current time at call time; callers
    that do an upsert must not overwrite this field on existing rows.
    """
    now_ms = utc_now_ms()
    rows = []
    for spec in _NODE_TOPOLOGY:
        api_url = os.getenv(spec["base_url_env"], spec["base_url_default"]).rstrip("/")
        rows.append(
            {
                "node_id": spec["node_id"],
                "db_engine": spec["db_engine"],
                "host": spec["host"],
                "port": spec["port"],
                "api_base_url": api_url,
                "description": spec["description"],
                "is_active": True,
                "created_at_utc_ms": now_ms,
                "last_seen_utc_ms": None,
            }
        )
    return rows


# ---------------------------------------------------------------------------
# PostgreSQL
# ---------------------------------------------------------------------------


def seed_distributed_nodes_pg(session: Session) -> int:
    """
    Upsert the 3 node rows into the PostgreSQL ``distributed_nodes`` table.

    - If a row with the same ``node_id`` already exists it is updated in
      place (api_base_url, description, is_active).  ``created_at_utc_ms``
      is preserved from the original insert.
    - New rows are inserted.

    Returns the number of rows actually inserted (not updated).
    """
    rows = _resolved_rows()
    inserted = 0

    for data in rows:
        existing = session.scalar(
            select(DistributedNode).where(DistributedNode.node_id == data["node_id"])
        )
        if existing is not None:
            existing.db_engine = data["db_engine"]
            existing.host = data["host"]
            existing.port = data["port"]
            existing.api_base_url = data["api_base_url"]
            existing.description = data["description"]
            existing.is_active = data["is_active"]
            # last_seen_utc_ms intentionally NOT reset — preserve heartbeat state
        else:
            session.add(DistributedNode(**data))
            inserted += 1

    return inserted


# ---------------------------------------------------------------------------
# MongoDB
# ---------------------------------------------------------------------------


def seed_distributed_nodes_mongo() -> int:
    """
    Upsert the 3 node documents into the MongoDB ``distributed_nodes``
    collection.

    - Existing documents (matched by ``nodeId``) are updated in place.
      ``createdAtUtcMs`` is preserved via ``$setOnInsert``.
    - Missing documents are inserted.

    Returns the number of documents actually inserted (not updated).
    """
    db = get_mongo_db()
    coll = db["distributed_nodes"]
    rows = _resolved_rows()
    inserted = 0

    for data in rows:
        result = coll.update_one(
            {"nodeId": data["node_id"]},
            {
                "$set": {
                    "nodeId": data["node_id"],
                    "dbEngine": data["db_engine"],
                    "host": data["host"],
                    "port": data["port"],
                    "apiBaseUrl": data["api_base_url"],
                    "description": data["description"],
                    "isActive": data["is_active"],
                },
                # createdAtUtcMs is only written on first insert
                "$setOnInsert": {
                    "createdAtUtcMs": data["created_at_utc_ms"],
                    "lastSeenUtcMs": None,
                },
            },
            upsert=True,
        )
        if result.upserted_id is not None:
            inserted += 1

    return inserted
