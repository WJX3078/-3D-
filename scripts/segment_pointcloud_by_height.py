#!/usr/bin/env python3
import argparse
from pathlib import Path

import numpy as np
import open3d as o3d


def load_point_cloud(path: Path) -> o3d.geometry.PointCloud:
    pcd = o3d.io.read_point_cloud(str(path))
    if len(pcd.points) == 0:
        raise ValueError(f"Point cloud is empty or unreadable: {path}")
    return pcd


def segment_by_height(
    pcd: o3d.geometry.PointCloud,
    *,
    num_segments: int,
    output_dir: Path,
) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    points = np.asarray(pcd.points)
    colors = np.asarray(pcd.colors) if len(pcd.colors) == len(pcd.points) else None

    z_min = float(points[:, 2].min())
    z_max = float(points[:, 2].max())
    edges = np.linspace(z_min, z_max, num_segments + 1)

    all_points = []
    all_ids = []
    summary = []

    for index in range(num_segments):
        start = edges[index]
        end = edges[index + 1]
        if index == num_segments - 1:
            mask = (points[:, 2] >= start) & (points[:, 2] <= end)
        else:
            mask = (points[:, 2] >= start) & (points[:, 2] < end)

        segment_points = points[mask]
        if len(segment_points) == 0:
            continue

        segment_pcd = o3d.geometry.PointCloud()
        segment_pcd.points = o3d.utility.Vector3dVector(segment_points)
        if colors is not None:
            segment_pcd.colors = o3d.utility.Vector3dVector(colors[mask])

        segment_id = index + 1
        segment_path = output_dir / f"segment_{segment_id:02d}.ply"
        o3d.io.write_point_cloud(str(segment_path), segment_pcd)

        all_points.append(segment_points)
        all_ids.append(np.full((len(segment_points), 1), segment_id))
        summary.append((segment_id, len(segment_points), start, end, segment_path))

    np.savez(
        output_dir / "height_segments.npz",
        points=np.vstack(all_points),
        ids=np.vstack(all_ids),
    )

    for segment_id, count, start, end, segment_path in summary:
        print(
            f"segment {segment_id}: {count} points, "
            f"z=[{start:.2f}, {end:.2f}], file={segment_path}"
        )
    print(f"saved labels: {output_dir / 'height_segments.npz'}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Segment a point cloud into height bands.")
    parser.add_argument(
        "--input",
        default="output/bone_pointcloud_raw.ply",
        help="Input point cloud path.",
    )
    parser.add_argument(
        "--output-dir",
        default="output/processed/height_segments",
        help="Directory for segmented outputs.",
    )
    parser.add_argument("--segments", type=int, default=3)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    input_path = Path(args.input)
    if not input_path.exists():
        input_path = Path("output/processed/point_cloud.ply")
    pcd = load_point_cloud(input_path)
    print(f"loaded: {input_path} ({len(pcd.points)} points)")
    segment_by_height(
        pcd,
        num_segments=args.segments,
        output_dir=Path(args.output_dir),
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
