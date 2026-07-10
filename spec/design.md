# SD Image Tool — 设计文档

面向 Stable Diffusion 工作流的本地图片裁剪工具。浏览器中打开，Canvas 渲染图片，鼠标交互框选正方形区域，裁剪并输出标准尺寸图片。

---

## 目录

1. [架构总览](#1-架构总览)
2. [技术选型](#2-技术选型)
3. [项目结构](#3-项目结构)
4. [后端设计](#4-后端设计)
5. [前端设计](#5-前端设计)
6. [Canvas 交互模型](#6-canvas-交互模型)
7. [裁剪模式](#7-裁剪模式)
8. [API 参考](#8-api-参考)
9. [扩展指南](#9-扩展指南)

---

## 1. 架构总览

```
┌─────────────────────────────────────────────────────────┐
│                    浏览器 (Browser)                      │
│  ┌──────────────────────────────────────────────────┐   │
│  │              index.html (单文件 SPA)               │   │
│  │  ┌────────┐  ┌──────────┐  ┌──────────────────┐  │   │
│  │  │ 工具栏  │  │ 侧边栏    │  │  Canvas 预览区    │  │   │
│  │  │ 路径/   │  │ 缩略图    │  │  • drawImage      │  │   │
│  │  │ 模式/   │  │ 列表      │  │  • 选区覆盖层     │  │   │
│  │  │ 缩放   │  │           │  │  • 交互事件       │  │   │
│  │  └────────┘  └──────────┘  └──────────────────┘  │   │
│  └──────────────────────────────────────────────────┘   │
│         │  fetch()                           │           │
└─────────┼────────────────────────────────────┼───────────┘
          │                                    │
┌─────────┼────────────────────────────────────┼───────────┐
│         ▼                                    ▼           │
│               Flask 后端 (app.py)                         │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐   │
│  │ /api/list-   │  │ /api/thumb-  │  │ /api/crop    │   │
│  │ images       │  │ nail         │  │              │   │
│  │ 扫描文件夹    │  │ 生成缩略图    │  │ 裁切+缩放     │   │
│  └──────────────┘  └──────────────┘  └──────────────┘   │
│  ┌──────────────┐  ┌──────────────┐                     │
│  │ /api/image   │  │ /api/browse- │                     │
│  │ 流式传输原图  │  │ folder       │                     │
│  │              │  │ 原生文件夹对话框│                    │
│  └──────────────┘  └──────────────┘                     │
└──────────────────────────────────────────────────────────┘
```

**设计原则**：
- **前后端一体**：单个 `app.py` + 单个 `index.html`，无构建工具、无 npm
- **前端处理交互，后端处理图片**：Canvas 负责所有渲染和事件，Flask 只做 I/O 和 Pillow 处理
- **可扩展**：后端路由即插即用，后续添加 AI 模型 API 无需修改前端架构

---

## 2. 技术选型

| 层面 | 选择 | 版本 | 理由 |
|------|------|------|------|
| Web 框架 | Flask | ≥3.0 | 轻量、成熟、路由简洁，适合小工具和 API 扩展 |
| 图片处理 | Pillow | ≥10.0 | Python 图片处理标准库，LANCZOS 高质量缩放 |
| 前端渲染 | Canvas 2D API | 浏览器原生 | `drawImage` + `transform` 实现平移缩放，GPU 加速 |
| 前端样式 | 原生 CSS | — | 零依赖，暗色主题，CSS 变量便于定制 |
| 文件对话框 | tkinter 子进程 | Python 内置 | 绕过浏览器安全限制，调用原生 OS 对话框 |

### 为什么不用 Canvas 的替代方案？

| 方案 | 问题 |
|------|------|
| CSS Transform (`<img>` + `scale/translate`) | 选区覆盖层定位受 transform 影响，坐标换算复杂 |
| WebGL / WebGPU | 过度设计，图片预览不需要 3D 管线 |
| OpenSeadragon / Leaflet | 为超大图/地图设计，引入额外依赖 |

Canvas 2D 是图片查看器的正确抽象层级：足够底层以精确控制渲染，足够高层以不操心 GPU。

---

## 3. 项目结构

```
sd_img_tool/
├── app.py                  # Flask 后端（路由 + 图片处理）
├── templates/
│   └── index.html          # 完整前端（HTML/CSS/JS/Canvas）
├── pyproject.toml          # 项目元数据与依赖
├── README.md               # 项目说明
└── spec/
    └── design.md           # 本设计文档
```

**全部代码量**：
- `app.py`：约 140 行
- `index.html`：约 500 行（含 CSS + JS）

---

## 4. 后端设计

### 4.1 Flask 应用结构

```python
app.py
├── 配置常量（SUPPORTED_EXT）
├── 工具函数
│   ├── scan_images(folder)   → 扫描文件夹
│   └── do_crop(...)          → 裁切 + 缩放 + 保存
├── 路由
│   ├── GET  /                 → 主页面
│   ├── POST /api/list-images  → 图片列表
│   ├── GET  /api/image        → 原图流式传输
│   ├── GET  /api/thumbnail    → 缩略图生成（内存中）
│   ├── POST /api/crop         → 裁切操作
│   └── POST /api/browse-folder → 原生文件夹对话框
└── 启动
    └── app.run(host='127.0.0.1', port=8080, threaded=True)
```

### 4.2 图片处理函数

```python
def do_crop(image_path, cx, cy, size, out_dir, no_resize=False) -> str:
    """
    参数:
        image_path: 原图绝对路径
        cx, cy:     裁切中心点（图片坐标，像素）
        size:       裁切正方形边长（图片坐标，像素）
        out_dir:    输出文件夹
        no_resize:  True=原样保存, False=缩放到 1024×1024

    返回: 保存的文件路径

    边界处理:
        裁切区域超出图片时，超出部分填充黑色 (0,0,0)
    """
```

**处理流程**：
1. `Image.open()` 打开原图
2. 创建黑色画布 `size × size`
3. 计算原图上的有效区域（与画布的交集）
4. 将有效区域 `crop()` 后 `paste()` 到画布
5. 若 `no_resize=False`，`resize((1024, 1024), LANCZOS)`
6. `save()` 为 PNG，文件名冲突自动追加 `_1`, `_2`...

### 4.3 缩略图生成

```python
@app.route('/api/thumbnail')
def api_thumbnail():
    # 150px 宽等比缩放，全部转 RGB，JPEG 75% 质量
    # 在内存中完成，不落盘
    # 前端 <img loading="lazy"> 懒加载
```

### 4.4 文件夹对话框

通过 `subprocess.run()` 调用 tkinter 子进程，打开 OS 原生对话框。因为浏览器出于安全考虑不允许网页直接访问文件系统路径，子进程绕过此限制。

---

## 5. 前端设计

### 5.1 布局

```
┌──────────────────────────────────────────────────────────┐
│ Toolbar: [📁文件夹路径] [浏览] [📂输出路径] [浏览] [加载]  │
│          [选区═slider═] [模式 ▼] [目标px] [缩放 120]%    │
├─────────────┬────────────────────────────────────────────┤
│  侧边栏      │                                            │
│  图片列表    │              Canvas 预览区                   │
│  (260px)    │              (flex: 1)                      │
│ ┌─────────┐ │                                            │
│ │[thumb]  │ │     ┌ ─ ─ ─ ─ ─ ─ ─ ┐                      │
│ │ file1   │ │     │  □ 选区跟随鼠标  │                     │
│ ├─────────┤ │     └ ─ ─ ─ ─ ─ ─ ─ ┘                      │
│ │[thumb]  │ │     ┌ ─ ─ ─ ─ ─ ─ ─ ┐                      │
│ │ file2 ● │ │     │  图片 (pan/zoom) │                    │
│ ├─────────┤ │     └ ─ ─ ─ ─ ─ ─ ─ ┘                      │
│ │ ...     │ │                                            │
│ └─────────┘ │                                            │
├─────────────┴────────────────────────────────────────────┤
│ Status: 缩放: 150% | 选区: 1024×1024 px | 已保存: ...     │
└──────────────────────────────────────────────────────────┘
```

### 5.2 状态管理

所有状态存储在模块级 JavaScript 变量中：

```javascript
// 图片状态
let image = null;         // HTMLImageElement | null
let imgPath = '';         // 当前图片磁盘路径

// 视图变换
let offsetX = 0, offsetY = 0;  // 平移偏移（Canvas 像素）
let zoom = 1;                  // 缩放倍率（1.0 = 100%）

// 选区
let squareSize = 300;     // 缩放模式下屏幕像素大小
let cropMode = 'scale';   // 'scale' | 'raw'
let targetPixels = 1024;  // 原始模式下目标像素

// 交互
let mouseX = -999, mouseY = -999;
let mouseInCanvas = false;
let dragging = false;
```

### 5.3 渲染循环

```
requestAnimationFrame(render):
  1. resizeCanvas()           // 响应式画布尺寸
  2. 清空 + 背景填充
  3. 绘制棋盘格（透明区域指示）
  4. ctx.translate(ox, oy)
     ctx.scale(zoom, zoom)
     ctx.drawImage(image, 0, 0)   // 绘制图片
  5. ctx.restore()
  6. 绘制半透明遮罩（选区外）
  7. 绘制正方形选区边框（虚线 + 发光）
  8. 绘制十字准星 + 中心点
  9. 更新状态栏（缩放%、选区尺寸）
  10. 同步精确缩放输入框
```

---

## 6. Canvas 交互模型

### 6.1 坐标系统

```
屏幕坐标 (screenX, screenY)    ← 鼠标事件、Canvas 像素
    ↕  screenToImage / imageToScreen
图片坐标 (imgX, imgY)          ← 原始图片像素
```

**核心公式**：
```javascript
// 屏幕 → 图片
imgX = (screenX - offsetX) / zoom;
imgY = (screenY - offsetY) / zoom;

// 图片 → 屏幕
screenX = imgX * zoom + offsetX;
screenY = imgY * zoom + offsetY;
```

### 6.2 交互事件

| 操作 | DOM 事件 | 处理 |
|------|----------|------|
| **选区跟随** | `mousemove` | 更新 `mouseX/Y`，选区覆盖层跟随 |
| **平移** | `mousedown`(左键) + `mousemove` | 更新 `offsetX/Y`，拖拽图片 |
| **缩放** | `wheel` | `zoom *= 1.1` 或 `0.9`，以鼠标位置为锚点 |
| **裁剪** | `contextmenu`(右键) | 计算图片坐标 → `fetch('/api/crop')` |
| **精确缩放** | 输入框 `Enter` / `blur` | 以画布中心为锚点设置 `zoom` |
| **选区大小** | `input[range]` | 缩放模式下调整 `squareSize` |
| **适应窗口** | 键盘 `0` | `fitImage()` 自动计算最佳缩放 |
| **方向键平移** | `keydown`(Arrow) | `offset += 40px` |
| **键盘缩放** | `keydown`(+/-) | `zoom *= 1.1` 或 `/1.1` |

### 6.3 滚轮缩放（锚点算法）

```
以鼠标位置为中心缩放：
  oldZoom = zoom
  zoom *= factor
  imgX = (mouseX - offsetX) / oldZoom
  imgY = (mouseY - offsetY) / oldZoom
  offsetX = mouseX - imgX * zoom       ← 调整偏移保持鼠标下内容不变
  offsetY = mouseY - imgY * zoom
```

### 6.4 适应窗口

```javascript
function fitImage() {
    zoom = Math.min(canvasW / imgW, canvasH / imgH) * 0.85;  // 留 15% 边距
    offsetX = (canvasW - imgW * zoom) / 2;                    // 居中
    offsetY = (canvasH - imgH * zoom) / 2;
}
```

---

## 7. 裁剪模式

### 模式对比

| 特性 | 缩放裁剪 `scale` | 原始像素 `raw` |
|------|-----------------|----------------|
| 选区大小定义 | 滑块控制，**屏幕像素**（如 300px） | 输入框控制，**图片像素**（如 1024px） |
| 选区屏幕尺寸 | 固定不变（始终 300px 宽） | 随缩放变化（`targetPx × zoom`） |
| 选区覆盖图片范围 | 随缩放变化（放大时覆盖更小区域） | 固定不变（始终覆盖 `targetPx` 像素） |
| 输出尺寸 | **始终 1024×1024**（LANCZOS 缩放） | **原始像素**（不缩放） |
| 适用场景 | 输出统一尺寸，适合 SD 训练集 | 保留像素精度，避免二次处理 |

### 模式切换流程

```
用户点击下拉框:
  raw 模式:
    → 禁用 sizeSlider（视觉变灰）
    → 显示 targetSize 输入框
    → squareScreenSize = targetPixels × zoom（动态计算）
    → crop 请求附带 no_resize: true

  scale 模式:
    → 启用 sizeSlider
    → 隐藏 targetSize 输入框
    → squareScreenSize = slider.value（固定屏幕尺寸）
    → crop 请求附带 no_resize: false → 后端 resize 到 1024
```

---

## 8. API 参考

### `GET /`
返回主页面 HTML。

### `POST /api/list-images`
扫描文件夹，返回支持的图片文件列表。

**请求**：
```json
{ "folder": "C:\\Users\\...\\Pictures" }
```

**响应**：
```json
{
  "images": [
    { "name": "photo.png", "path": "C:\\...\\photo.png" },
    { "name": "img.jpg",   "path": "C:\\...\\img.jpg" }
  ]
}
```

支持的格式：`.jpg`, `.jpeg`, `.png`, `.webp`, `.bmp`, `.gif`

### `GET /api/image`
流式返回原始图片文件。

**参数**：`?path=<url-encoded-absolute-path>`

**响应**：`image/*` 二进制流 (via `send_file`)

### `GET /api/thumbnail`
生成并返回缩略图（150px 宽 JPEG）。

**参数**：`?path=<url-encoded-absolute-path>`

**响应**：`image/jpeg`，质量 75%，内存中生成，不落盘。

### `POST /api/crop`
裁切正方形区域并保存。

**请求**：
```json
{
  "image_path":    "C:\\...\\photo.png",
  "output_folder": "C:\\...\\output",
  "crop_x":        400,
  "crop_y":        300,
  "crop_size":     512,
  "no_resize":     false
}
```

| 字段 | 类型 | 说明 |
|------|------|------|
| `image_path` | string | 原图绝对路径 |
| `output_folder` | string | 输出目录（不存在则自动创建） |
| `crop_x` | int | 裁切中心 X（图片像素坐标） |
| `crop_y` | int | 裁切中心 Y（图片像素坐标） |
| `crop_size` | int | 裁切正方形边长（图片像素） |
| `no_resize` | bool | `false`→缩放到 1024×1024，`true`→原样保存 |

**响应**：
```json
{ "success": true, "saved_path": "C:\\...\\output\\photo_crop.png" }
```

边界超出时用黑色填充。文件名冲突自动追加 `_1`, `_2` 等序号。

### `POST /api/browse-folder`
打开操作系统原生文件夹选择对话框。

**响应**：
```json
{ "folder": "C:\\...\\selected\\path" }
```

未选择时返回 `{ "folder": null }`。

---

## 9. 扩展指南

### 添加 AI 模型 API

架构天然支持扩展——在 `app.py` 中新增路由，前端 `fetch` 调用即可：

```python
# 示例：添加图片超分辨率 API
@app.route('/api/upscale', methods=['POST'])
def api_upscale():
    data = request.get_json()
    # 调用模型...
    result_path = model.upscale(data['image_path'])
    return jsonify({'success': True, 'result_path': result_path})
```

前端调用：
```javascript
const resp = await fetch('/api/upscale', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ image_path: imgPath })
});
```

### 添加新的裁剪形状

修改 Canvas 渲染函数中的选区绘制逻辑，和后端 `do_crop` 中的裁切计算即可。

### 自定义输出尺寸

当前硬编码 1024×1024。改为可配置：
1. 前端添加目标尺寸输入框
2. 后端 `do_crop` 接受 `target_size` 参数
3. 默认值保持 1024
