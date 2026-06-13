import open3d as o3d
import numpy as np
import cv2
import matplotlib.pyplot as plt
from matplotlib.widgets import Button
import json
import os
from PIL import Image
import tempfile
from pathlib import Path

import sys
import io

PROJECT_ROOT = Path(__file__).resolve().parents[1]

# 设置标准输出编码为UTF-8
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

class PointCloudMaskingSystem:
    def __init__(self, point_cloud_path):
        """
        初始化点云掩码系统
        
        参数:
        point_cloud_path (str): 点云文件路径
        """
        self.point_cloud_path = point_cloud_path
        self.pcd = None
        self.vis = None
        self.current_view_image = None
        self.current_camera_params = None
        self.mask_image = None
        self.segmented_points = []  # 存储分割后的点云和对应的 ID
        self.current_id = 1  # 当前分配的 ID
        
        # 加载点云
        self.load_point_cloud()

    def load_point_cloud(self):
        """加载点云数据"""
        print(f"正在加载点云: {self.point_cloud_path}")
        self.pcd = o3d.io.read_point_cloud(str(self.point_cloud_path))
        if len(self.pcd.points) == 0:
            raise ValueError("无法加载点云文件或文件为空")
        
        print(f"点云加载成功，包含 {len(self.pcd.points)} 个点")

    def run_3d_viewer(self, pointcloud=None):
        """运行3D可视化器"""
        print("=== 3D点云可视化 ===")
        print("使用鼠标：")
        print("  - 左键拖动：旋转视角")
        print("  - 右键拖动：平移视角")
        print("  - 滚轮：缩放")
        print("  - 按 'C' 键：捕获当前视角")
        print("  - 按 'Q' 或 'ESC' 键：退出")
        # 禁用光照效果
        self.vis = o3d.visualization.VisualizerWithKeyCallback()
        self.vis.create_window(width=800, height=600, window_name='3D点云可视化')

        if pointcloud is None:
            pointcloud = self.pcd
        self.vis.add_geometry(pointcloud)

        render_option = self.vis.get_render_option()
        render_option.light_on = False  # 禁用光照
        render_option.point_size = 2.0  # 设置点的大小
        render_option.background_color = np.array([0.1, 0.1, 0.1])  # 设置背景颜色
        # 注册按键回调
        self.vis.register_key_callback(ord("C"), self.capture_current_view)
        
        # 运行可视化
        self.vis.run()
        self.vis.destroy_window()

    def save_segmented_point_cloud(self, masked_pcd, valid_indices):
        """保存分割后的点云并分配 ID"""
        # 保存原始坐标的点云
        file_name = f"segmented_pointcloud_{self.current_id}.pcd"
        o3d.io.write_point_cloud(file_name, masked_pcd)
        print(f"分割后的点云已保存为 '{file_name}'")
        
        # 为点云分配 ID
        points = np.asarray(masked_pcd.points)
        ids = np.full((len(points), 1), self.current_id)  # 为每个点分配当前 ID
        self.segmented_points.append((points, ids))
        
        # 更新 ID
        self.current_id += 1

        # 从原始点云中移除已分割的点
        points_ori = np.asarray(self.pcd.points)
        remaining_indices = list(set(range(len(points_ori))) - set(valid_indices))
        remaining_points = points_ori[remaining_indices]
        self.pcd.points = o3d.utility.Vector3dVector(remaining_points)
        self.pcd.colors = o3d.utility.Vector3dVector(np.ones_like(remaining_points))  # 设置为黑色
        

    def launch_mask_interface(self):
        """启动不规则多边形绘制界面"""
        if self.current_view_image is None:
            print("请先捕获视角图像！")
            return

        print("\n=== 不规则多边形绘制界面 ===")
        print("使用鼠标左键点击绘制多边形顶点")
        print("按 's' 保存掩码并处理点云")
        print("按 'c' 清除画布")
        print("按 'q' 退出")

        # 创建绘图界面
        self.mask_canvas = np.zeros_like(self.current_view_image[:, :, 0])
        self.polygon_points = []  # 存储多边形顶点

        def draw_polygon(event, x, y, flags, param):
            if event == cv2.EVENT_LBUTTONDOWN:
                # 添加多边形顶点
                self.polygon_points.append((x, y))
                # 在画布上绘制当前点
                cv2.circle(self.mask_canvas, (x, y), 5, 255, -1)

        # 创建显示窗口
        cv2.namedWindow('Polygon Masking - 按 s 保存，按 c 清除，按 q 退出')
        cv2.setMouseCallback('Polygon Masking - 按 s 保存，按 c 清除，按 q 退出', draw_polygon)

        while True:
            # 显示叠加图像
            display_img = self.current_view_image.copy()
            if len(self.polygon_points) > 1:
                # 绘制多边形边界
                for i in range(len(self.polygon_points) - 1):
                    cv2.line(display_img, self.polygon_points[i], self.polygon_points[i + 1], (0, 255, 0), 2)
                # 如果多边形已闭合，绘制最后一条边
                if len(self.polygon_points) > 2:
                    cv2.line(display_img, self.polygon_points[-1], self.polygon_points[0], (0, 255, 0), 2)

            cv2.imshow('Polygon Masking - 按 s 保存，按 c 清除，按 q 退出', display_img)

            key = cv2.waitKey(1) & 0xFF
            if key == ord('s'):
                # 保存掩码
                if len(self.polygon_points) > 2:
                    # 使用多边形顶点填充掩码
                    pts = np.array(self.polygon_points, np.int32)
                    pts = pts.reshape((-1, 1, 2))
                    cv2.fillPoly(self.mask_canvas, [pts], 255)
                    self.mask_image = self.mask_canvas
                    cv2.imwrite('mask.png', self.mask_image)
                    print("掩码已保存为 'mask.png'")
                    break
                else:
                    print("多边形顶点不足，无法生成掩码！")
            elif key == ord('c'):
                # 清除画布
                self.mask_canvas = np.zeros_like(self.mask_canvas)
                self.polygon_points = []
                print("画布已清除")
            elif key == ord('q'):
                print("退出掩码绘制")
                cv2.destroyAllWindows()
                return

        cv2.destroyAllWindows()

        # 处理点云
        self.process_masked_point_cloud()


    def capture_current_view(self, event):
        """捕获当前视角的图像和相机参数"""
        print("正在捕获当前视角...")
        
        # 获取当前视角的相机参数
        camera_params = self.vis.get_view_control().convert_to_pinhole_camera_parameters()
        self.current_camera_params = {
            'intrinsic': np.asarray(camera_params.intrinsic.intrinsic_matrix),
            'extrinsic': np.asarray(camera_params.extrinsic),
            'width': 800,
            'height': 600
        }
        # 捕获当前图像
        image = self.vis.capture_screen_float_buffer(do_render=True)
        self.current_view_image = (np.asarray(image) * 255).astype(np.uint8)
        
        # 保存图像和相机参数
        cv2.imwrite('current_view.png', cv2.cvtColor(self.current_view_image, cv2.COLOR_RGB2BGR))
        
        with open('camera_params.json', 'w') as f:
            json.dump({
                'intrinsic': self.current_camera_params['intrinsic'].tolist(),
                'extrinsic': self.current_camera_params['extrinsic'].tolist(),
                'width': self.current_camera_params['width'],
                'height': self.current_camera_params['height']
            }, f, indent=2)
        
        print("视角捕获完成！图像保存为 'current_view.png'，相机参数保存为 'camera_params.json'")
        print("请关闭3D窗口，接下来进行掩码绘制...")
        
        # 关闭可视化窗口
        self.vis.destroy_window()
        
        # 启动掩码绘制界面
        self.launch_mask_interface()

    def process_masked_point_cloud(self):
        """处理掩码区域内的点云"""
        if self.mask_image is None or self.current_camera_params is None:
            print("缺少必要的图像或相机参数！")
            return
        
        print("\n正在处理掩码区域内的点云...")
        
        # 获取点云数据
        points = np.asarray(self.pcd.points)
        
        # 相机参数
        intrinsic = self.current_camera_params['intrinsic']
        extrinsic = self.current_camera_params['extrinsic']
        width = self.current_camera_params['width']
        height = self.current_camera_params['height']
        
        # 创建Open3D相机内参对象
        o3d_intrinsic = o3d.camera.PinholeCameraIntrinsic(
            width, height, 
            intrinsic[0, 0], intrinsic[1, 1], 
            intrinsic[0, 2], intrinsic[1, 2]
        )
        
        # 将3D点投影到2D图像平面
        points_homogeneous = np.hstack([points, np.ones((len(points), 1))])
        points_cam = (extrinsic @ points_homogeneous.T).T[:, :3]
        
        # 投影到2D
        intrinsic_mat = o3d_intrinsic.intrinsic_matrix
        points_2d = intrinsic_mat @ points_cam.T
        points_2d = points_2d / points_2d[2, :]  # 齐次坐标归一化
        points_2d = points_2d[:2, :].T  # 转换为Nx2的像素坐标
        
        # 筛选在mask内的点
        valid_indices = []
        for i, (u, v) in enumerate(points_2d):
            u, v = int(round(u)), int(round(v))
            if (0 <= u < self.mask_image.shape[1] and 
                0 <= v < self.mask_image.shape[0] and 
                self.mask_image[v, u] > 128):  # mask值大于128认为是前景
                valid_indices.append(i)
        
        # 创建筛选后的点云
        masked_points = points[valid_indices]
        masked_pcd = o3d.geometry.PointCloud()
        masked_pcd.points = o3d.utility.Vector3dVector(masked_points)
        
        black_color = np.zeros_like(masked_points)  # 创建与点云点数相同的黑色颜色数组
        masked_pcd.colors = o3d.utility.Vector3dVector(black_color)

        print(f"原始点云点数: {len(points)}")
        print(f"掩码区域点数: {len(masked_points)}")

        # 可视化剩余点云
        print("\n正在显示选择的点云...")
        o3d.visualization.draw_geometries([masked_pcd], 
                                         window_name="剩余点云")
        
        # 提供操作选项
        masked_pcd.colors = o3d.utility.Vector3dVector(np.ones_like(masked_points))  # 设置为白色
        self.segmentation_options(masked_pcd, valid_indices)

    def segmentation_options(self, selected_pcd, valid_indices):
        """提供分割操作选项"""
        while True:
            print("\n请选择操作：")
            print("1. 保存当前分割并分割剩余点云")
            print("2. 继续分割当前点云")
            choice = input("输入选项编号: ")
            
            if choice == "1":
                print("保存当前分割结果...")
                self.save_segmented_point_cloud(selected_pcd, valid_indices)
                self.segment_remaining_points()
                break
            elif choice == "2":
                print("继续分割当前点云...")
                self.run_3d_viewer(selected_pcd)
                break
            else:
                print("无效选项，请重新输入。")

    def segment_remaining_points(self):
        """自动分割剩余点云"""
        if len(np.asarray(self.pcd.points)) > 0:
            print("\n自动分割剩余点云...")
            self.run_3d_viewer(self.pcd)
        else:
            self.save_all_segments()

    def save_all_segments(self):
        """保存所有分割结果"""
        all_points = []
        all_ids = []
        for points, ids in self.segmented_points:
            all_points.append(points)
            all_ids.append(ids)
        
        all_points = np.vstack(all_points)
        all_ids = np.vstack(all_ids)
        
        # 保存为 .npz 文件
        np.savez("segmented_pointclouds.npz", points=all_points, ids=all_ids)
        print("所有分割结果已保存为 'segmented_pointclouds.npz'")

# 主函数
def main():
    raw_point_cloud = PROJECT_ROOT / "output" / "bone_pointcloud_raw.ply"
    processed_point_cloud = PROJECT_ROOT / "output" / "processed" / "point_cloud.ply"
    point_cloud_path = raw_point_cloud if raw_point_cloud.exists() else processed_point_cloud
    
    # 创建系统并运行
    system = PointCloudMaskingSystem(point_cloud_path)
    system.run_3d_viewer()

if __name__ == "__main__":
    main()
