# SAM 2 自定义权重 Demo 指南

## ⚠️ 重要：首先安装依赖！

如果显示"后端不存在"，最可能的原因是**项目依赖没有安装**。

### 第一步：安装项目依赖

```bash
cd /Users/bytedance/Desktop/sam2-weight_map

# 安装项目基础依赖
pip install -e ".[dev]"

# 安装交互式 demo 需要的依赖
pip install -e ".[interactive-demo]"
```

### 验证安装

```bash
# 测试 SAM 2 是否可以导入
python3 -c "import sam2; print('✅ SAM 2 安装成功')"

# 测试 demo 依赖
python3 -c "import flask; import strawberry; print('✅ Demo 依赖安装成功')"
```

---

## 准备工作

1. 确保你已经将 `checkpoint_400.pt` 放入 `checkpoints/` 目录
2. **必须先安装依赖**（见上面）

## 运行方式

### 🚀 方式一：使用简化启动脚本（推荐，易于调试）

```bash
./run_simple_demo.sh
```

这个脚本：
- 使用 Flask 开发服务器（端口 5000）
- 更容易看到错误信息
- 自动检查权重文件是否存在

### 方式二：使用 Gunicorn（生产环境）

```bash
./run_custom_demo.sh
```

### 方式三：手动运行

```bash
cd demo/backend/server/

# 设置环境变量
export APP_ROOT="$(pwd)/../../../"
export API_URL=http://localhost:5000
export MODEL_SIZE=custom
export DATA_PATH="$(pwd)/../../data"

# 使用 Flask 开发服务器启动
python3 app.py
```

## 验证后端是否运行

在另一个终端中运行：

```bash
# 如果使用简化脚本（端口 5000）
curl http://localhost:5000/healthy

# 如果使用 Gunicorn（端口 7263）
curl http://localhost:7263/healthy
```

如果返回 `OK`，说明后端正常运行！

## 访问 Demo

后端启动后：
- 健康检查：http://localhost:5000/healthy
- 后端 API：http://localhost:5000/graphql

## 常见问题排查

遇到问题？请查看 `TROUBLESHOOTING.md` 文件获取详细的排查步骤。

## 注意事项

- `MODEL_SIZE=custom` 会自动使用 `checkpoints/checkpoint_400.pt`
- 该权重基于 `sam2.1_hiera_large` 配置
- 如果没有 GPU，设置 `export SAM2_DEMO_FORCE_CPU_DEVICE=1`
- 在 macOS 上，性能会比 CUDA 慢，这是正常的
