# SAM 2 Demo 问题排查指南

## 常见问题：后端不存在

### 问题原因
最常见的原因是项目依赖没有正确安装。

### 解决方案

#### 步骤 1：安装项目依赖

在项目根目录运行：

```bash
# 首先确保你在项目根目录
cd /Users/bytedance/Desktop/sam2-weight_map

# 安装项目的基础依赖
pip install -e ".[dev]"

# 安装交互式 demo 需要的依赖
pip install -e ".[interactive-demo]"
```

#### 步骤 2：验证安装

```bash
# 测试 SAM 2 是否可以导入
python3 -c "import sam2; print('SAM 2 安装成功')"

# 测试 demo 依赖是否安装
python3 -c "import flask; import strawberry; print('Demo 依赖安装成功')"
```

#### 步骤 3：启动后端

**方式一：使用启动脚本**
```bash
./run_custom_demo.sh
```

**方式二：使用简单的 Flask 开发服务器（推荐用于调试）**

创建一个简单的启动脚本：

```bash
cd demo/backend/server/

# 设置环境变量
export APP_ROOT="$(pwd)/../../../"
export API_URL=http://localhost:7263
export MODEL_SIZE=custom
export DATA_PATH="$(pwd)/../../data"
export DEFAULT_VIDEO_PATH=gallery/05_default_juggle.mp4

# 使用 Flask 开发服务器启动（更容易看到错误信息）
python3 app.py
```

这会在 http://localhost:5000 启动后端。

#### 步骤 4：验证后端是否运行

在另一个终端中测试：

```bash
curl http://localhost:7263/healthy
# 或者如果使用 5000 端口
curl http://localhost:5000/healthy
```

如果返回 "OK"，说明后端正常运行。

### 其他常见问题

1. **CUDA 相关错误**
   - 如果没有 GPU，可以设置 `export SAM2_DEMO_FORCE_CPU_DEVICE=1`

2. **权重文件找不到**
   - 确保 `checkpoint_400.pt` 在 `checkpoints/` 目录下
   - 检查文件权限

3. **端口被占用**
   - 修改启动脚本中的端口号
   - 或者终止占用端口的进程

### 快速测试脚本

你也可以创建一个最小化的测试来验证模型加载：

```python
import torch
from pathlib import Path

# 测试权重文件存在
checkpoint_path = Path("./checkpoints/checkpoint_400.pt")
print(f"权重文件存在: {checkpoint_path.exists()}")

if checkpoint_path.exists():
    # 尝试加载权重
    try:
        sd = torch.load(checkpoint_path, map_location="cpu")
        print(f"权重文件加载成功，包含键: {list(sd.keys())}")
    except Exception as e:
        print(f"加载权重时出错: {e}")
```
