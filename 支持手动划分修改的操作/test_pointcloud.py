#!/usr/bin/env python3
"""
简单的点云测试脚本，验证点云文件可以正常加载
"""

import open3d as o3d
import numpy as np
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]

def main():
    raw_point_cloud = PROJECT_ROOT / "output" / "bone_pointcloud_raw.ply"
    processed_point_cloud = PROJECT_ROOT / "output" / "processed" / "point_cloud.ply"
    point_cloud_path = raw_point_cloud if raw_point_cloud.exists() else processed_point_cloud
    
    print(f"正在加载点云: {point_cloud_path}")
    pcd = o3d.io.read_point_cloud(str(point_cloud_path))
    
    if len(pcd.points) == 0:
        print("错误：无法加载点云文件或文件为空")
        return 1
    
    print(f"✅ 点云加载成功！")
    print(f"   - 点数: {len(pcd.points)}")
    print(f"   - 是否有颜色: {len(pcd.colors) > 0}")
    
    points = np.asarray(pcd.points)
    print(f"   - 坐标范围:")
    print(f"     X: [{np.min(points[:, 0]):.2f}, {np.max(points[:, 0]):.2f}]")
    print(f"     Y: [{np.min(points[:, 1]):.2f}, {np.max(points[:, 1]):.2f}]")
    print(f"     Z: [{np.min(points[:, 2]):.2f}, {np.max(points[:, 2]):.2f}]")
    
    # 尝试保存一个测试文件
    test_output = PROJECT_ROOT / "支持手动划分修改的操作" / "test_output.ply"
    o3d.io.write_point_cloud(str(test_output), pcd)
    print(f"\n✅ 测试文件已保存到: {test_output}")
    
    print("\n点云文件可以正常使用！现在可以使用 pointcloud_masking_final.py 进行手动精修了。")
    print("注意：手动精修需要图形界面支持。")
    
    return 0

if __name__ == "__main__":
    sys.exit(main())
