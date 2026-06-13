#!/usr/bin/env python3
"""
CT 图像处理器 - 用于将 CT 图像转换为 SAM2 可用的格式
"""

import numpy as np
import os
from pathlib import Path
from PIL import Image
import logging

logger = logging.getLogger(__name__)

class CTProcessor:
    def __init__(self, window_center=300, window_width=1500):
        """
        初始化 CT 处理器
        Args:
            window_center: 窗位（默认 300 适合骨骼）
            window_width: 窗宽（默认 1500 适合骨骼）
        """
        self.window_center = window_center
        self.window_width = window_width
        logger.info(f"CT Processor initialized with window: C={window_center}, W={window_width}")
    
    def apply_window(self, image):
        """
        应用窗宽窗位
        Args:
            image: 原始 CT 图像 (Hounsfield Units)
        Returns:
            处理后的 8-bit 图像
        """
        min_val = self.window_center - self.window_width // 2
        max_val = self.window_center + self.window_width // 2
        image = np.clip(image, min_val, max_val)
        image = (image - min_val) / (max_val - min_val) * 255
        return image.astype(np.uint8)
    
    def load_numpy_image(self, image_path):
        """
        加载 numpy 或常见图像格式的 CT 切片
        """
        if Path(image_path).suffix in ['.npy', '.npz']:
            image = np.load(image_path)
            if isinstance(image, np.ndarray) and len(image.shape) == 3:
                image = image[:, :, 0]  # 如果是 RGB，取第一通道
        else:
            # 尝试用 PIL 加载
            image = np.array(Image.open(image_path).convert('L'))
        return image
    
    def dicom_to_rgb(self, image):
        """
        将 CT 图像转换为 RGB 格式
        """
        image = self.apply_window(image)
        # 转换为 3 通道 RGB
        rgb_image = np.stack([image, image, image], axis=-1)
        return rgb_image
    
    def process_single_slice(self, image, output_path=None):
        """
        处理单个 CT 切片
        """
        rgb_image = self.dicom_to_rgb(image)
        if output_path:
            Image.fromarray(rgb_image).save(output_path)
        return rgb_image
    
    def process_image_folder(self, input_folder, output_folder):
        """
        批量处理图像文件夹
        """
        input_folder = Path(input_folder)
        output_folder = Path(output_folder)
        output_folder.mkdir(parents=True, exist_ok=True)
        
        supported_extensions = ['.png', '.jpg', '.jpeg', '.tif', '.tiff', '.bmp', '.npy']
        image_files = []
        for ext in supported_extensions:
            image_files.extend(input_folder.glob(f'*{ext}'))
        image_files = sorted(image_files)
        
        logger.info(f"Found {len(image_files)} images to process")
        
        processed_images = []
        for i, image_file in enumerate(image_files):
            logger.info(f"Processing {i+1}/{len(image_files)}: {image_file.name}")
            try:
                image = self.load_numpy_image(image_file)
                output_path = output_folder / f"slice_{i:04d}.png"
                self.process_single_slice(image, output_path)
                processed_images.append(output_path)
            except Exception as e:
                logger.error(f"Failed to process {image_file}: {e}")
        
        logger.info(f"Successfully processed {len(processed_images)} images")
        return processed_images


def main():
    """示例用法"""
    import sys
    logging.basicConfig(level=logging.INFO)
    
    if len(sys.argv) < 3:
        print("Usage: python ct_processor.py <input_folder> <output_folder>")
        print("Example: python ct_processor.py ./raw_ct_images ./processed_ct_images")
        sys.exit(1)
    
    input_folder = sys.argv[1]
    output_folder = sys.argv[2]
    
    processor = CTProcessor()
    processor.process_image_folder(input_folder, output_folder)


if __name__ == "__main__":
    main()
