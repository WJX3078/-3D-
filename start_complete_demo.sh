#!/bin/bash
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "$0")" && pwd)"
BACKEND_PORT="${BACKEND_PORT:-7263}"
BACKEND_HOST="${BACKEND_HOST:-127.0.0.1}"
FRONTEND_PORT="${FRONTEND_PORT:-7262}"
DATA_ROOT="${DATA_ROOT:-$PROJECT_ROOT/CT图像}"
OUTPUT_ROOT="${OUTPUT_ROOT:-$PROJECT_ROOT/output}"
CHECKPOINT_PATH="${CHECKPOINT_PATH:-}"
ACTIVE_CHECKPOINT="${ACTIVE_CHECKPOINT:-390}"
DICOM_DIR="${DICOM_DIR:-}"

usage() {
    cat <<EOF
用法:
  ./start_complete_demo.sh [options]

Options:
  --backend-port PORT     后端端口，默认 7263
  --backend-host HOST     后端监听地址，默认 127.0.0.1
  --frontend-port PORT    前端端口，默认 7262
  --data-root DIR         CT PNG 切片目录，默认 ./CT图像
  --checkpoint-path FILE  checkpoint_390.pt 的来源路径
  --active-checkpoint N   后端加载的训练快照，支持 390 或 400，默认 390
  --output-root DIR       可复现产物输出目录，默认 ./output
  --dicom-dir DIR         与演示视频逐帧对应的 DICOM 序列，用于导出患者空间 mesh
  -h, --help              显示帮助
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
        --frontend-port)
            FRONTEND_PORT="$2"
            shift 2
            ;;
        --data-root)
            DATA_ROOT="$2"
            shift 2
            ;;
        --checkpoint-path)
            CHECKPOINT_PATH="$2"
            shift 2
            ;;
        --active-checkpoint)
            ACTIVE_CHECKPOINT="$2"
            shift 2
            ;;
        --output-root)
            OUTPUT_ROOT="$2"
            shift 2
            ;;
        --dicom-dir)
            DICOM_DIR="$2"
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

cleanup() {
    if [ -n "${BACKEND_PID:-}" ]; then
        kill "$BACKEND_PID" 2>/dev/null || true
    fi
}
trap cleanup EXIT INT TERM

port_pids() {
    lsof -tiTCP:"$1" -sTCP:LISTEN 2>/dev/null || true
}

ensure_port_free() {
    local port="$1"
    local name="$2"
    local pids
    pids="$(port_pids "$port")"
    if [ -n "$pids" ]; then
        echo "错误: $name 端口已被占用: $port"
        echo "占用进程:"
        lsof -nP -iTCP:"$port" -sTCP:LISTEN || true
        echo ""
        echo "处理方式: 结束上面的进程，或改用 --${name}-port 指定其他端口。"
        exit 1
    fi
}

WORKFLOW_ARGS=(
    "$PROJECT_ROOT/run_reproducible_workflow.py"
    --data-root "$DATA_ROOT"
    --output-root "$OUTPUT_ROOT"
    --backend-port "$BACKEND_PORT"
    --frontend-port "$FRONTEND_PORT"
    --skip-backend-smoke
)

if [ -n "$CHECKPOINT_PATH" ]; then
    WORKFLOW_ARGS+=(--checkpoint-path "$CHECKPOINT_PATH")
fi

echo "=== 3D 医疗图像分割与重建 - 生产演示 ==="
echo "Project: $PROJECT_ROOT"
echo "Data: $DATA_ROOT"
echo "Output: $OUTPUT_ROOT"
echo "Active checkpoint: $CHECKPOINT_NAME"
echo "DICOM: ${DICOM_DIR:-未配置，SAM2 导出使用体素坐标}"
echo ""

ensure_port_free "$BACKEND_PORT" "backend"
ensure_port_free "$FRONTEND_PORT" "frontend"

echo "[1/3] 校验并重建可复现产物"
python3 "${WORKFLOW_ARGS[@]}"

echo ""
echo "[2/3] 启动 SAM2 后端: http://$BACKEND_HOST:$BACKEND_PORT"
BACKEND_ARGS=(--backend-host "$BACKEND_HOST" --active-checkpoint "$ACTIVE_CHECKPOINT")
if [ -n "$DICOM_DIR" ]; then
    BACKEND_ARGS+=(--dicom-dir "$DICOM_DIR")
fi
BACKEND_PORT="$BACKEND_PORT" \
BACKEND_HOST="$BACKEND_HOST" \
WORKFLOW_MANIFEST_PATH="$OUTPUT_ROOT/workflow_manifest.json" \
SEGMENTATION_EXPORTS_PATH="$OUTPUT_ROOT/segmentations" \
"$PROJECT_ROOT/start_sam2_backend.sh" \
    "${BACKEND_ARGS[@]}" &
BACKEND_PID="$!"

echo "等待后端就绪检查..."
for _ in $(seq 1 120); do
    if ! kill -0 "$BACKEND_PID" 2>/dev/null; then
        echo "错误: 后端进程在就绪前退出"
        exit 1
    fi
    if curl -fsS "http://$BACKEND_HOST:$BACKEND_PORT/ready" >/dev/null 2>&1; then
        echo "后端已就绪（模型、权重、视频、导出目录、磁盘与依赖均通过）"
        break
    fi
    sleep 1
done

if ! curl -fsS "http://$BACKEND_HOST:$BACKEND_PORT/ready" >/dev/null 2>&1; then
    echo "错误: 后端未能在 120 秒内就绪"
    curl -sS "http://$BACKEND_HOST:$BACKEND_PORT/ready" 2>/dev/null | python3 -c '
import json
import sys

try:
    report = json.load(sys.stdin)
except Exception:
    print("无法读取后端就绪报告，请查看上方后端日志。")
    raise SystemExit(0)
for name, check in report.get("checks", {}).items():
    if not check.get("ok"):
        print("- {}: {}".format(name, check.get("message", "failed")))
        print("  处理: {}".format(check.get("remediation", "inspect backend logs")))
'
    exit 1
fi

echo ""
echo "[3/3] 启动前端生产预览: http://localhost:$FRONTEND_PORT"
cd "$PROJECT_ROOT/sam2-weight_map"
BACKEND_PORT="$BACKEND_PORT" FRONTEND_PORT="$FRONTEND_PORT" FRONTEND_MODE=preview SKIP_BUILD=1 ./start_frontend.sh
