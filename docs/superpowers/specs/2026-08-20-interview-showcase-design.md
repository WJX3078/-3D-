# 面试展示版工程工作台设计

## 目标

把现有 SAM2 视频分割 demo 整理为可用于算法工程、AI 应用或全栈岗位面试的工程工作台。第一屏必须能直接完成点提示分割，同时让面试官看见当前模型、运行设备、复现输入、输出产物和项目能力边界。

## 设计原则

- 保留分割编辑器为主要操作区，不增加营销落地页。
- 只展示可由运行时或清单证明的数据，不虚构 Dice、IoU 或训练曲线。
- 明确区分交互式 SAM2 分割与当前阈值点云重建，避免把两条链路包装成同一结果。
- 390 和 400 都作为可用训练快照登记；界面只把后端实际加载的权重标记为运行中。
- 桌面端使用顶部状态栏和右侧抽屉；窄屏抽屉覆盖内容，但不改变原编辑器的移动端工具栏。

## 页面结构

### 顶部状态栏

显示项目名 `MedSeg 3D`、研究原型标签、后端在线状态、当前 checkpoint 和“工程证据”按钮。状态接口不可用时显示离线，不阻塞原有错误边界。

### 分割工作区

沿用现有 `Toolbar`、`DemoVideoEditor` 和 `StatsView`，不改动 SAM2 的点提示、对象管理和视频传播逻辑。页面内容在状态栏下方占满剩余空间。

### 工程证据抽屉

抽屉包含四组信息：

1. 工作流：CT PNG、H.264 视频、SAM2 交互分割、PLY 点云。
2. 复现指标：切片数、视频帧数、点云点数和当前设备。
3. 模型注册表：390/400 是否存在、文件大小、SHA256 摘要和当前激活状态。
4. 能力边界：交互分割与阈值点云已完成；mask 驱动 mesh、医学精度验证和临床可用性未完成。

## 后端接口

新增 `GET /api/project-status`。响应不暴露本机绝对路径，结构如下：

```json
{
  "service": {"status": "ready", "device": "mps", "modelSize": "custom"},
  "activeCheckpoint": "checkpoint_390.pt",
  "models": [
    {"id": "checkpoint-390", "filename": "checkpoint_390.pt", "available": true, "active": true, "sizeBytes": 1013140024, "sha256": "..."}
  ],
  "workflow": {"ctSlices": 383, "videoFrames": 150, "pointCount": 37644, "videoCodec": "h264"},
  "artifacts": {"video": true, "pointCloud": true, "manifest": true, "mesh": false}
}
```

权重元数据来自 `checkpoints/model_registry.json`，实际存在性和大小由后端启动时读取。工作流指标来自 `output/workflow_manifest.json`；清单缺失时返回空值而不是伪造默认结果。

## 权重选择

`SAM2_CHECKPOINT_NAME` 控制自定义模型加载哪个文件，默认 `checkpoint_390.pt`。`start_sam2_backend.sh` 和 `start_complete_demo.sh` 接受 `--active-checkpoint 390|400`，启动前检查对应文件存在，并把选择传给后端。切换权重需要重启后端，不在网页中伪装成热切换。

## 错误处理

- 状态接口失败：状态栏显示后端离线，证据抽屉显示重试按钮，原有 Relay 加载错误继续负责分割数据错误。
- 清单缺失：工作流数值显示 `--`，产物状态显示未发现。
- 权重缺失：启动脚本在加载模型前失败并打印具体文件路径。
- registry 格式错误：后端记录警告并至少返回当前权重的实际文件信息。

## 验证

- Python 单元测试验证 390/400 选择、状态响应的脱敏字段和清单解析。
- 前端 TypeScript 构建验证组件类型和资源引用。
- Shell 语法检查验证两个启动脚本。
- 运行后检查 `/healthy`、`/api/project-status`、GraphQL 默认视频和 H.264 静态视频。
- 桌面与窄屏截图检查状态栏、抽屉和分割编辑器没有重叠。
