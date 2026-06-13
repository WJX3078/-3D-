# 🚀 SAM 2 Demo 超详细步骤指南

## 📍 你现在的位置

✅ 你已经在正确的目录了：`/Users/bytedance/Desktop/sam2-weight_map`

---

## 📦 方案一：使用简化安装脚本（推荐）

我为你创建了一个更简单的安装脚本！

### 第一步：运行简化安装脚本

在终端中复制并运行：

```bash
./install_simple.sh
```

这个脚本会安装所有必要的核心依赖。

---

## 📦 方案二：手动安装（如果方案一不行）

如果上面的脚本有问题，可以手动运行：

```bash
# 安装 SAM 2 核心依赖
pip3 install torch torchvision numpy tqdm hydra-core iopath pillow

# 安装 Demo 需要的依赖
pip3 install flask flask-cors av dataclasses-json eva-decord gunicorn imagesize pycocotools strawberry-graphql
```

---

## ✅ 第二步：验证安装是否成功

### 2.1 测试 SAM 2
```bash
python3 -c "import sam2; print('✅ SAM 2 安装成功')"
```

如果看到 "✅ SAM 2 安装成功"，说明成功！

### 2.2 测试 Demo 依赖
```bash
python3 -c "import flask; import strawberry; print('✅ Demo 依赖安装成功')"
```

如果看到 "✅ Demo 依赖安装成功"，说明成功！

---

## 🎯 第三步：启动后端

### 3.1 确保权重文件存在
先确认一下权重文件在正确位置：
```bash
ls -lh checkpoints/
```

你应该能看到 `checkpoint_400.pt` 文件。

### 3.2 启动后端（使用简化脚本）
```bash
./run_simple_demo.sh
```

### 3.3 你会看到类似这样的输出：
```
=== SAM 2 自定义权重 Demo 启动 ===

环境变量已设置:
  APP_ROOT: /Users/bytedance/Desktop/sam2-weight_map
  MODEL_SIZE: custom
  API_URL: http://localhost:5000

正在启动后端服务器...
访问地址: http://localhost:5000
健康检查: http://localhost:5000/healthy

按 Ctrl+C 停止服务器

 * Running on http://127.0.0.1:5000
```

---

## 🔍 第四步：验证后端是否正常运行

**不要关闭上面的终端！** 打开一个新的终端窗口，运行：

```bash
curl http://localhost:5000/healthy
```

如果看到输出 `OK`，恭喜你！后端运行成功了！🎉

---

## 📝 常见问题

### Q: 安装依赖时出错怎么办？
A: 如果安装过程中出现错误，可以尝试：
```bash
pip3 install --upgrade pip
```
然后再重新运行安装命令。

### Q: 端口被占用了怎么办？
A: 可以修改端口，或者查找并关闭占用端口的程序。

### Q: 想停止后端怎么办？
A: 在运行后端的终端中按 `Ctrl + C`

---

## 🎉 完成！

如果你看到 `curl http://localhost:5000/healthy` 返回 `OK`，说明：
- ✅ 依赖安装成功
- ✅ 权重文件加载成功
- ✅ 后端运行成功

下一步就可以开始使用 demo 了！
