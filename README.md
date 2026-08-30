# 3D 医疗图像分割与重建 Demo

这是一个可复现的 3D 医疗图像 demo：把 CT 切片接入 SAM2 交互式分割前端，将全帧 mask 导出为医学体数据，并通过 marching cubes 生成患者空间 mesh。

## 这个项目能说明什么

- CT PNG 序列可以被重建为 H.264 视频，并在 SAM2 前端中交互式点选分割。
- SAM2 全视频传播产生的 RLE mask 会在后端按会话保存，并可从前端一键导出 3D。
- 导出包包含 PNG、NPZ、NIfTI、PLY、STL、Dice/IoU 报告和 manifest。
- DICOM 的 spacing、origin 和 orientation 会转换为 LPS/RAS affine；数量或尺寸不匹配时拒绝错误绑定。
- 后端、前端、视频、点云、mesh 和 manifest 可以通过一个固定入口重建。
- `output/workflow_manifest.json` 会记录输入、输出、参数和 checksum，方便复现实验结果。

## 这个项目暂时不能说明什么

- 合成验证集的 Dice/IoU 只证明评测实现正确，不代表 checkpoint 390/400 的真实医学精度。
- 没有人工真值时，报告会标记 `ground_truth_missing`，不会生成虚假的指标。
- 当前默认演示视频与 `ZHANG JING RTKA/` 的 1347 张 DICOM 不是同一帧序列，因此默认导出使用体素坐标。只有逐帧对应的数据才能通过 `--dicom-dir` 绑定患者空间。
- 这是研究和面试展示项目，不是临床诊断软件。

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
./start_complete_demo.sh --active-checkpoint 390
```

切换为另一个训练快照：

```bash
./start_complete_demo.sh --active-checkpoint 400
```

默认地址：

- 前端: http://localhost:7262
- 后端: http://localhost:7263

前端顶部会显示后端在线状态和当前实际加载的 checkpoint；点击“工程证据”可以查看工作流指标、390/400 权重、产物状态和能力边界。

完成一次交互式分割：

1. 在 CT 视频目标区域添加正点，必要时添加负点修正边界。
2. 点击传播按钮，让 SAM2 生成整段视频 mask。
3. 传播状态完成后点击 `导出 3D`。
4. 导出立即进入后台任务，弹窗实时显示体数据写入、marching cubes、产物写入和 manifest 阶段。
5. 完成后弹窗显示 mask 覆盖、前景体素、mesh 顶点/面数、DICOM 状态和 Dice/IoU 状态，并可下载 NIfTI、PLY、STL 和 manifest。

后端使用 Waitress 单进程、多请求线程运行，SAM2 推理继续由锁串行保护，3D 导出由单独的单工作线程队列执行。`GET /healthy` 只表示进程存活；`GET /ready` 还会验证模型、权重、默认视频、导出目录、剩余磁盘和医学导出依赖。完整启动脚本只有在 `/ready` 返回 200 后才会启动前端。

自定义端口、数据和输出目录：

```bash
./start_complete_demo.sh \
  --data-root CT图像 \
  --output-root output \
  --backend-port 7363 \
  --frontend-port 7362
