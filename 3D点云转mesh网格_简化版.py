#!/usr/bin/env python3
"""
3D点云转mesh网格 - 简化版（不依赖skimage）
从CT图像文件夹读取PNG图像，生成点云并转换为mesh
"""

import numpy as np
import open3d as o3d
from pathlib import Path
from PIL import Image

import workflow_paths as paths


def load_png_series(directory):
    """加载PNG图像序列并构建3D体素网格"""
    directory = Path(directory)
    
    png_files = sorted(directory.glob('out_*.png'))
    
    if not png_files:
        raise ValueError(f"在 {directory} 中未找到 out_*.png 文件")
    
    print(f"正在加载 {len(png_files)} 张图像...")
    
    slices = []
    for png_file in png_files:
        try:
            img = Image.open(png_file).convert('L')
            img_array = np.array(img)
            slices.append(img_array)
        except Exception as e:
            print(f"Error reading {png_file}: {e}")
    
    volume = np.stack(slices)
    spacing = (1.0, 1.0, 1.0)
    
    print(f"加载完成，体积形状: {volume.shape}")
    return volume, spacing


def extract_point_cloud_simple(volume, threshold=100):
    """简单的点云提取方法 - 基于阈值"""
    print(f"正在使用阈值 {threshold} 提取点云...")
    
    z_coords, y_coords, x_coords = np.where(volume > threshold)
    
    points = np.column_stack((x_coords, y_coords, z_coords))
    
    pcd = o3d.geometry.PointCloud()
    pcd.points = o3d.utility.Vector3dVector(points)
    
    z_min, z_max = points[:, 2].min(), points[:, 2].max()
    colors = np.zeros((points.shape[0], 3))
    colors[:, 0] = (points[:, 2] - z_min) / (z_max - z_min)
    colors[:, 1] = 0.5
    colors[:, 2] = 1 - colors[:, 0]
    pcd.colors = o3d.utility.Vector3dVector(colors)
    
    print(f"提取点云完成，包含 {len(pcd.points)} 个点")
    return pcd


def reconstruct_mesh(pcd):
    """从点云重建网格"""
    print("正在重建网格...")
    
    if len(pcd.points) == 0:
        raise ValueError("点云为空，无法重建网格")
    
    distances = pcd.compute_nearest_neighbor_distance()
    avg_dist = np.mean(distances)
    radius = 3 * avg_dist
    
    print(f"平均距离: {avg_dist:.4f}, 半径: {radius:.4f}")
    
    try:
        bpa_mesh = o3d.geometry.TriangleMesh.create_from_point_cloud_ball_pivoting(
            pcd, o3d.utility.DoubleVector([radius, radius * 2])
        )
        
        bpa_mesh.remove_degenerate_triangles()
        bpa_mesh.remove_duplicated_triangles()
        bpa_mesh.remove_duplicated_vertices()
        
        print(f"BPA网格: {len(bpa_mesh.triangles)} 个三角形")
    except Exception as e:
        print(f"BPA重建失败: {e}")
        bpa_mesh = o3d.geometry.TriangleMesh()
    
    try:
        poisson_mesh, densities = o3d.geometry.TriangleMesh.create_from_point_cloud_poisson(
            pcd, depth=9
        )
        
        bbox = pcd.get_axis_aligned_bounding_box()
        poisson_mesh = poisson_mesh.crop(bbox)
        
        print(f"泊松网格: {len(poisson_mesh.triangles)} 个三角形")
    except Exception as e:
        print(f"泊松重建失败: {e}")
        poisson_mesh = o3d.geometry.TriangleMesh()
    
    print("网格重建完成")
    return bpa_mesh, poisson_mesh


def save_results(pcd, bpa_mesh, poisson_mesh, output_dir):
    """保存结果"""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    
    print(f"正在保存结果到: {output_dir}")
    
    o3d.io.write_point_cloud(str(output_dir / "point_cloud.ply"), pcd)
    
    if len(bpa_mesh.triangles) > 0:
        o3d.io.write_triangle_mesh(str(output_dir / "bpa_mesh.ply"), bpa_mesh)
    
    if len(poisson_mesh.triangles) > 0:
        o3d.io.write_triangle_mesh(str(output_dir / "poisson_mesh.ply"), poisson_mesh)
    
    print("保存完成")


def downsample_point_cloud(pcd, voxel_size=2.0):
    """下采样点云"""
    original_count = len(pcd.points)
    pcd_down = pcd.voxel_down_sample(voxel_size=voxel_size)
    new_count = len(pcd_down.points)
    print(f"下采样: {original_count} → {new_count} 个点")
    return pcd_down


def main():
    input_dir = paths.CT_IMAGES_DIR
    output_dir = paths.OUTPUT_CT_DIR
    
    print("=" * 60)
    print("  3D点云转mesh网格 (简化版)")
    print("=" * 60)
    
    volume, spacing = load_png_series(input_dir)
    
    pcd = extract_point_cloud_simple(volume, threshold=80)
    
    pcd = downsample_point_cloud(pcd, voxel_size=3.0)
    
    bpa_mesh, poisson_mesh = reconstruct_mesh(pcd)
    
    save_results(pcd, bpa_mesh, poisson_mesh, output_dir)
    
    print("\n" + "=" * 60)
    print("  处理完成！")
    print("=" * 60)
    print(f"\n生成的文件:")
    print(f"  - {output_dir}/point_cloud.ply (点云)")
    if len(bpa_mesh.triangles) > 0:
        print(f"  - {output_dir}/bpa_mesh.ply (BPA网格)")
    if len(poisson_mesh.triangles) > 0:
        print(f"  - {output_dir}/poisson_mesh.ply (泊松网格)")


if __name__ == "__main__":
    main()
