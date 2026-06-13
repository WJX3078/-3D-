#!/bin/bash
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "$0")" && pwd)"
SAM2_ROOT="$PROJECT_ROOT/sam2-weight_map"
SERVER_DIR="$SAM2_ROOT/demo/backend/server"
BACKEND_PORT="${BACKEND_PORT:-7263}"

usage() {
    cat <<EOF
用法:
  ./start_sam2_backend.sh [--backend-port PORT]
EOF
}

while [ "$#" -gt 0 ]; do
    case "$1" in
        --backend-port)
            BACKEND_PORT="$2"
            shift 2
            ;;
        -h|--help)
            usage
            exit 0
            ;;
        *)
            echo "未知参数: $1"
            usage
            exit 1
            ;;
    esac
done

PORT_PIDS="$(lsof -tiTCP:"$BACKEND_PORT" -sTCP:LISTEN 2>/dev/null || true)"
if [ -n "$PORT_PIDS" ]; then
    echo "错误: backend 端口已被占用: $BACKEND_PORT"
    lsof -nP -iTCP:"$BACKEND_PORT" -sTCP:LISTEN || true
    exit 1
fi

if [ ! -f "$SAM2_ROOT/setup.py" ]; then
    echo "错误: 未找到 $SAM2_ROOT/setup.py"
    exit 1
fi

if [ ! -f "$SAM2_ROOT/checkpoints/checkpoint_390.pt" ]; then
    echo "错误: 未找到 $SAM2_ROOT/checkpoints/checkpoint_390.pt"
    echo "请先运行: python3 run_reproducible_workflow.py --skip-frontend-build --skip-backend-smoke"
    exit 1
fi

export PYTORCH_ENABLE_MPS_FALLBACK=1
export APP_ROOT="$SAM2_ROOT"
export API_URL="http://localhost:$BACKEND_PORT"
export MODEL_SIZE=custom
export DATA_PATH="$SAM2_ROOT/demo/data"
export DEFAULT_VIDEO_PATH="${DEFAULT_VIDEO_PATH:-gallery/ct_bone.mp4}"
export PYTHONPATH="$SAM2_ROOT:${PYTHONPATH:-}"

echo "=== SAM2 后端启动 ==="
echo "APP_ROOT: $APP_ROOT"
echo "DATA_PATH: $DATA_PATH"
echo "MODEL_SIZE: $MODEL_SIZE"
echo "DEFAULT_VIDEO_PATH: $DEFAULT_VIDEO_PATH"
echo "Backend: http://localhost:$BACKEND_PORT"
echo ""

cd "$SERVER_DIR"
python3 -c "from app import app; app.run(host='0.0.0.0', port=$BACKEND_PORT, debug=False)"
