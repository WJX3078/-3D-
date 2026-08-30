from __future__ import annotations

from typing import Any, Dict, List


def select_session_ids_to_remove(
    session_states: Dict[str, Dict[str, Any]],
    *,
    now: float,
    ttl_seconds: float,
    max_live_sessions: int,
    incoming_sessions: int = 0,
) -> List[str]:
    ordered = sorted(
        session_states.items(),
        key=lambda item: float(item[1].get("last_access", item[1].get("created_at", 0.0))),
    )
    expired = [
        session_id
        for session_id, state in ordered
        if now - float(state.get("last_access", state.get("created_at", 0.0)))
        >= max(0.0, ttl_seconds)
    ]
    removed = list(expired)
    remaining = [session_id for session_id, _ in ordered if session_id not in set(expired)]
    allowed_existing = max(0, int(max_live_sessions) - max(0, int(incoming_sessions)))
    overflow = max(0, len(remaining) - allowed_existing)
    removed.extend(remaining[:overflow])
    return removed
