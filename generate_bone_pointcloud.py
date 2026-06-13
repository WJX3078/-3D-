#!/usr/bin/env python3
"""
从医疗图像序列生成骨骼三维点云
"""

import numpy as np
import cv2
import os
from pathlib import Path
import open3d as o3d


def load_images_from_folder(folder_path, num_images=20):
    """从文件夹加载图像序列"""
    folder_path = Path(folder_path)
    
    # 获取所有PNG文件并排序
    image_files = sorted(folder_path.glob('out_*.png'))
    
    if not image_files:
        raise ValueError(f"在 {folder_path} 中未找到图像")
    
    # 只加载指定数量的图像
    image_files = image_files[:num_images]
    
    print(f"正在加载 {len(image_files)} 张图像...")
    
    images = []
    for img_file in image_files:
        img = cv2.imread(str(img_file), cv2.IMREAD_GRAYSCALE)
        if img is not None:
            images.append(img)
    
    return images


def generate_pointcloud_from_images(images, threshold=100, depth_step=5.0):
    """
    从图像序列生成点云
    使用阈值法提取骨骼区域，假设是CT/MRI切片
    """
    points = []
    colors = []
    
    num_slices = len(images)
    print(f"正在从 {num_slices} 个切片生成点云...")
    
    for z, img in enumerate(images):
        # 应用阈值提取骨骼（假设高灰度值是骨骼）
        _, binary = cv2.threshold(img, threshold, 255, cv2.THRESH_BINARY)
        
        # 获取骨骼像素的坐标
        y_coords, x_coords = np.where(binary > 0)
        
        # 添加到点云
        for x, y in zip(x_coords, y_coords):
            # 坐标转换（x, y在图像上，z是切片索引）
            points.append([x, y, z * depth_step])
            
            # 使用灰度值作为颜色
            gray_val = img[y, x]
            colors.append([gray_val / 255.0, gray_val / 255.0, gray_val / 255.0])
    
    if not points:
        raise ValueError("未生成点云数据，请调整阈值")
    
    points = np.array(points)
    colors = np.array(colors)
    
    print(f"生成点云包含 {len(points)} 个点")
    
    # 创建Open3D点云对象
    pcd = o3d.geometry.PointCloud()
    pcd.points = o3d.utility.Vector3dVector(points)
    pcd.colors = o3d.utility.Vector3dVector(colors)
    
    # 下采样以减少点数
    pcd = pcd.voxel_down_sample(voxel_size=2.0)
    
    print(f"下采样后点云包含 {len(pcd.points)} 个点")
    
    return pcd


def main():
    import argparse
    
    parser = argparse.ArgumentParser(description="从医疗图像生成骨骼点云")
    parser.add_argument("--input", default="../predictions", 
                        help="输入图像文件夹")
    parser.add_argument("--output", default="bone_pointcloud.ply",
                        help="输出点云文件路径")
    parser.add_argument("--num_images", type=int, default=50,
                        help="使用的图像数量")
    parser.add_argument("--threshold", type=int, default=80,
                        help="骨骼提取阈值")
    parser.add_argument("--depth_step", type=float, default=3.0,
                        help="切片之间的深度步长")
    parser.add_argument("--view", action="store_true",
                        help="生成后立即查看点云")
    
    args = parser.parse_args()
    
    # 加载图像
    images = load_images_from_folder(args.input, args.num_images)
    
    # 生成点云
    pcd = generate_pointcloud_from_images(images, args.threshold, args.depth_step)
    
    # 保存点云
    o3d.io.write_point_cloud(args.output, pcd)
    print(f"点云已保存到: {args.output}")
    
    # 如果需要，显示点云
    if args.view:
        print("正在显示点云...")
        o3d.visualization.draw_geometries([pcd], window_name="骨骼点云")


if __name__ == "__main__":
    main()
