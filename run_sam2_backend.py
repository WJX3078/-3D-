#!/usr/bin/env python3
"""
启动 SAM2 后端 - Python 脚本版本
"""

import sys
import os

import workflow_paths as paths

sam2_dir = str(paths.SAM2_ROOT)
server_dir = str(paths.SAM2_BACKEND_SERVER_DIR)

sys.path.insert(0, sam2_dir)
sys.path.insert(0, server_dir)

os.environ["PYTORCH_ENABLE_MPS_FALLBACK"] = "1"
os.environ["APP_ROOT"] = sam2_dir
os.environ["API_URL"] = "http://localhost:7263"
os.environ["MODEL_SIZE"] = "custom"
os.environ["DATA_PATH"] = os.path.join(sam2_dir, "demo", "data")
os.environ["DEFAULT_VIDEO_PATH"] = "gallery/ct_bone.mp4"
os.environ.setdefault(
    "SEGMENTATION_EXPORTS_PATH",
    str(paths.PROJECT_ROOT / "output" / "segmentations"),
)

print("=" * 60)
print("  启动 SAM2 后端")
print("=" * 60)
print()
print(f"PYTHONPATH[0]: {sys.path[0]}")
print(f"PYTHONPATH[1]: {sys.path[1]}")
print(f"APP_ROOT: {os.environ['APP_ROOT']}")
print(f"MODEL_SIZE: {os.environ['MODEL_SIZE']}")
print()

os.chdir(server_dir)

from app import app

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=7263, debug=False)
