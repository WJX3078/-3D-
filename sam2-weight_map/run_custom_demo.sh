#!/bin/bash
# SAM 2 Demo with custom checkpoint

echo "Starting SAM 2 Demo with custom checkpoint_400.pt..."

# Set environment variables
export APP_ROOT="$(pwd)"
export API_URL=http://localhost:7263
export MODEL_SIZE=custom
export DATA_PATH="$(pwd)/demo/data"
export DEFAULT_VIDEO_PATH=gallery/05_default_juggle.mp4

# Navigate to backend server directory
cd demo/backend/server/

# Start the backend server
echo "Starting backend server on port 7263..."
PYTORCH_ENABLE_MPS_FALLBACK=1 \
gunicorn \
    --worker-class gthread app:app \
    --workers 1 \
    --threads 2 \
    --bind 0.0.0.0:7263 \
    --timeout 60