```

若演示视频确实由同一套 DICOM 按空间顺序逐帧生成，可以附加：

```bash
./start_complete_demo.sh --dicom-dir /path/to/matching/dicom-series
```

后端会严格检查 mask 的 `(z, y, x)` 是否与 DICOM 的切片数、Rows、Columns 一致。

也可以使用 Makefile：

```bash
make workflow
make demo
make test
make test-all
make synthetic-validation
make audit
```

单机演示默认限制为最多 3 个活跃推理会话、3 个活跃导出任务、会话闲置 2 小时过期、导出任务状态保留 1 小时、导出产物保留 24 小时且最多 10 份。可通过 `SESSION_TTL_SECONDS`、`MAX_LIVE_SESSIONS`、`MAX_ACTIVE_EXPORT_JOBS`、`EXPORT_JOB_RETENTION_SECONDS`、`EXPORT_RETENTION_SECONDS`、`MAX_RETAINED_EXPORTS` 和 `MIN_EXPORT_FREE_BYTES` 调整。队列满时新任务返回 HTTP 429；同一会话与对象会直接复用已有任务。清理器只处理所选 `--output-root/segmentations/` 下符合时间戳格式的导出目录，不会触碰合成验证、原始数据或用户指定路径。

## 主要产物

- `output/processed/ct_bone.mp4`: 浏览器可解码的 H.264 CT 视频
- `output/processed/point_cloud.ply`: 阈值重建点云
- `output/segmentations/<export-id>/mask_volume.npz`: `(z, y, x)` 二值体数据和 affine
- `output/segmentations/<export-id>/mask_volume.nii.gz`: RAS 空间 NIfTI mask
- `output/segmentations/<export-id>/mesh.ply`: marching cubes mesh
- `output/segmentations/<export-id>/mesh.stl`: 可用于常见 3D/打印软件的 mesh
- `output/segmentations/<export-id>/metrics.json`: Dice/IoU 或 `ground_truth_missing`
- `output/segmentations/<export-id>/manifest.json`: 空间、模型来源、参数、输入/逐帧 mask 聚合指纹和产物 checksum；DICOM Series UID 只保留 SHA-256 指纹
- `sam2-weight_map/demo/data/gallery/ct_bone.mp4`: SAM2 后端默认 gallery 视频
- `output/workflow_manifest.json`: 参数、路径、checksum 和阶段结果
- `output/reports/workflow_summary.md`: 面向展示的简短摘要

## 面试展示

完整的五分钟展示顺序、项目介绍话术、权重说明和常见问题见 [docs/INTERVIEW_DEMO.md](docs/INTERVIEW_DEMO.md)。

390 和 400 在项目中被登记为两个不同的 `SAM 2.1 Hiera Large + PEFT LoRA r=8` 训练快照。前端展示 epoch、训练步数、文件大小、SHA256 和运行中状态，但 checkpoint 的验证步数均为 0，仓库也没有训练曲线或验证集指标，因此不能仅根据编号判断 400 的精度高于 390。

## 打包与分享

源码包建议只包含脚本、文档、小样例和 checksum。权重、原始 CT 数据、zip 包、生成物和内部消息日志不建议提交或分享。运行：

```bash
python3 scripts/audit_project.py
```

可以查看大文件、重复 checkpoint 和疑似无关消息文件。

## 离线评测与重建

从 SAM2 或其他工具得到逐帧 mask PNG 后，可以运行统一 CLI：

```bash
python3 medical_segmentation_pipeline.py \
  --mask-dir path/to/masks \
  --dicom-dir path/to/matching/dicom \
  --ground-truth-dir path/to/manual-ground-truth \
  --output-dir output/segmentations/case-001
```

`--ground-truth-dir` 可省略；省略时仍生成体数据和 mesh，但不计算精度。预测与真值支持同尺寸 PNG 序列、NPY、NPZ 或 NIfTI；NIfTI/带 affine 的 NPZ 会保留源 RAS 空间并为 mesh 转换为 LPS。

运行隐私安全的合成回归验证：

```bash
python3 scripts/run_synthetic_medical_validation.py
```

当前基准结果为 Dice `0.885626`、IoU `0.794730`、2078 个 mesh 顶点和 4152 个三角面。它只用于验证数据、空间、mesh 和指标链路。

## 兼容已有轻量流程

GitHub 仓库中原有的 `run_full_pipeline.py` 和 `src/medical3d_pipeline/` 仍然保留，可继续用于 CT/DICOM 转点云、Open3D 手动点云分割、FUNSR 重建准备和 Three.js 静态展示。当前 README 的主流程优先介绍新增的 SAM2 交互式前端 demo 与可复现 manifest 链路。

## 排障

常见问题见 [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md)。
