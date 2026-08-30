#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Optional, Sequence

from medical3d.pipeline import run_pipeline_from_paths


def parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Export a binary SAM2 mask series as NPZ/NIfTI volumes, create a "
            "marching-cubes mesh, and optionally evaluate Dice/IoU."
        )
    )
    parser.add_argument("--mask-dir", required=True, help="PNG mask directory or NPZ/NIfTI volume")
    parser.add_argument("--dicom-dir", help="DICOM series used for spacing, origin, and orientation")
    parser.add_argument("--ground-truth-dir", help="Ground-truth PNG directory or NPZ/NIfTI volume")
    parser.add_argument("--output-dir", default="output/segmentations/offline-export")
    parser.add_argument("--pattern", default="out_*.png")
    parser.add_argument("--threshold", type=int, default=0)
    return parser.parse_args(argv)


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = parse_args(argv)
    try:
        report = run_pipeline_from_paths(
            mask_source=Path(args.mask_dir),
            output_dir=Path(args.output_dir),
            dicom_dir=Path(args.dicom_dir) if args.dicom_dir else None,
            ground_truth_source=(
                Path(args.ground_truth_dir) if args.ground_truth_dir else None
            ),
            pattern=args.pattern,
            threshold=args.threshold,
            provenance={"entrypoint": "medical_segmentation_pipeline.py"},
        )
    except (OSError, RuntimeError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    summary = {
        "output_dir": report["output_dir"],
        "spatial_status": report["manifest"]["spatial"]["status"],
        "foreground_voxels": report["manifest"]["volume"]["foreground_voxels"],
        "mesh_vertices": report["manifest"]["mesh"]["vertices"],
        "mesh_faces": report["manifest"]["mesh"]["faces"],
        "metrics": report["metrics"],
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
