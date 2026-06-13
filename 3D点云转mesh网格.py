import numpy as np
import open3d as o3d
import pydicom
import os
from skimage import measure

# 设置路径
input_dir = "C:/Users/asus/Desktop/医疗数据3D分割与重建/ZHANG JING RTKA/"
output_path = "C:/Users/asus/Desktop/医疗数据3D分割与重建/"


def load_dicom_series(directory):
    """加载DICOM系列数据并构建3D体素网格"""
    dicom_files = [f for f in os.listdir(directory) if f.endswith('.dcm')]
    slices = []

    # 读取所有DICOM文件
    for filename in dicom_files:
        try:
            ds = pydicom.dcmread(os.path.join(directory, filename))
            if hasattr(ds, 'pixel_array'):
                slices.append(ds)
        except Exception as e:
            print(f"Error reading {filename}: {e}")

    # 按Z轴位置排序
    slices.sort(key=lambda ds: float(ds.ImagePositionPatient[2]) if hasattr(ds, 'ImagePositionPatient') else 0)

    # 创建3D体积数据
    volume = np.stack([ds.pixel_array for ds in slices])

    # 获取体素间距
    if hasattr(slices[0], 'PixelSpacing'):
        pixel_spacing = slices[0].PixelSpacing
        slice_spacing = abs(slices[1].ImagePositionPatient[2] - slices[0].ImagePositionPatient[2])
        spacing = (float(slice_spacing), float(pixel_spacing[0]), float(pixel_spacing[1]))
    else:
        spacing = (1.0, 1.0, 1.0)  # 默认值

    return volume, spacing


def extract_point_cloud(volume, spacing, threshold=300):
    """从3D体积中提取点云"""
    # 使用Marching Cubes算法提取表面
    verts, faces, normals, values = measure.marching_cubes(volume, level=threshold, spacing=spacing)

    # 创建点云
    pcd = o3d.geometry.PointCloud()
    pcd.points = o3d.utility.Vector3dVector(verts)
    pcd.normals = o3d.utility.Vector3dVector(normals)

    # 为点云添加伪彩色（根据Z值）
    z_min, z_max = verts[:, 0].min(), verts[:, 0].max()
    colors = np.zeros((verts.shape[0], 3))
    colors[:, 0] = (verts[:, 0] - z_min) / (z_max - z_min)  # 红色通道表示深度
    colors[:, 1] = 0.5  # 固定绿色值
    colors[:, 2] = 1 - colors[:, 0]  # 蓝色通道
    pcd.colors = o3d.utility.Vector3dVector(colors)

    return pcd


def reconstruct_mesh(pcd):
    """从点云重建网格"""
    # 计算最近邻距离用于确定半径
    distances = pcd.compute_nearest_neighbor_distance()
    avg_dist = np.mean(distances)
    radius = 3 * avg_dist

    # 使用Ball Pivoting算法重建网格
    bpa_mesh = o3d.geometry.TriangleMesh.create_from_point_cloud_ball_pivoting(
        pcd, o3d.utility.DoubleVector([radius, radius * 2])
    )

    # 网格清理
    bpa_mesh.remove_degenerate_triangles()
    bpa_mesh.remove_duplicated_triangles()
    bpa_mesh.remove_duplicated_vertices()
    bpa_mesh.remove_non_manifold_edges()

    # 泊松重建
    poisson_mesh, densities = o3d.geometry.TriangleMesh.create_from_point_cloud_poisson(
        pcd, depth=9
    )

    # 裁剪网格
    bbox = pcd.get_axis_aligned_bounding_box()
    poisson_mesh = poisson_mesh.crop(bbox)

    return bpa_mesh, poisson_mesh


def lod_mesh_export(mesh, lods, extension, path):
    """生成并导出多细节层次网格"""
    mesh_lods = {}
    for i in lods:
        mesh_lod = mesh.simplify_quadric_decimation(target_number_of_triangles=i)
        o3d.io.write_triangle_mesh(f"{path}lod_{i}{extension}", mesh_lod)
        mesh_lods[i] = mesh_lod
        print(f"Generated LoD with {i} triangles")
    return mesh_lods


def main():
    # 1. 加载DICOM数据
    print("Loading DICOM series...")
    volume, spacing = load_dicom_series(input_dir)
    print(f"Loaded volume with shape: {volume.shape}, spacing: {spacing}")

    # 2. 提取点云
    print("Extracting point cloud...")
    pcd = extract_point_cloud(volume, spacing)
    print(f"Extracted point cloud with {len(pcd.points)} points")

    # 3. 网格重建
    print("Reconstructing meshes...")
    bpa_mesh, poisson_mesh = reconstruct_mesh(pcd)

    # 4. 保存结果
    print("Saving results...")
    o3d.io.write_triangle_mesh(output_path + "bpa_mesh.ply", bpa_mesh)
    o3d.io.write_triangle_mesh(output_path + "poisson_mesh.ply", poisson_mesh)

    # 5. 生成多细节层次模型
    print("Generating LODs...")
    my_lods = lod_mesh_export(bpa_mesh, [100000, 50000, 10000, 1000, 100], ".ply", output_path)
    my_lods2 = lod_mesh_export(poisson_mesh, [8000, 800, 300], ".ply", output_path)

    # 6. 可视化
    print("Visualizing results...")
    o3d.visualization.draw_geometries([pcd])
    o3d.visualization.draw_geometries([bpa_mesh])
    o3d.visualization.draw_geometries([poisson_mesh])
    o3d.visualization.draw_geometries([my_lods[100]])


if __name__ == "__main__":
    main()