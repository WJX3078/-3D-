#!/usr/bin/env python3
"""
3D点云转mesh网格 - 轻量版
只处理前50张图像，避免内存问题
"""

import numpy as np
import open3d as o3d
from pathlib import Path
from PIL import Image

import workflow_paths as paths


def load_png_series(directory, num_images=50):
    """加载PNG图像序列"""
    directory = Path(directory)
    
    png_files = sorted(directory.glob('out_*.png'))
    
    if not png_files:
        raise ValueError(f"在 {directory} 中未找到图像")
    
    png_files = png_files[:num_images]
    print(f"正在加载 {len(png_files)} 张图像...")
    
    slices = []
    for png_file in png_files:
        img = Image.open(png_file).convert('L')
        slices.append(np.array(img))
    
    volume = np.stack(slices)
    print(f"体积形状: {volume.shape}")
    return volume


def extract_and_save_point_cloud(
    volume,
    threshold=80,
    output_dir=None,
    voxel_size=3.0,
    output_filename="point_cloud.ply",
):
    """提取点云并保存"""
    output_dir = Path(output_dir or paths.OUTPUT_CT_LIGHT_DIR)
    output_dir.mkdir(parents=True, exist_ok=True)
    
    print(f"正在使用阈值 {threshold} 提取点云...")
    
    points = []
    for z in range(volume.shape[0]):
        slice_img = volume[z]
        y_coords, x_coords = np.where(slice_img > threshold)
        for x, y in zip(x_coords, y_coords):
            points.append([x, y, z * 2.0])
    
    points = np.array(points)
    print(f"提取到 {len(points)} 个点")
    
    if len(points) == 0:
        print("未提取到点，尝试降低阈值...")
        return None
    
    pcd = o3d.geometry.PointCloud()
    pcd.points = o3d.utility.Vector3dVector(points)
    
    z_min, z_max = points[:, 2].min(), points[:, 2].max()
    colors = np.zeros((points.shape[0], 3))
    colors[:, 0] = (points[:, 2] - z_min) / (z_max - z_min)
    colors[:, 1] = 0.5
    colors[:, 2] = 1 - colors[:, 0]
    pcd.colors = o3d.utility.Vector3dVector(colors)
    
    print("正在下采样...")
    pcd = pcd.voxel_down_sample(voxel_size=voxel_size)
    print(f"下采样后: {len(pcd.points)} 个点")
    
    output_file = output_dir / output_filename
    o3d.io.write_point_cloud(str(output_file), pcd)
    print(f"✅ 点云已保存到: {output_file}")
    
    return pcd


def main():
    input_dir = paths.CT_IMAGES_DIR
    output_dir = paths.OUTPUT_CT_LIGHT_DIR
    
    print("=" * 60)
    print("  3D点云生成 (轻量版)")
    print("=" * 60)
    
    volume = load_png_series(input_dir, num_images=50)
    
    pcd = extract_and_save_point_cloud(volume, threshold=80, output_dir=output_dir)
    
    if pcd is not None:
        print("\n" + "=" * 60)
        print("  完成！")
        print("=" * 60)
        print(f"\n生成的点云: {output_dir}/point_cloud.ply")


if __name__ == "__main__":
    main()
