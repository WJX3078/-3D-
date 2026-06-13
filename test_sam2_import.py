#!/usr/bin/env python3
"""
测试 sam2 导入 - 使用 PYTHONPATH
"""

import sys
import os

import workflow_paths as paths

print("=" * 60)
print("  测试 sam2 导入")
print("=" * 60)
print()

sam2_dir = str(paths.SAM2_ROOT)
sys.path.insert(0, sam2_dir)
print(f"添加到 PYTHONPATH: {sam2_dir}")
print()

print("Python 路径:")
for p in sys.path:
    print(f"  - {p}")
print()

try:
    import sam2
    print("✅ sam2 导入成功！")
    print(f"   sam2 路径: {sam2.__file__}")
except ImportError as e:
    print(f"❌ sam2 导入失败: {e}")
    print()
    print("尝试直接检查目录内容:")
    sam2_pkg_dir = os.path.join(sam2_dir, "sam2")
    if os.path.exists(sam2_pkg_dir):
        print(f"  sam2 目录存在: {sam2_pkg_dir}")
        print(f"  目录内容: {os.listdir(sam2_pkg_dir)[:10]}")
    else:
        print(f"  sam2 目录不存在: {sam2_pkg_dir}")

print()
print("=" * 60)
