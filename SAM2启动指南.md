# SAM2 服务启动指南

## ⚠️ 当前状态

- ✅ 所有数据已准备完成
- ✅ checkpoint_390.pt 已配置
- ✅ ct_bone.mp4 视频已生成
- ✅ 3D点云已生成
- ⏳ SAM2服务需要 Python 3.10+ 环境

---

## 📋 环境要求

SAM2 后端需要：
- Python 3.10+
- PyTorch 2.5.1+
- SAM2 包已安装

---

## 🚀 启动方式

### 方式一：使用 Conda（推荐）

如果有 conda 环境：

```bash
# 1. 激活 conda 环境（假设环境名为 sam2）
conda activate sam2

# 2. 安装 SAM2
cd <项目根目录>/sam2-weight_map
pip install -e '.[interactive-demo]'

# 3. 启动后端（使用 checkpoint_390.pt）
cd demo/backend/server
PYTORCH_ENABLE_MPS_FALLBACK=1 \
APP_ROOT="$(pwd)/../../../" \
API_URL=http://localhost:7263 \
MODEL_SIZE=custom \
DATA_PATH="$(pwd)/../../data" \
DEFAULT_VIDEO_PATH=gallery/ct_bone.mp4 \
python3 -m flask run --host 0.0.0.0 --port 7263

# 4. 启动前端（新终端）
cd <项目根目录>/sam2-weight_map/demo/frontend
yarn install  # 首次运行
yarn dev --port 7262
```

---

### 方式二：使用 Docker

```bash
cd <项目根目录>/sam2-weight_map
docker compose up --build
```

然后访问：http://localhost:7262

---

## 📁 已准备好的文件

| 文件 | 位置 | 用途 |
|------|------|------|
| ct_bone.mp4 | `sam2-weight_map/demo/data/gallery/` | CT图像视频（用于SAM2） |
| checkpoint_390.pt | `sam2-weight_map/checkpoints/` | 修改后的SAM2权重 |
| bone_pointcloud.ply | `output_ct_light/` | 3D点云 |
| 3D点云转mesh网格_轻量版.py | - | 点云生成脚本 |

---

## 🎯 使用流程

1. 启动 SAM2 后端和前端
2. 访问 http://localhost:7262
3. 选择 **ct_bone.mp4** 视频
4. 添加标注点进行粗略分割
5. 如需精细修改，使用 `pointcloud_masking_final.py`

---

## 📝 完整工作流总结

```
CT图像/ (PNG序列)
    ↓
    ├─→ convert_ct_to_video.py → ct_bone.mp4 → SAM2 (checkpoint_390.pt) → 粗略分割
    │
    └─→ 3D点云转mesh网格_轻量版.py → bone_pointcloud.ply → pointcloud_masking_final.py → 精细修改
```
