"""
Shared runtime service singletons for sync_runtime.

This module is the single place where module-level runtime service instances
are created.  Both the internal route handlers (routes_internal/events.py)
and the business API (backend_business/api.py) must import from here so
they share the SAME AckService, RejectService, and DistributedOperationService.

Why shared singletons matter:
  - DistributedOperationService.finalize_distributed_operation() checks the
    ACK/REJECT registry state.
  - ACKs and REJECTs arrive via the /internal/v1/events/ack|reject endpoints
    and are registered on the shared ack_service / reject_service.
  - If the business API used a different DistributedOperationService instance
    the ACK counts would always be 0 (wrong instance).

Usage:
    from ..sync_runtime.runtime_context import get_distributed_operation_service

    dos = get_distributed_operation_service()
    result = dos.start_distributed_operation(...)
"""

from __future__ import annotations

import os

from .constants import NODE_1
from .logging_runtime.distributed_logger import DistributedRuntimeLogger
from .services.ack_service import AckService
from .services.distributed_operation_service import DistributedOperationService
from .services.reject_service import RejectService
from .services.replication_service import ReplicationService

# ---------------------------------------------------------------------------
# Resolve current node ID once at import time (same as events.py does).
# ---------------------------------------------------------------------------

_CURRENT_NODE_ID: str = os.getenv("NODE_ID", NODE_1)

# ---------------------------------------------------------------------------
# Module-level singletons — created once per process, shared everywhere.
# ---------------------------------------------------------------------------

_logger = DistributedRuntimeLogger()
_ack_service = AckService(logger=_logger)
_reject_service = RejectService(logger=_logger)
_replication_service = ReplicationService(logger=_logger)

_distributed_operation_service = DistributedOperationService(
    node_id=_CURRENT_NODE_ID,
    replication_service=_replication_service,
    ack_service=_ack_service,
    reject_service=_reject_service,
    logger=_logger,
)


# ---------------------------------------------------------------------------
# Accessor functions (allows mocking in tests without module-level patching).
# ---------------------------------------------------------------------------


def get_current_node_id() -> str:
    return _CURRENT_NODE_ID


def get_logger() -> DistributedRuntimeLogger:
    return _logger


def get_ack_service() -> AckService:
    return _ack_service


def get_reject_service() -> RejectService:
    return _reject_service


def get_replication_service() -> ReplicationService:
    return _replication_service


def get_distributed_operation_service() -> DistributedOperationService:
    return _distributed_operation_service
