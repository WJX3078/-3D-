#!/bin/bash
# 简化版依赖安装脚本

echo "开始安装 SAM 2 核心依赖..."

# 安装最基本的依赖
pip3 install torch torchvision numpy tqdm hydra-core iopath pillow
pip3 install flask flask-cors av dataclasses-json eva-decord gunicorn imagesize pycocotools strawberry-graphql

echo ""
echo "依赖安装完成！"
echo ""
echo "现在可以运行验证命令："
echo "  python3 -c 'import sam2; print(\"✅ SAM 2 安装成功\")'"
