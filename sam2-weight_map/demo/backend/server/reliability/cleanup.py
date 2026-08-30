from __future__ import annotations

import re
import shutil
import time
from pathlib import Path
from typing import Iterable, List, Set


EXPORT_ID_PATTERN = re.compile(r"^\d{8}T\d{6}Z-[0-9a-f]{8}$")


def cleanup_exports(
    export_root: Path,
    *,
    retention_seconds: int,
    max_retained: int,
    now: float = None,
    protected_export_ids: Iterable[str] = (),
) -> List[str]:
    root = Path(export_root)
    if not root.exists():
        return []
    current_time = time.time() if now is None else float(now)
    protected: Set[str] = set(protected_export_ids)
    candidates = [
        path
        for path in root.iterdir()
        if path.is_dir() and EXPORT_ID_PATTERN.fullmatch(path.name)
    ]
    removed: List[str] = []

    remaining = []
    for path in candidates:
        age = max(0.0, current_time - path.stat().st_mtime)
        if path.name not in protected and age >= max(0, retention_seconds):
            shutil.rmtree(path)
            removed.append(path.name)
        else:
            remaining.append(path)

    remaining.sort(key=lambda path: path.stat().st_mtime, reverse=True)
    keep_count = max(0, int(max_retained))
    protected_count = sum(path.name in protected for path in remaining)
    unprotected_budget = max(0, keep_count - protected_count)
    kept_unprotected = 0
    for path in remaining:
        if path.name in protected:
            continue
        if kept_unprotected < unprotected_budget:
            kept_unprotected += 1
            continue
        shutil.rmtree(path)
        removed.append(path.name)

    return removed
