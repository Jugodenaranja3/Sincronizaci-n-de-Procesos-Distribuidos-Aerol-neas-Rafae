"""
Purpose:
Provide the low-level HTTP client used by sync_runtime to communicate with other
nodes through the official internal endpoints. It sends and receives JSON using
the standard response envelope and validates the inner data payloads.
Owner:
Persona 4 - sync_runtime
Inputs:
Internal request models, target node ids, request ids and query parameters.
Outputs:
Validated internal response models or runtime exceptions.
Dependencies:
json
os
urllib
sync_runtime.constants
sync_runtime.internal_models
sync_runtime.internal_errors
Config keys used:
NODE_1_PORT
NODE_2_PORT
NODE_3_PORT
DISTRIBUTED_TIMEOUT_SECONDS
Related endpoints:
POST /internal/v1/events/replicate
POST /internal/v1/events/ack
POST /internal/v1/events/reject
GET /internal/v1/seats/{seatId}/state
POST /internal/v1/state/rebuild
Related entities:
DistributedEvent
SyncReplicaLog
Seat
Common errors:
Wrong target node id, malformed envelope, remote node unavailable, timeout.
"""

from __future__ import annotations

import json
import os
from typing import Any
from urllib import error, parse, request

from ..constants import (
    DEFAULT_HTTP_TIMEOUT_SECONDS,
    HEADER_NODE_ID,
    HEADER_REQUEST_ID,
    INTERNAL_ACK_PATH,
    INTERNAL_REJECT_PATH,
    INTERNAL_REPLICATE_PATH,
    INTERNAL_SEAT_STATE_PATH_TEMPLATE,
    INTERNAL_STATE_REBUILD_PATH,
    NODE_1,
    NODE_2,
    NODE_3,
    VALID_NODE_IDS,
)
from ..internal_errors import (
    InvalidInternalRequestError,
    RemoteNodeUnavailableError,
    ReplicationError,
)
from ..internal_models import (
    AckRequest,
    AckResponse,
    RebuildStateRequest,
    RebuildStateResponse,
    RejectRequest,
    RejectResponse,
    ReplicateEventRequest,
    ReplicateEventResponse,
    SeatStateResponse,
)


