#!/bin/bash
# 简化版的 SAM 2 Demo 启动脚本（使用 Flask 开发服务器）

echo "=== SAM 2 自定义权重 Demo 启动 ==="
echo ""

# 检查项目根目录
if [ ! -f "setup.py" ]; then
    echo "错误: 请在项目根目录运行此脚本"
    exit 1
fi

# 检查权重文件
if [ ! -f "checkpoints/checkpoint_390.pt" ]; then
    echo "错误: 未找到 checkpoints/checkpoint_390.pt"
    echo "请确保权重文件已放置在正确位置"
    exit 1
fi

# 设置环境变量
export APP_ROOT="$(pwd)"
export API_URL="${API_URL:-http://localhost:7263}"
export MODEL_SIZE=custom
export DATA_PATH="$(pwd)/demo/data"
export DEFAULT_VIDEO_PATH=gallery/ct_bone.mp4
export PYTHONPATH="$APP_ROOT:$PYTHONPATH"
BACKEND_PORT="${BACKEND_PORT:-7263}"

# 进入后端目录
cd demo/backend/server/

echo "环境变量已设置:"
echo "  APP_ROOT: $APP_ROOT"
echo "  MODEL_SIZE: $MODEL_SIZE"
echo "  API_URL: $API_URL"
echo "  PYTHONPATH: $PYTHONPATH"
echo ""
echo "正在启动后端服务器..."
echo "访问地址: http://localhost:$BACKEND_PORT"
echo "健康检查: http://localhost:$BACKEND_PORT/healthy"
echo ""
echo "按 Ctrl+C 停止服务器"
echo ""

# 使用 Flask 开发服务器启动
python3 -c "
from app import app
app.run(host='0.0.0.0', port=$BACKEND_PORT, debug=False)
"
