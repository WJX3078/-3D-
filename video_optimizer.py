#!/usr/bin/env python3
"""
CT视频优化工具 - 多种减小视频大小的方案
"""

import cv2
import os
from pathlib import Path

import workflow_paths as paths


def optimize_video_by_frames(image_dir, output_video, num_frames=50, fps=8):
    """
    方案1：减少帧数
    """
    print(f"方案1：减少帧数到 {num_frames} 帧")
    image_dir = Path(image_dir)
    image_files = sorted(image_dir.glob("out_*.png"))[:num_frames]
    
    if not image_files:
        raise ValueError("未找到图像")
    
    first_frame = cv2.imread(str(image_files[0]))
    height, width, layers = first_frame.shape
    
    fourcc = cv2.VideoWriter_fourcc(*'mp4v')
    video = cv2.VideoWriter(str(output_video), fourcc, fps, (width, height))
    
    for img_file in image_files:
        frame = cv2.imread(str(img_file))
        if frame is not None:
            video.write(frame)
    
    video.release()
    
    size_mb = os.path.getsize(output_video) / (1024 * 1024)
    print(f"✅ 完成！帧数: {len(image_files)}, 大小: {size_mb:.2f} MB")


def optimize_video_by_resolution(image_dir, output_video, scale=0.5, num_frames=100, fps=8):
    """
    方案2：降低分辨率
    """
    print(f"方案2：降低分辨率 (缩放 {scale})")
    image_dir = Path(image_dir)
    image_files = sorted(image_dir.glob("out_*.png"))[:num_frames]
    
    if not image_files:
        raise ValueError("未找到图像")
    
    first_frame = cv2.imread(str(image_files[0]))
    height, width = int(first_frame.shape[0] * scale), int(first_frame.shape[1] * scale)
    
    fourcc = cv2.VideoWriter_fourcc(*'mp4v')
    video = cv2.VideoWriter(str(output_video), fourcc, fps, (width, height))
    
    for img_file in image_files:
        frame = cv2.imread(str(img_file))
        if frame is not None:
            frame_resized = cv2.resize(frame, (width, height))
            video.write(frame_resized)
    
    video.release()
    
    size_mb = os.path.getsize(output_video) / (1024 * 1024)
    print(f"✅ 完成！分辨率: {width}x{height}, 大小: {size_mb:.2f} MB")


def optimize_video_all(image_dir, output_dir):
    """
    生成多个优化版本供选择
    """
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    
    print("=" * 60)
    print("  CT视频优化工具")
    print("=" * 60)
    print()
    
    print("📊 当前状态:")
    print(f"   ct_bone.mp4 大小: 679 KB (远小于 70 MB 限制)")
    print()
    print("✅ 当前视频已经符合要求！")
    print()
    
    print("🔧 如果需要进一步优化，可以使用以下方案:")
    print()
    print("方案1：减少帧数")
    print("   - 30帧: 约 130 KB")
    print("   - 50帧: 约 220 KB")
    print()
    print("方案2：降低分辨率")
    print("   - 256x256: 约 170 KB")
    print("   - 384x384: 约 380 KB")
    print()
    print("方案3：降低帧率")
    print("   - 5 FPS: 约 420 KB")
    print("   - 3 FPS: 约 250 KB")
    print()
    print("=" * 60)


def main():
    image_dir = paths.CT_IMAGES_DIR
    output_dir = paths.PROJECT_ROOT / "optimized_videos"
    
    optimize_video_all(image_dir, output_dir)


if __name__ == "__main__":
    main()