class NodeHttpClient:
    """
    HTTP client for node-to-node communication using the official internal API.
    """

    def __init__(self, timeout_seconds: int | None = None) -> None:
        self.timeout_seconds = timeout_seconds or self._read_default_timeout_seconds()

    def post_replicate(
        self,
        payload: ReplicateEventRequest,
        request_id: str,
        source_node_id: str,
    ) -> ReplicateEventResponse:
        response_data = self._post_json(
            target_node_id=payload.targetNodeId,
            path=INTERNAL_REPLICATE_PATH,
            body=payload.model_dump(),
            request_id=request_id,
            source_node_id=source_node_id,
        )
        return ReplicateEventResponse.model_validate(response_data)

    def post_ack(
        self,
        payload: AckRequest,
        request_id: str,
        source_node_id: str,
    ) -> AckResponse:
        response_data = self._post_json(
            target_node_id=payload.targetNodeId,
            path=INTERNAL_ACK_PATH,
            body=payload.model_dump(),
            request_id=request_id,
            source_node_id=source_node_id,
        )
        return AckResponse.model_validate(response_data)

    def post_reject(
        self,
        payload: RejectRequest,
        request_id: str,
        source_node_id: str,
    ) -> RejectResponse:
        response_data = self._post_json(
            target_node_id=payload.targetNodeId,
            path=INTERNAL_REJECT_PATH,
            body=payload.model_dump(),
            request_id=request_id,
            source_node_id=source_node_id,
        )
        return RejectResponse.model_validate(response_data)

    def get_seat_state(
        self,
        target_node_id: str,
        seat_id: str,
        flight_id: str,
        requesting_node_id: str,
        request_id: str,
    ) -> SeatStateResponse:
        query = parse.urlencode(
            {
                "flightId": flight_id,
                "requestingNodeId": requesting_node_id,
            }
        )
        path = INTERNAL_SEAT_STATE_PATH_TEMPLATE.format(seatId=seat_id)
        response_data = self._get_json(
            target_node_id=target_node_id,
            path=f"{path}?{query}",
            request_id=request_id,
            source_node_id=requesting_node_id,
        )
        return SeatStateResponse.model_validate(response_data)

    def post_rebuild(
        self,
        target_node_id: str,
        payload: RebuildStateRequest,
        request_id: str,
        source_node_id: str,
    ) -> RebuildStateResponse:
        response_data = self._post_json(
            target_node_id=target_node_id,
            path=INTERNAL_STATE_REBUILD_PATH,
            body=payload.model_dump(),
            request_id=request_id,
            source_node_id=source_node_id,
        )
        return RebuildStateResponse.model_validate(response_data)

    def _post_json(
        self,
        target_node_id: str,
        path: str,
        body: dict[str, Any],
        request_id: str,
        source_node_id: str,
    ) -> dict[str, Any]:
        base_url = self._resolve_base_url(target_node_id)
        url = f"{base_url}{path}"

        payload_bytes = json.dumps(body).encode("utf-8")
        req = request.Request(
            url=url,
            data=payload_bytes,
            headers=self._build_headers(request_id=request_id, source_node_id=source_node_id),
            method="POST",
        )

        try:
            with request.urlopen(req, timeout=self.timeout_seconds) as response:
                raw = response.read().decode("utf-8")
                envelope = json.loads(raw)
                return self._extract_data_from_envelope(envelope)
        except error.HTTPError as exc:
            raise ReplicationError(
                f"HTTP error calling {url}: {exc.code} {exc.reason}"
            ) from exc
        except error.URLError as exc:
            raise RemoteNodeUnavailableError(
                f"Could not reach target node {target_node_id} at {url}"
            ) from exc
        except json.JSONDecodeError as exc:
            raise InvalidInternalRequestError(
                f"Invalid JSON response received from {url}"
            ) from exc

    def _get_json(
        self,
        target_node_id: str,
        path: str,
        request_id: str,
        source_node_id: str,
    ) -> dict[str, Any]:
        base_url = self._resolve_base_url(target_node_id)
        url = f"{base_url}{path}"

        req = request.Request(
            url=url,
            headers=self._build_headers(request_id=request_id, source_node_id=source_node_id),
            method="GET",
        )

        try:
            with request.urlopen(req, timeout=self.timeout_seconds) as response:
                raw = response.read().decode("utf-8")
                envelope = json.loads(raw)
                return self._extract_data_from_envelope(envelope)
        except error.HTTPError as exc:
            raise ReplicationError(
                f"HTTP error calling {url}: {exc.code} {exc.reason}"
            ) from exc
        except error.URLError as exc:
            raise RemoteNodeUnavailableError(
                f"Could not reach target node {target_node_id} at {url}"
            ) from exc
        except json.JSONDecodeError as exc:
            raise InvalidInternalRequestError(
                f"Invalid JSON response received from {url}"
            ) from exc

    def _extract_data_from_envelope(self, envelope: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(envelope, dict):
            raise InvalidInternalRequestError("Internal response envelope must be a JSON object")

        if "success" not in envelope or "data" not in envelope:
            raise InvalidInternalRequestError(
                "Internal response envelope must contain at least success and data"
            )

        if envelope.get("success") is not True:
            errors = envelope.get("errors", [])
            message = envelope.get("message", "Internal request failed")
            raise ReplicationError(f"{message}. Errors: {errors}")

        data = envelope.get("data")
        if not isinstance(data, dict):
            raise InvalidInternalRequestError("Internal response data must be an object")

        return data

    def _build_headers(self, request_id: str, source_node_id: str) -> dict[str, str]:
        return {
            "Content-Type": "application/json",
            "Accept": "application/json",
            HEADER_REQUEST_ID: request_id,
            HEADER_NODE_ID: source_node_id,
        }

    def _resolve_base_url(self, node_id: str) -> str:
        if node_id not in VALID_NODE_IDS:
            raise InvalidInternalRequestError(
                f"Invalid target node id: {node_id}. Valid values: {VALID_NODE_IDS}"
            )

        env_map = {
            NODE_1: os.getenv("NODE_1_BASE_URL", "http://127.0.0.1:8001"),
            NODE_2: os.getenv("NODE_2_BASE_URL", "http://127.0.0.1:8002"),
            NODE_3: os.getenv("NODE_3_BASE_URL", "http://127.0.0.1:8003"),
        }
        return env_map[node_id].rstrip("/")

    def _read_default_timeout_seconds(self) -> int:
        raw_value = os.getenv("DISTRIBUTED_TIMEOUT_SECONDS", str(DEFAULT_HTTP_TIMEOUT_SECONDS))
        try:
            parsed = int(raw_value)
            return parsed if parsed > 0 else DEFAULT_HTTP_TIMEOUT_SECONDS
        except ValueError:
            return DEFAULT_HTTP_TIMEOUT_SECONDS