# 3D 医疗图像分割与重建 Demo

这是一个可复现的 3D 医疗图像 demo：把 CT PNG 切片转换成浏览器可播放的视频，接入 SAM2 交互式分割前端，并生成用于展示的 3D 点云产物。

## 这个项目能说明什么

- CT PNG 序列可以被重建为 H.264 视频，并在 SAM2 前端中交互式点选分割。
- 后端、前端、视频、点云和 manifest 可以通过一个固定入口重建。
- `output/workflow_manifest.json` 会记录输入、输出、参数和 checksum，方便复现实验结果。

## 这个项目暂时不能说明什么

- 当前 3D 点云默认来自 CT 灰度阈值，不等同于完整的 SAM2 mask 驱动三维重建。
- 当前 demo 不是临床级精度验证流程，没有 Dice、IoU、体积误差等医学评价指标。
- 当前输入默认是 PNG 切片；DICOM/NIfTI 的 spacing、orientation、windowing 还需要后续接入。

## 快速使用

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

完整重建生产链路：

```bash
python3 run_reproducible_workflow.py
```

启动前后端展示：

```bash
./start_complete_demo.sh
```

默认地址：

- 前端: http://localhost:7262
- 后端: http://localhost:7263

自定义端口、数据和输出目录：

```bash
./start_complete_demo.sh \
  --data-root CT图像 \
  --output-root output \
  --backend-port 7363 \
  --frontend-port 7362
```

也可以使用 Makefile：

```bash
make workflow
make demo
make test
make audit
```

## 主要产物

- `output/processed/ct_bone.mp4`: 浏览器可解码的 H.264 CT 视频
- `output/processed/point_cloud.ply`: 阈值重建点云
- `output/processed/mask_point_cloud.ply`: 从导出 mask 重建的点云，需手动运行 mask 重建入口
- `output/processed/mask_mesh.ply`: 从导出 mask 重建的 surface mesh，需手动运行 mask 重建入口
- `sam2-weight_map/demo/data/gallery/ct_bone.mp4`: SAM2 后端默认 gallery 视频
- `output/workflow_manifest.json`: 参数、路径、checksum 和阶段结果
- `output/reports/workflow_summary.md`: 面向展示的简短摘要

## 打包与分享

源码包建议只包含脚本、文档、小样例和 checksum。权重、原始 CT 数据、zip 包、生成物和内部消息日志不建议提交或分享。运行：

```bash
python3 scripts/audit_project.py
```

可以查看大文件、重复 checkpoint 和疑似无关消息文件。

## 从 mask 重建 mesh

如果后续从 SAM2 或其他工具导出了逐帧 mask PNG，可以运行：

```bash
python3 mask_reconstruction.py \
  --mask-dir path/to/masks \
  --output-dir output/processed \
  --spacing 1.0 1.0 1.0
```

这会生成 `mask_point_cloud.ply` 和 `mask_mesh.ply`。这一步比默认阈值点云更接近“mask 驱动的三维重建”。

## 兼容已有轻量流程

GitHub 仓库中原有的 `run_full_pipeline.py` 和 `src/medical3d_pipeline/` 仍然保留，可继续用于 CT/DICOM 转点云、Open3D 手动点云分割、FUNSR 重建准备和 Three.js 静态展示。当前 README 的主流程优先介绍新增的 SAM2 交互式前端 demo 与可复现 manifest 链路。

## 排障

常见问题见 [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md)。
