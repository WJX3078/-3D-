# Troubleshooting

## 前端一直停在 Loading demo

优先检查三件事：

```bash
curl -fsS http://localhost:7263/healthy
curl -fsS http://localhost:7263/gallery/ct_bone.mp4 >/dev/null
python3 run_reproducible_workflow.py --skip-frontend-build
```

如果视频不是 H.264，浏览器端可能无法解码。重新运行 workflow 会重新生成 `output/processed/ct_bone.mp4` 并同步到 SAM2 gallery。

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
