#!/usr/bin/env python3
"""
完整的 3D 医疗图像分割与重建工作流演示
步骤：
1. 从 predictions 读取医疗图像序列
2. 生成骨骼点云
3. 可视化点云（用于手动精修）
4. 准备 FUNSR 输入数据
"""

import numpy as np
from PIL import Image
import os
from pathlib import Path
import sys

import workflow_paths as paths


def load_image_simple(image_path):
    """简单加载图像"""
    img = Image.open(image_path).convert('L')
    return np.array(img)


def generate_simple_pointcloud(images, threshold=100, depth_step=5.0):
    """
    简单快速生成点云（不依赖 Open3D 和 OpenCV）
    """
    points = []
    colors = []
    
    num_slices = len(images)
    print(f"从 {num_slices} 个切片生成点云...")
    
    for z, img in enumerate(images):
        # 简单阈值法提取高亮区域（假设是骨骼）
        y_coords, x_coords = np.where(img > threshold)
        
        for x, y in zip(x_coords, y_coords):
            points.append([x, y, z * depth_step])
            gray_val = img[y, x]
            colors.append([gray_val, gray_val, gray_val])
    
    if not points:
        print("警告：未生成点云数据，尝试降低阈值")
        return None
    
    points = np.array(points)
    colors = np.array(colors)
    
    print(f"生成点云包含 {len(points)} 个点")
    return points, colors


def save_pointcloud_as_ply(points, colors, filename):
    """保存为 PLY 格式"""
    num_points = len(points)
    
    with open(filename, 'w') as f:
        # PLY 头部
        f.write("ply\n")
        f.write("format ascii 1.0\n")
        f.write(f"element vertex {num_points}\n")
        f.write("property float x\n")
        f.write("property float y\n")
        f.write("property float z\n")
        f.write("property uchar red\n")
        f.write("property uchar green\n")
        f.write("property uchar blue\n")
        f.write("end_header\n")
        
        # 数据
        for i in range(num_points):
            x, y, z = points[i]
            r, g, b = colors[i]
            f.write(f"{x:.6f} {y:.6f} {z:.6f} {int(r)} {int(g)} {int(b)}\n")
    
    print(f"点云已保存到: {filename}")


def prepare_for_funsr(points, output_dir, dataname="bone_data"):
    """
    准备 FUNSR 格式的数据
    """
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    
    # 归一化点云
    if len(points) > 0:
        # 计算中心点和缩放
        center = np.mean(points, axis=0)
        points_centered = points - center
        scale = np.max(np.abs(points_centered))
        points_normalized = points_centered / scale
        
        # 保存为 FUNSR 需要的格式
        import torch
        
        # 简单采样一些点
        num_samples = min(20000, len(points_normalized))
        indices = np.random.choice(len(points_normalized), num_samples, replace=False)
        pc_sampled = points_normalized[indices]
        
        # 生成查询点
        query_per_point = 20
        query_points = []
        for p in pc_sampled:
            noise = np.random.normal(0, 0.05, (query_per_point, 3))
            q = p + noise
            query_points.append(q)
        
        query_points = np.vstack(query_points)
        
        # 保存数据
        data = {
            "pointcloud": torch.from_numpy(pc_sampled).float(),
            "query_points": torch.from_numpy(query_points).float(),
            "sample_near": torch.from_numpy(pc_sampled.repeat(query_per_point, 1)).float()
        }
        
        pt_file = output_dir / f"{dataname}.pt"
        torch.save(data, pt_file)
        print(f"FUNSR 数据已保存到: {pt_file}")
        
        # 同时保存 PLY 用于可视化
        save_pointcloud_as_ply(
            points_normalized,
            np.ones_like(points_normalized) * 255,
            output_dir / f"{dataname}.ply"
        )


def main():
    print("=" * 60)
    print("  3D 医疗图像分割与重建工作流演示")
    print("=" * 60)
    
    # 设置路径
    predictions_dir = paths.PREDICTIONS_DIR
    output_dir = paths.OUTPUT_DIR
    
    if not predictions_dir.exists():
        print(f"错误：找不到 predictions 目录: {predictions_dir}")
        return
    
    # 1. 加载图像
    print("\n[步骤 1] 加载医疗图像...")
    image_files = sorted(predictions_dir.glob("out_*.png"))
    
    if not image_files:
        print("错误：未找到图像文件")
        return
    
    # 只使用前 50 张图像进行演示
    num_images = min(50, len(image_files))
    image_files = image_files[:num_images]
    print(f"加载 {len(image_files)} 张图像")
    
    images = []
    for img_file in image_files:
        img = load_image_simple(img_file)
        images.append(img)
    
    # 2. 生成点云
    print("\n[步骤 2] 生成骨骼点云...")
    result = generate_simple_pointcloud(images, threshold=80, depth_step=3.0)
    
    if result is None:
        print("尝试使用更低的阈值...")
        result = generate_simple_pointcloud(images, threshold=50, depth_step=3.0)
    
    if result is None:
        print("错误：无法生成点云")
        return
    
    points, colors = result
    
    # 3. 保存点云
    print("\n[步骤 3] 保存点云...")
    output_dir.mkdir(parents=True, exist_ok=True)
    
    # 保存原始点云
    save_pointcloud_as_ply(points, colors, output_dir / "bone_pointcloud_raw.ply")
    
    # 4. 准备 FUNSR 数据
    print("\n[步骤 4] 准备 FUNSR 数据...")
    prepare_for_funsr(points, output_dir / "funsr_data", dataname="bone")
    
    print("\n" + "=" * 60)
    print("  工作流演示完成！")
    print("=" * 60)
    print("\n生成的文件：")
    print(f"  - {output_dir}/bone_pointcloud_raw.ply (原始点云)")
    print(f"  - {output_dir}/funsr_data/bone.ply (归一化点云)")
    print(f"  - {output_dir}/funsr_data/bone.pt (FUNSR 训练数据)")
    print("\n下一步：")
    print("  1. 使用 pointcloud_masking_final.py 进行手动精修")
    print("  2. 使用 FUNSR 进行 3D 重建")


if __name__ == "__main__":
    main()
