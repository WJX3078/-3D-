# 🦴 CT 骨骼标注使用指南

## 📋 概述

本指南介绍如何使用训练好的骨骼 SAM2 权重来标注 CT 图像中的人体骨骼。

---

## 🚀 快速开始

### 第一步：准备你的 CT 数据

将你的 CT 图像（PNG/JPG/TIFF/NPY 格式）放在一个文件夹中，例如：
```
./my_ct_images/
├── slice_0001.png
├── slice_0002.png
├── slice_0003.png
└── ...
```

### 第二步：处理 CT 数据

在项目根目录运行：

```bash
python prepare_ct_data.py ./my_ct_images
```

这会：
1. 使用骨骼专用的窗宽窗位（C=300, W=1500）处理图像
2. 将图像复制到 demo 的 gallery 目录

### 第三步：启动 Demo

**终端 1（后端）**：
```bash
./run_simple_demo.sh
```

**终端 2（前端）**：
```bash
./start_frontend.sh
```

**浏览器**：
打开 `http://localhost:7262`

---

## 🎨 使用 SAM2 标注骨骼

### 基础标注流程

1. **选择 CT 图像序列**
   - 在 demo 界面中选择你的 CT 图像

2. **添加骨骼标注点**
   - 在某一帧中，点击骨骼区域添加正标注点（绿色）
   - 点击非骨骼区域添加负标注点（红色）

3. **查看分割结果**
   - SAM2 会实时显示分割结果
   - 调整标注点直到结果满意

4. **传播到其他帧**
   - 点击「Track & Play」按钮
   - SAM2 会自动将标注传播到整个序列

### 高级技巧

#### 窗宽窗位调整

如果骨骼显示不清晰，可以修改 `ct_processor.py` 中的参数：

```python
# 在 demo/backend/server/inference/ct_processor.py 中修改
processor = CTProcessor(
    window_center=300,   # 调整这个值
    window_width=1500     # 调整这个值
)
```

常用的骨骼窗宽窗位：
- **标准骨骼**: C=300, W=1500
- **骨小梁**: C=500, W=2000
- **软组织**: C=50, W=350

---

## 📁 项目结构

```
sam2-weight_map/
├── prepare_ct_data.py          # CT 数据准备脚本
├── demo/
│   └── backend/
│       └── server/
│           └── inference/
│               ├── predictor.py           # SAM2 预测器（已修改支持 custom 权重）
│               └── ct_processor.py        # CT 图像处理器（新增）
└── checkpoints/
    └── checkpoint_400.pt      # 你的骨骼训练权重
```

---

## 🔧 自定义配置

### 使用自定义窗宽窗位

编辑 `prepare_ct_data.py` 或直接使用 `ct_processor.py`：

```python
from demo.backend.server.inference.ct_processor import CTProcessor

# 使用不同的窗宽窗位
processor = CTProcessor(window_center=400, window_width=2000)
processor.process_image_folder("./my_ct", "./output")
```

### 创建视频用于标注

```bash
python prepare_ct_data.py ./my_ct_images --video ./ct_bone_video.mp4 --fps 5
```

---

## 💡 最佳实践

1. **先在中间帧标注**: 选择序列中间的一帧进行初始标注
2. **使用多个标注点**: 2-5 个正点通常能获得更好的结果
3. **检查结果**: 传播后浏览整个序列，必要时在问题帧添加修正点
4. **保存结果**: 标注完成后可以导出 masks 用于 3D 重建

---

## 🎯 下一步：3D 骨骼重建

标注完成后，可以使用分割结果进行 3D 重建。参考 `README.md` 中的 3D 重建部分。

---

## ⚠️ 注意事项

- CT 图像必须是 2D 切片序列
- 确保图像按顺序命名（slice_0001.png, slice_0002.png...）
- 权重文件 checkpoint_400.pt 必须在 checkpoints/ 目录下
- MODEL_SIZE 环境变量必须设置为 "custom"
