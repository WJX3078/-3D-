# Troubleshooting

## 前端一直停在 Loading demo

优先检查三件事：

```bash
curl -fsS http://localhost:7263/ready
curl -fsS http://localhost:7263/gallery/ct_bone.mp4 >/dev/null
python3 run_reproducible_workflow.py --skip-frontend-build
```

如果视频不是 H.264，浏览器端可能无法解码。重新运行 workflow 会重新生成 `output/processed/ct_bone.mp4` 并同步到 SAM2 gallery。

`/healthy` 返回 200 只表示进程仍在运行；排查前端加载必须使用 `/ready`。如果 `/ready` 返回 503，直接查看结构化检查结果：

```bash
curl -sS http://localhost:7263/ready | python3 -m json.tool
```

常见失败项会给出权重、默认视频、导出目录权限、剩余磁盘或 Python 依赖的处理建议。

## 3D 导出一直进行中

点击 `导出 3D` 后，POST 请求只负责创建后台任务，前端会每秒查询：

```text
GET /api/segmentations/export/<job-id>
```

阶段依次为 `preparing_volume`、`writing_volume`、`reconstructing_mesh`、`writing_artifacts`、`finalizing_manifest` 和 `complete`。前端等待上限为 10 分钟；超时后先检查终端中的 `job_id` 日志和 `/ready`。同一会话、同一对象的重复点击会复用仍在运行的任务。

单机默认最多保留 3 个活跃导出任务。HTTP 429 表示队列已满，请等待当前任务完成；这个限制同时约束排队 mask 体数据占用的内存。

如果 mask 尚未传播到全部帧，提交会返回 400。这不是服务故障，需要先完成全视频传播再导出。

## 端口被占用

完整启动脚本会主动检查 `7262/7263`：

```bash
./start_complete_demo.sh
```

如果提示端口占用，可以结束提示中的进程，或直接换端口：

```bash
./start_complete_demo.sh --backend-port 7363 --frontend-port 7362
```

## 终端无法输入中文路径

可以在项目根目录创建英文软链接，然后从英文路径进入：

```bash
cd /Users/bytedance/Desktop/codex
ln -s 3D* medical3d
cd medical3d
./start_complete_demo.sh
```

## checkpoint 找不到

SAM2 后端运行时默认读取：

```text
sam2-weight_map/checkpoints/checkpoint_390.pt
```

如果权重在其他位置，使用：

```bash
python3 run_reproducible_workflow.py --checkpoint-path /path/to/checkpoint_390.pt
```

## 构建前端失败

进入前端目录检查依赖：

```bash
cd sam2-weight_map/demo/frontend
npm install --legacy-peer-deps
npm run build
```

生产演示默认使用：

```text
VITE_API_URL=http://localhost:7263
```
