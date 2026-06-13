#!/usr/bin/env python3
"""
CT 数据准备脚本 - 准备 CT 图像用于 SAM2 标注
"""

import os
import sys
import shutil
import logging
from pathlib import Path

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def copy_to_gallery(processed_folder, gallery_folder):
    """
    将处理好的图像复制到 demo 的 gallery 目录
    """
    gallery_folder = Path(gallery_folder)
    gallery_folder.mkdir(parents=True, exist_ok=True)
    
    processed_folder = Path(processed_folder)
    image_files = sorted(processed_folder.glob('*.png'))
    
    logger.info(f"Copying {len(image_files)} images to gallery...")
    
    for image_file in image_files:
        dest_file = gallery_folder / image_file.name
        shutil.copy2(image_file, dest_file)
        logger.debug(f"Copied {image_file.name}")
    
    logger.info("Done!")


def create_video_from_images(image_folder, output_video_path, fps=10):
    """
    将图像序列转换为视频（用于 SAM2 视频模式）
    """
    try:
        import cv2
    except ImportError:
        logger.error("OpenCV not found. Please install: pip install opencv-python")
        return False
    
    image_folder = Path(image_folder)
    image_files = sorted(image_folder.glob('*.png'))
    
    if not image_files:
        logger.error("No images found in the folder")
        return False
    
    logger.info(f"Creating video from {len(image_files)} images...")
    
    # 读取第一张图像获取尺寸
    frame = cv2.imread(str(image_files[0]))
    height, width, layers = frame.shape
    
    # 创建视频写入器
    fourcc = cv2.VideoWriter_fourcc(*'mp4v')
    video = cv2.VideoWriter(str(output_video_path), fourcc, fps, (width, height))
    
    for image_file in image_files:
        frame = cv2.imread(str(image_file))
        video.write(frame)
    
    video.release()
    logger.info(f"Video saved to {output_video_path}")
    return True


def main():
    import argparse
    
    parser = argparse.ArgumentParser(description="Prepare CT data for SAM2 annotation")
    parser.add_argument("input_folder", help="Folder with raw CT images")
    parser.add_argument("--output", default="./demo/data/gallery", 
                        help="Output folder for processed images")
    parser.add_argument("--video", help="Create video from processed images (path)")
    parser.add_argument("--fps", type=int, default=10, help="Video FPS")
    
    args = parser.parse_args()
    
    # 添加后端到路径
    sys.path.insert(0, str(Path(__file__).parent / "demo/backend/server"))
    
    try:
        from inference.ct_processor import CTProcessor
    except ImportError:
        logger.error("Could not import ct_processor. Make sure you're in the project root.")
        return
    
    # Step 1: Process CT images
    logger.info("Step 1: Processing CT images...")
    processor = CTProcessor()
    temp_output = Path("./temp_processed")
    processor.process_image_folder(args.input_folder, temp_output)
    
    # Step 2: Copy to gallery
    logger.info("Step 2: Copying to gallery...")
    copy_to_gallery(temp_output, args.output)
    
    # Step 3: Create video if requested
    if args.video:
        logger.info("Step 3: Creating video...")
        create_video_from_images(temp_output, args.video, args.fps)
    
    # Cleanup
    logger.info("Cleaning up...")
    if temp_output.exists():
        shutil.rmtree(temp_output)
    
    logger.info("\n" + "="*60)
    logger.info("Done! Now you can:")
    logger.info("1. Start the backend: ./run_simple_demo.sh")
    logger.info("2. Start the frontend: ./start_frontend.sh")
    logger.info("3. Open http://localhost:7262 and select your CT images")
    logger.info("="*60)


if __name__ == "__main__":
    main()
