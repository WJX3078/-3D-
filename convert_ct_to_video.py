#!/usr/bin/env python3
"""
将CT图像序列转换为视频，用于SAM2前端展示
"""

import cv2
from pathlib import Path

import workflow_paths as paths


def _encode_h264_video(image_files, output_video, fps, frame_size):
    import av

    width, height = frame_size
    container = av.open(str(output_video), mode="w")
    try:
        stream = container.add_stream("libx264", rate=fps)
        stream.width = width
        stream.height = height
        stream.pix_fmt = "yuv420p"
        stream.options = {"preset": "veryfast", "crf": "23"}

        for img_file in image_files:
            frame = cv2.imread(str(img_file))
            if frame is None:
                continue
            if frame.shape[1] != width or frame.shape[0] != height:
                frame = cv2.resize(frame, (width, height), interpolation=cv2.INTER_AREA)

            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            video_frame = av.VideoFrame.from_ndarray(rgb_frame, format="rgb24")
            for packet in stream.encode(video_frame):
                container.mux(packet)

        for packet in stream.encode():
            container.mux(packet)
    finally:
        container.close()


def convert_images_to_video(image_dir, output_video, num_frames=100, fps=10):
    """
    将图像序列转换为视频
    
    参数:
        image_dir: 图像文件夹路径
        output_video: 输出视频路径
        num_frames: 使用的帧数
        fps: 帧率
    """
    image_dir = Path(image_dir)
    output_video = Path(output_video)
    
    image_files = sorted(image_dir.glob("out_*.png"))
    
    if not image_files:
        raise ValueError(f"在 {image_dir} 中未找到图像")
    
    image_files = image_files[:num_frames]
    print(f"正在加载 {len(image_files)} 张图像...")
    
    first_frame = cv2.imread(str(image_files[0]))
    if first_frame is None:
        raise ValueError("无法读取第一张图像")
    
    height, width, layers = first_frame.shape
    if width % 2 or height % 2:
        width -= width % 2
        height -= height % 2
    print(f"图像尺寸: {width}x{height}")
    
    output_video.parent.mkdir(parents=True, exist_ok=True)
    
    print(f"正在生成 H.264 视频: {output_video}")
    _encode_h264_video(image_files, output_video, fps, (width, height))
    print(f"✅ 视频生成完成: {output_video}")
    
    return output_video


def main():
    image_dir = paths.CT_IMAGES_DIR
    output_video = paths.SAM2_CT_VIDEO
    
    print("=" * 60)
    print("  CT图像转视频")
    print("=" * 60)
    
    convert_images_to_video(
        image_dir=image_dir,
        output_video=output_video,
        num_frames=150,
        fps=8
    )
    
    print("\n" + "=" * 60)
    print("  完成！")
    print("=" * 60)
    print(f"\n现在可以在 SAM2 前端中选择 'ct_bone.mp4' 进行粗略分割了！")


if __name__ == "__main__":
    main()
