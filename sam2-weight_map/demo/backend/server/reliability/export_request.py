from __future__ import annotations

from typing import Any, Tuple


def parse_export_request(payload: Any) -> Tuple[str, int]:
    if not isinstance(payload, dict):
        raise ValueError("Request body must be a JSON object")
    session_id = payload.get("session_id")
    if not isinstance(session_id, str) or not session_id.strip():
        raise ValueError("session_id is required")
    object_value = payload.get("object_id", 0)
    if isinstance(object_value, bool):
        raise ValueError("object_id must be an integer")
    try:
        object_id = int(object_value)
    except (TypeError, ValueError) as exc:
        raise ValueError("object_id must be an integer") from exc
    return session_id.strip(), object_id
