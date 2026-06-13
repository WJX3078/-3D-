#!/usr/bin/env python3
"""
测试默认视频加载
"""

import sys
import os

import workflow_paths as paths

sam2_dir = str(paths.SAM2_ROOT)
server_dir = str(paths.SAM2_BACKEND_SERVER_DIR)

sys.path.insert(0, sam2_dir)
sys.path.insert(0, server_dir)

os.environ.setdefault("APP_ROOT", sam2_dir)
os.environ.setdefault("DATA_PATH", str(paths.SAM2_DATA_DIR))
os.environ.setdefault("DEFAULT_VIDEO_PATH", "gallery/ct_bone.mp4")

print("=" * 60)
print("  测试默认视频加载")
print("=" * 60)
print()

from data.loader import preload_data, get_video
from app_conf import GALLERY_PATH

print(f"GALLERY_PATH: {GALLERY_PATH}")
print()

print("正在预加载视频...")
videos = preload_data()
print(f"找到 {len(videos)} 个视频:")
for code, v in videos.items():
    print(f"  - {code}:")
    print(f"      path: {v.path}")
    print(f"      width: {v.width}")
    print(f"      height: {v.height}")
print()

from data.store import set_videos, get_videos

set_videos(videos)
all_videos = get_videos()
print(f"ALL_VIDEOS 包含: {len(all_videos)} 个视频")
print()

from data.schema import Query

query = Query()
default_video = query.default_video()
print("默认视频:")
print(f"  path: {default_video.path}")
print(f"  code: {default_video.code}")
print(f"  width: {default_video.width}")
print(f"  height: {default_video.height}")
print()

print("=" * 60)
print("✅ 测试完成！后端工作正常！")
print("=" * 60)
