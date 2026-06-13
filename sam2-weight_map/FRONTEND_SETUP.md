# 🎨 前端环境设置指南

## ⚠️ 当前问题

你的系统上没有安装 **Node.js** 和 **npm/yarn**，这是运行前端所必需的。

---

## 📦 安装 Node.js

### 方式一：使用 Homebrew（推荐）

如果你已经安装了 Homebrew，运行：

```bash
brew install node
```

### 方式二：从官网下载

1. 访问 https://nodejs.org/
2. 下载 LTS 版本（长期支持版）
3. 安装下载的 pkg 文件

---

## ✅ 验证安装

安装完成后，在终端运行：

```bash
node --version
npm --version
```

应该能看到版本号，说明安装成功。

---

## 🚀 启动前端

安装好 Node.js 后，重新运行：

```bash
./start_frontend.sh
```

脚本会自动：
1. 检测使用 npm 还是 yarn
2. 安装依赖（如果需要）
3. 启动前端开发服务器

---

## 📝 完整流程总结

```
# 1. 安装 Node.js（如果还没安装）
brew install node

# 2. 确保后端正在运行（终端 1）
./run_simple_demo.sh

# 3. 启动前端（终端 2）
./start_frontend.sh

# 4. 浏览器访问
http://localhost:7262
```

---

## 💡 提示

- **Node.js** 是一个 JavaScript 运行时环境
- **npm** 是 Node.js 的包管理器（安装 Node.js 时会自动安装）
- **yarn** 是另一个流行的包管理器（可选）
- 安装 Node.js 后，前端依赖会自动下载和安装
