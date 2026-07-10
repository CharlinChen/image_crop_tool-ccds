# SD Image Tool

[![English](https://img.shields.io/badge/English-README-blue)](README.md)

> 面向 Stable Diffusion 工作流的浏览器端图片裁剪工具。

打开文件夹 → 浏览缩略图 → 缩放平移预览 → 框选正方形区域 → 裁剪输出标准尺寸。Flask + Canvas，零前端依赖。

![截图](webui.png)

![](https://img.shields.io/badge/python-3.12+-blue)
![](https://img.shields.io/badge/license-MIT-green)

## 功能

- **📁 文件夹浏览** — 打开任意本地文件夹，自动识别 JPG/PNG/WebP/BMP/GIF
- **🖼️ 缩略图侧边栏** — 懒加载预览图，快速扫览
- **🔍 Canvas 预览** — 左键拖拽平移，滚轮缩放，键盘快捷键
- **🎯 正方形选区** — 十字准星跟随鼠标，右键一键裁剪
- **⚡ 两种裁剪模式**：
  - *缩放模式* — 任意框选，输出统一 1024×1024（LANCZOS 高质量缩放）
  - *原始模式* — 锁定原图像素尺寸（如 1024×1024），不做二次处理，保留像素精度
- **📏 精确缩放** — 输入具体百分比（如 `120` → 120%），回车生效
- **💾 智能命名** — 指定输出目录，文件名冲突自动追加序号

## 快速开始

```bash
# 克隆并安装
git clone https://github.com/CharlinChen/image_crop_tool-ccds.git
cd image_crop_tool-ccds
pip install .

# 运行
python app.py
```

浏览器访问 `http://localhost:8080`。

## 环境要求

- Python 3.12+
- Flask ≥ 3.0
- Pillow ≥ 10.0

## 操作指南

| 操作 | 方式 |
|------|------|
| 加载文件夹 | 粘贴路径 → 回车，或点击「浏览」调用原生对话框 |
| 选择图片 | 点击左侧缩略图 |
| 平移 | 左键按住拖拽 |
| 缩放 | 滚轮（以鼠标位置为中心） |
| 精确缩放 | 工具栏输入百分比 → 回车 |
| 调整选区 | 拖动滑块（缩放模式）或输入目标像素（原始模式） |
| 裁剪 | 右键点击画布 |
| 适应窗口 | 键盘 `0` |
| 键盘平移 | 方向键 |
| 键盘缩放 | `+` / `-` |

## 项目结构

```
image_crop_tool-ccds/
├── app.py              # Flask 后端（路由 + Pillow 图片处理）
├── templates/
│   └── index.html      # 完整前端（HTML/CSS/JS/Canvas）
├── pyproject.toml      # 项目元数据与依赖
├── README.md           # English README
├── README_zh.md        # 中文说明（本文件）
└── spec/
    └── design.md       # 详细设计文档
```

## 架构

```
浏览器 (Canvas) ←→ Flask API ←→ Pillow
     │                  │
     │  渲染 + 输入      │  /api/list-images  扫描文件夹
     │  平移 + 缩放      │  /api/image        流式传输原图
     │  选区 + 裁剪      │  /api/thumbnail    生成缩略图
     │                  │  /api/crop         裁切 + 缩放
     └──────────────────┘  /api/browse-folder 原生文件夹对话框
```

- **前端**：单个 HTML 文件，Canvas 2D 渲染，无构建工具
- **后端**：Flask 路由 + Pillow 图片处理
- **通信**：REST API (fetch)，大文件流式传输

## API 接口

| 方法 | 路由 | 说明 |
|------|------|------|
| `GET` | `/` | 主页面 |
| `POST` | `/api/list-images` | 扫描文件夹图片列表 |
| `GET` | `/api/image` | 提供原图文件 |
| `GET` | `/api/thumbnail` | 生成 150px 宽缩略图 |
| `POST` | `/api/crop` | 裁切正方形区域并保存 |
| `POST` | `/api/browse-folder` | 打开原生文件夹对话框 |

详细 API 参考见 [spec/design.md](spec/design.md)。

## 扩展

架构天然支持扩展——新增 AI 模型 API 无需改动前端：

```python
# 示例：添加超分辨率 API
@app.route('/api/upscale', methods=['POST'])
def api_upscale():
    data = request.get_json()
    result = your_model.upscale(data['image_path'])
    return jsonify({'success': True, 'result_path': result})
```

前端只需 `fetch('/api/upscale', ...)` 即可调用。

## 许可证

MIT
