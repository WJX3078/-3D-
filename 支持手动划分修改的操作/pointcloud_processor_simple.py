#!/usr/bin/env python3
"""
简化版点云处理工具 - 不需要图形界面
自动处理点云并准备 FUNSR 数据
"""

import open3d as o3d
import numpy as np
import os
import json
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]


class SimplePointCloudProcessor:
    def __init__(self, input_path, output_dir=None):
        self.input_path = input_path
        self.output_dir = Path(output_dir) if output_dir else Path.cwd()
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        self.pcd = None
        self.load_point_cloud()
    
    def load_point_cloud(self):
        """加载点云"""
        print(f"正在加载点云: {self.input_path}")
        self.pcd = o3d.io.read_point_cloud(str(self.input_path))
        
        if len(self.pcd.points) == 0:
            raise ValueError("无法加载点云文件或文件为空")
        
        print(f"✅ 点云加载成功，包含 {len(self.pcd.points)} 个点")
        
        points = np.asarray(self.pcd.points)
        print(f"   坐标范围:")
        print(f"     X: [{np.min(points[:, 0]):.2f}, {np.max(points[:, 0]):.2f}")
        print(f"     Y: [{np.min(points[:, 1]):.2f}, {np.max(points[:, 1]):.2f}")
        print(f"     Z: [{np.min(points[:, 2]):.2f}, {np.max(points[:, 2]):.2f}")
    
    def downsample(self, voxel_size=2.0):
        """下采样点云"""
        print(f"\n正在下采样 (体素大小: {voxel_size})...")
        original_count = len(self.pcd.points)
        self.pcd = self.pcd.voxel_down_sample(voxel_size=voxel_size)
        new_count = len(self.pcd.points)
        print(f"✅ 下采样完成: {original_count} → {new_count} 个点")
        return self.pcd
    
    def remove_outliers(self, nb_neighbors=20, std_ratio=2.0):
        """移除离群点"""
        print(f"\n正在移除离群点...")
        original_count = len(self.pcd.points)
        self.pcd, ind = self.pcd.remove_statistical_outlier(
            nb_neighbors=nb_neighbors,
            std_ratio=std_ratio
        )
        new_count = len(self.pcd.points)
        print(f"✅ 离群点移除完成: {original_count} → {new_count} 个点")
        return self.pcd
    
    def normalize(self):
        """归一化点云（为 FUNSR 准备）"""
        print(f"\n正在归一化点云...")
        points = np.asarray(self.pcd.points)
        
        center = np.mean(points, axis=0)
        points_centered = points - center
        
        scale = np.max(np.abs(points_centered))
        points_normalized = points_centered / scale
        
        self.pcd.points = o3d.utility.Vector3dVector(points_normalized)
        
        print(f"✅ 归一化完成:")
        print(f"   中心: {center}")
        print(f"   缩放: {scale}")
        
        return center, scale
    
    def auto_segment_by_height(self, num_segments=3):
        """按高度自动分割点云"""
        print(f"\n正在按高度自动分割为 {num_segments} 段...")
        points = np.asarray(self.pcd.points)
        
        z_min = np.min(points[:, 2])
        z_max = np.max(points[:, 2])
        z_range = z_max - z_min
        segment_height = z_range / num_segments
        
        segments = []
        
        for i in range(num_segments):
            z_start = z_min + i * segment_height
            z_end = z_min + (i + 1) * segment_height
            
            mask = (points[:, 2] >= z_start) & (points[:, 2] < z_end)
            segment_points = points[mask]
            
            if len(segment_points) > 0:
                segment_pcd = o3d.geometry.PointCloud()
                segment_pcd.points = o3d.utility.Vector3dVector(segment_points)
                segments.append((i + 1, segment_pcd))
                print(f"   段 {i+1}: {len(segment_points)} 个点 (Z: [{z_start:.2f}, {z_end:.2f})")
        
        return segments

    def save_segments(self, segments, output_subdir="height_segments"):
        """保存自动分割出的点云段"""
        segment_dir = self.output_dir / output_subdir
        segment_dir.mkdir(parents=True, exist_ok=True)

        all_points = []
        all_ids = []
        saved_files = []

        for segment_id, segment_pcd in segments:
            segment_path = segment_dir / f"segment_{segment_id:02d}.ply"
            o3d.io.write_point_cloud(str(segment_path), segment_pcd)
            saved_files.append(segment_path)

            points = np.asarray(segment_pcd.points)
            all_points.append(points)
            all_ids.append(np.full((len(points), 1), segment_id))
            print(f"✅ 段 {segment_id} 已保存到: {segment_path}")

        if all_points:
            npz_path = segment_dir / "height_segments.npz"
            np.savez(
                npz_path,
                points=np.vstack(all_points),
                ids=np.vstack(all_ids),
            )
            print(f"✅ 分割索引已保存到: {npz_path}")

        return saved_files
    
    def save(self, filename="processed_pointcloud.ply"):
        """保存处理后的点云"""
        output_path = self.output_dir / filename
        o3d.io.write_point_cloud(str(output_path), self.pcd)
        print(f"\n✅ 点云已保存到: {output_path}")
        return output_path
    
    def prepare_for_funsr(self, dataname="bone_processed"):
        """准备 FUNSR 格式的数据"""
        print(f"\n正在准备 FUNSR 数据...")
        
        points = np.asarray(self.pcd.points)
        
        num_samples = min(20000, len(points))
        indices = np.random.choice(len(points), num_samples, replace=False)
        pc_sampled = points[indices]
        
        query_per_point = 20
        query_points = []
        for p in pc_sampled:
            noise = np.random.normal(0, 0.05, (query_per_point, 3))
            q = p + noise
            query_points.append(q)
        
        query_points = np.vstack(query_points)
        
        import torch
        data = {
            "pointcloud": torch.from_numpy(pc_sampled).float(),
            "query_points": torch.from_numpy(query_points).float(),
            "sample_near": torch.from_numpy(pc_sampled.repeat(query_per_point, 1)).float()
        }
        
        pt_file = self.output_dir / f"{dataname}.pt"
        torch.save(data, pt_file)
        print(f"✅ FUNSR 数据已保存到: {pt_file}")
        
        ply_file = self.output_dir / f"{dataname}.ply"
        o3d.io.write_point_cloud(str(ply_file), self.pcd)
        print(f"✅ PLY 文件已保存到: {ply_file}")
        
        return pt_file, ply_file


