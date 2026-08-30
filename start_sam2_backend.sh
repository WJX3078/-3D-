#!/bin/bash
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "$0")" && pwd)"
SAM2_ROOT="$PROJECT_ROOT/sam2-weight_map"
SERVER_DIR="$SAM2_ROOT/demo/backend/server"
BACKEND_PORT="${BACKEND_PORT:-7263}"
BACKEND_HOST="${BACKEND_HOST:-127.0.0.1}"
ACTIVE_CHECKPOINT="${ACTIVE_CHECKPOINT:-390}"
DICOM_SERIES_PATH="${DICOM_SERIES_PATH:-}"

usage() {
    cat <<EOF
用法:
  ./start_sam2_backend.sh [--backend-host HOST] [--backend-port PORT] [--active-checkpoint 390|400] [--dicom-dir DIR]
EOF
}

while [ "$#" -gt 0 ]; do
    case "$1" in
        --backend-host)
            BACKEND_HOST="$2"
            shift 2
            ;;
        --backend-port)
            BACKEND_PORT="$2"
            shift 2
            ;;
        --active-checkpoint)
            ACTIVE_CHECKPOINT="$2"
            shift 2
            ;;
        --dicom-dir)
            DICOM_SERIES_PATH="$2"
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

case "$ACTIVE_CHECKPOINT" in
    390|400) ;;
    *)
        echo "错误: --active-checkpoint 只支持 390 或 400"
        exit 1
        ;;
esac

CHECKPOINT_NAME="checkpoint_${ACTIVE_CHECKPOINT}.pt"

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

if [ ! -f "$SAM2_ROOT/checkpoints/$CHECKPOINT_NAME" ]; then
    echo "错误: 未找到 $SAM2_ROOT/checkpoints/$CHECKPOINT_NAME"
    echo "请先运行: python3 run_reproducible_workflow.py --skip-frontend-build --skip-backend-smoke"
    exit 1
fi

if [ -n "$DICOM_SERIES_PATH" ] && [ ! -d "$DICOM_SERIES_PATH" ]; then
    echo "错误: DICOM 目录不存在: $DICOM_SERIES_PATH"
    exit 1
fi

export PYTORCH_ENABLE_MPS_FALLBACK=1
export BACKEND_HOST
export BACKEND_PORT
export APP_ROOT="$SAM2_ROOT"
export API_URL="http://localhost:$BACKEND_PORT"
export MODEL_SIZE=custom
export SAM2_CHECKPOINT_NAME="$CHECKPOINT_NAME"
export DATA_PATH="$SAM2_ROOT/demo/data"
export DEFAULT_VIDEO_PATH="${DEFAULT_VIDEO_PATH:-gallery/ct_bone.mp4}"
export WORKFLOW_MANIFEST_PATH="${WORKFLOW_MANIFEST_PATH:-$PROJECT_ROOT/output/workflow_manifest.json}"
export SEGMENTATION_EXPORTS_PATH="${SEGMENTATION_EXPORTS_PATH:-$PROJECT_ROOT/output/segmentations}"
export DICOM_SERIES_PATH
export PYTHONPATH="$PROJECT_ROOT:$SAM2_ROOT:${PYTHONPATH:-}"

echo "=== SAM2 后端启动 ==="
echo "APP_ROOT: $APP_ROOT"
echo "DATA_PATH: $DATA_PATH"
echo "MODEL_SIZE: $MODEL_SIZE"
echo "SAM2_CHECKPOINT_NAME: $SAM2_CHECKPOINT_NAME"
echo "DEFAULT_VIDEO_PATH: $DEFAULT_VIDEO_PATH"
echo "DICOM_SERIES_PATH: ${DICOM_SERIES_PATH:-未配置，导出使用体素坐标}"
echo "Backend: http://$BACKEND_HOST:$BACKEND_PORT"
echo ""

cd "$SERVER_DIR"
python3 -c 'import os; from waitress import serve; from app import app; serve(app, host=os.environ["BACKEND_HOST"], port=int(os.environ["BACKEND_PORT"]), threads=4, channel_timeout=600)'
