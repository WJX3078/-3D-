import os
import numpy as np
import open3d as o3d
from PIL import Image
from tqdm import tqdm
from natsort import natsorted
import pdb


def read_png_images(png_dir):
    png_files = natsorted([os.path.join(png_dir, f) for f in os.listdir(png_dir) if f.endswith('.png')])
    if not png_files:
        print("No PNG files found.")
        return None

    img = Image.open(png_files[0])
    w, h = img.size
    d = len(png_files)
    volume = np.zeros((d, h, w), dtype=np.uint8)

    for i, path in enumerate(tqdm(png_files, desc="Reading slices")):
        volume[i] = np.array(Image.open(path).convert("L"))

    return volume


def volume_to_pointcloud(volume, threshold=30):
    # 提取大于阈值的体素为点云
    points = np.argwhere(volume > threshold)
    points = points[:, [2, 1, 0]]  # 转换为 x, y, z 顺序
    colors = volume[points[:, 2], points[:, 1], points[:, 0]]
    colors = np.stack([colors] * 3, axis=1) / 255.0  # 灰度转 RGB
    pcd = o3d.geometry.PointCloud()
    pcd.points = o3d.utility.Vector3dVector(points.astype(np.float32))
    pcd.colors = o3d.utility.Vector3dVector(colors)
    pcd = pcd.voxel_down_sample(voxel_size=4)

    pcd.estimate_normals(search_param=o3d.geometry.KDTreeSearchParamHybrid(radius=2.0, max_nn=30))

    pcd.orient_normals_consistent_tangent_plane(10)
    return pcd


if __name__ == "__main__":
    print('start123')
    png_dir = "C:/Users/asus/Desktop/CT图像"
    volume = read_png_images(png_dir)
    if volume is not None:
        pcd = volume_to_pointcloud(volume, 180)

        coord = np.asarray(pcd.points)
        color = np.asarray(pcd.colors)
        normal = np.asarray(pcd.normals)
        print('coord.shape', coord.shape)
        print('color.shape', color.shape)
        print('normal.shape', normal.shape)
        # np.savez("F:/asus/medical_data/FUNSR-main/data", coord=coord, color=color, normal=normal)

        ply_path = "FUNSR-main/data/point_cloud_onebone.ply"
        o3d.io.write_point_cloud(ply_path, pcd)
        print(f"Point cloud saved to {ply_path}")

    o3d.visualization.draw_geometries([pcd])

