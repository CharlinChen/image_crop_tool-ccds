# SD Image Tool

[![中文](https://img.shields.io/badge/中文-README-blue)](README_zh.md)

> Browser-based image crop tool for Stable Diffusion workflows.

Open a folder, preview images with pan & zoom, select square regions, and crop them to standard sizes — all in your browser. Built with Flask + Canvas, zero frontend dependencies.

![Screenshot](webui.png)

![](https://img.shields.io/badge/python-3.12+-blue)
![](https://img.shields.io/badge/license-MIT-green)

## Features

- **📁 Folder browsing** — Open any local folder, auto-detect JPG/PNG/WebP/BMP/GIF
- **🖼️ Thumbnail sidebar** — Lazy-loaded previews for fast scanning
- **🔍 Canvas preview** — Pan (left-drag), zoom (scroll wheel), keyboard shortcuts
- **🎯 Square selection** — Crosshair overlay follows cursor, right-click to crop
- **⚡ Two crop modes**:
  - *Scale mode* — Select any region, output always 1024×1024 (LANCZOS)
  - *Raw mode* — Lock selection to exact pixel dimensions (e.g. 1024×1024), no secondary processing
- **📏 Precise zoom** — Type exact percentage (e.g. `120` → 120%)
- **💾 Auto naming** — Output to any folder, auto-increment on conflicts

## Quick Start

```bash
# Clone & install
git clone https://github.com/CharlinChen/image_crop_tool-ccds.git
cd image_crop_tool-ccds
pip install .

# Run
python app.py
```

Open `http://localhost:8080` in your browser.

## Requirements

- Python 3.12+
- Flask ≥ 3.0
- Pillow ≥ 10.0

## Usage

| Action | How |
|--------|-----|
| Load folder | Paste path → Enter, or click **浏览** for native dialog |
| Select image | Click thumbnail in left sidebar |
| Pan | Left-click + drag on canvas |
| Zoom | Scroll wheel (centered on cursor) |
| Precise zoom | Type percentage in toolbar → Enter |
| Resize selection | Drag slider (scale mode) or set pixel target (raw mode) |
| Crop | Right-click on canvas |
| Fit to window | Press `0` |
| Keyboard pan | Arrow keys |
| Keyboard zoom | `+` / `-` |

## Project Structure

```
image_crop_tool-ccds/
├── app.py              # Flask backend (routes + image processing)
├── templates/
│   └── index.html      # Complete frontend (HTML/CSS/JS/Canvas)
├── pyproject.toml      # Project metadata & dependencies
├── README.md
├── README_zh.md
└── spec/
    └── design.md       # Detailed design document
```

## Architecture

```
Browser (Canvas) ←→ Flask API ←→ Pillow
     │                  │
     │  render + input   │  /api/list-images
     │  pan + zoom       │  /api/image
     │  select + crop    │  /api/thumbnail
     │                   │  /api/crop
     └───────────────────┘  /api/browse-folder
```

- **Frontend**: Single HTML file, Canvas 2D rendering, no build tools
- **Backend**: Flask routes, Pillow image processing
- **Communication**: REST API (fetch), streaming file responses

## API Endpoints

| Method | Route | Description |
|--------|-------|-------------|
| `GET` | `/` | Main page |
| `POST` | `/api/list-images` | Scan folder for images |
| `GET` | `/api/image` | Serve original image file |
| `GET` | `/api/thumbnail` | Generate 150px-wide thumbnail |
| `POST` | `/api/crop` | Crop square region & save |
| `POST` | `/api/browse-folder` | Open native folder dialog |

See [spec/design.md](spec/design.md) for full API reference and implementation details.

## Extending

The architecture is designed for easy extension — add AI model APIs without touching the frontend:

```python
@app.route('/api/upscale', methods=['POST'])
def api_upscale():
    data = request.get_json()
    result = your_model.upscale(data['image_path'])
    return jsonify({'success': True, 'result_path': result})
```

## License

MIT
