#!/bin/bash
# SAM 2 前端启动脚本

echo "=== SAM 2 前端启动 ==="
echo ""

# 检查是否在项目根目录
if [ ! -f "setup.py" ]; then
    echo "错误: 请在项目根目录运行此脚本"
    exit 1
fi

# 检查是否有可用的包管理器
if command -v yarn &> /dev/null; then
    PKG_MANAGER="yarn"
    INSTALL_CMD="yarn install"
    DEV_CMD="yarn dev --host 127.0.0.1 --port ${FRONTEND_PORT:-7262}"
    BUILD_CMD="yarn build"
    PREVIEW_CMD="./node_modules/.bin/vite preview --host 127.0.0.1 --port ${FRONTEND_PORT:-7262}"
elif command -v npm &> /dev/null; then
    PKG_MANAGER="npm"
    INSTALL_CMD="npm install --legacy-peer-deps"
    DEV_CMD="npm run dev -- --host 127.0.0.1 --port ${FRONTEND_PORT:-7262}"
    BUILD_CMD="npm run build"
    PREVIEW_CMD="./node_modules/.bin/vite preview --host 127.0.0.1 --port ${FRONTEND_PORT:-7262}"
else
    echo "❌ 错误: 未找到 yarn 或 npm"
    echo ""
    echo "请先安装 Node.js 和 npm/yarn："
    echo ""
    echo "macOS 安装方式："
    echo "  1. 使用 Homebrew: brew install node"
    echo "  2. 或从官网下载: https://nodejs.org/"
    echo ""
    echo "安装完成后，重新运行此脚本"
    echo ""
    exit 1
fi

echo "✅ 使用包管理器: $PKG_MANAGER"
echo ""

# 进入前端目录
cd demo/frontend/

echo "检查依赖..."
if [ ! -d "node_modules" ]; then
    echo "node_modules 不存在，正在安装依赖..."
    echo "这可能需要几分钟，请耐心等待..."
    echo ""
    $INSTALL_CMD
    if [ $? -ne 0 ]; then
        echo ""
        echo "❌ 依赖安装失败"
        exit 1
    fi
fi

# 设置环境变量指向我们的后端
BACKEND_PORT="${BACKEND_PORT:-7263}"
FRONTEND_PORT="${FRONTEND_PORT:-7262}"
FRONTEND_MODE="${FRONTEND_MODE:-preview}"
export VITE_API_URL="${VITE_API_URL:-http://localhost:$BACKEND_PORT}"

echo ""
echo "环境变量已设置:"
echo "  VITE_API_URL: $VITE_API_URL"
echo ""
echo "正在启动前端 ($FRONTEND_MODE)..."
echo "前端地址: http://localhost:$FRONTEND_PORT"
echo ""
echo "按 Ctrl+C 停止前端"
echo ""

if [ "$FRONTEND_MODE" = "dev" ]; then
    $DEV_CMD
else
    if [ "${SKIP_BUILD:-0}" != "1" ]; then
        $BUILD_CMD
    fi
    $PREVIEW_CMD
fi
