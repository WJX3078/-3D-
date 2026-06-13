#!/usr/bin/env python3
import argparse
import json
from pathlib import Path
from typing import Dict, List


DEFAULT_LARGE_FILE_MB = 50
SENSITIVE_CANDIDATES = (
    "today_messages.json",
    "p2p_messages.json",
    "my_messages.json",
    "at_me_messages.json",
    "today_at_me.json",
    "today_p2p.json",
    "all_relevant_messages.txt",
    "simplified_messages.txt",
)


def file_size_mb(path: Path) -> float:
    return path.stat().st_size / (1024 * 1024)


def find_large_files(root: Path, threshold_mb: int) -> List[Dict[str, object]]:
    large_files = []
    for path in root.rglob("*"):
        if not path.is_file():
            continue
        if ".git" in path.parts or "node_modules" in path.parts:
            continue
        size_mb = file_size_mb(path)
        if size_mb >= threshold_mb:
            large_files.append(
                {
                    "path": str(path.relative_to(root)),
                    "size_mb": round(size_mb, 2),
                }
            )
    return sorted(large_files, key=lambda item: item["size_mb"], reverse=True)


def find_sensitive_candidates(root: Path) -> List[str]:
    return [
        name
        for name in SENSITIVE_CANDIDATES
        if (root / name).exists()
    ]


def checkpoint_status(root: Path) -> Dict[str, object]:
    root_checkpoint = root / "checkpoint_390.pt"
    sam2_checkpoint = root / "sam2-weight_map" / "checkpoints" / "checkpoint_390.pt"
    return {
        "root_checkpoint_exists": root_checkpoint.exists(),
        "sam2_checkpoint_exists": sam2_checkpoint.exists(),
        "duplicate_runtime_checkpoint": root_checkpoint.exists() and sam2_checkpoint.exists(),
        "canonical_runtime_checkpoint": str(sam2_checkpoint.relative_to(root)),
    }


def build_report(root: Path, threshold_mb: int) -> Dict[str, object]:
    return {
        "root": str(root),
        "large_file_threshold_mb": threshold_mb,
        "large_files": find_large_files(root, threshold_mb),
        "checkpoint_status": checkpoint_status(root),
        "sensitive_candidates": find_sensitive_candidates(root),
        "recommended_action": (
            "Keep source, scripts, docs, and tiny samples in the shareable project; "
            "store checkpoints, raw datasets, zip archives, and generated outputs externally."
        ),
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Audit the project for shareable packaging risks.")
    parser.add_argument("--root", default=Path(__file__).resolve().parents[1])
    parser.add_argument("--large-file-mb", type=int, default=DEFAULT_LARGE_FILE_MB)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    root = Path(args.root).expanduser().resolve()
    print(json.dumps(build_report(root, args.large_file_mb), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