def main():
    print("=" * 60)
    print("  简化版点云处理工具")
    print("=" * 60)
    
    raw_point_cloud = PROJECT_ROOT / "output" / "bone_pointcloud_raw.ply"
    processed_point_cloud = PROJECT_ROOT / "output" / "processed" / "point_cloud.ply"
    input_path = raw_point_cloud if raw_point_cloud.exists() else processed_point_cloud
    output_dir = PROJECT_ROOT / "output" / "processed"
    
    processor = SimplePointCloudProcessor(input_path, output_dir)
    
    processor.downsample(voxel_size=3.0)
    processor.remove_outliers(nb_neighbors=30, std_ratio=2.5)
    
    center, scale = processor.normalize()
    
    segments = processor.auto_segment_by_height(num_segments=3)
    processor.save_segments(segments)
    
    processor.save("bone_processed.ply")
    
    pt_file, ply_file = processor.prepare_for_funsr("bone_processed")
    
    funsr_data_dir = PROJECT_ROOT / "FUNSR" / "FUNSR" / "data"
    import shutil
    funsr_data_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy(str(ply_file), funsr_data_dir)
    print(f"\n✅ 已复制到 FUNSR 数据目录: {funsr_data_dir}")
    
    print("\n" + "=" * 60)
    print("  处理完成！")
    print("=" * 60)
    print("\n生成的文件:")
    print(f"  - {output_dir}/bone_processed.ply (处理后的点云)")
    print(f"  - {output_dir}/bone_processed.pt (FUNSR 训练数据)")
    print(f"  - {funsr_data_dir}/bone_processed.ply (已复制到 FUNSR)")
    
    print("\n下一步:")
    print("  现在可以运行 FUNSR 进行 3D 重建了!")


if __name__ == "__main__":
    main()
