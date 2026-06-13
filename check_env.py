#!/usr/bin/env python3
"""
环境检查脚本 - 诊断 Python 和 SAM2 安装状态
"""

import sys
import os

print("=" * 60)
print("  环境诊断")
print("=" * 60)
print()

print(f"Python 版本: {sys.version}")
print(f"Python 可执行文件: {sys.executable}")
print()

print("Python 路径:")
for p in sys.path:
    print(f"  - {p}")
print()

try:
    import sam2
    print("✅ sam2 包已安装")
    print(f"   sam2 路径: {sam2.__file__}")
except ImportError as e:
    print("❌ sam2 包未安装")
    print(f"   错误: {e}")
print()

try:
    import torch
    print(f"✅ PyTorch 已安装: {torch.__version__}")
except ImportError:
    print("❌ PyTorch 未安装")
print()

print("=" * 60)
