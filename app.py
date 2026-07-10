"""
SD Image Tool — 本地 Web 图片裁剪工具
Flask 后端：图片扫描、裁切、缩放
前端 Canvas：拖拽平移、滚轮缩放、正方形选区、右键裁剪
"""
import os
import sys
import io
import json
import subprocess
from pathlib import Path
from urllib.parse import unquote

from flask import Flask, render_template, request, jsonify, send_file
from PIL import Image

app = Flask(__name__)

SUPPORTED_EXT = {'.jpg', '.jpeg', '.png', '.webp', '.bmp', '.gif'}


# ── 工具函数 ────────────────────────────────────────

def scan_images(folder: str) -> list[dict]:
    """扫描文件夹，返回图片列表"""
    folder = Path(folder)
    if not folder.is_dir():
        return []
    result = []
    for f in sorted(folder.iterdir()):
        if f.suffix.lower() in SUPPORTED_EXT and f.is_file():
            result.append({'name': f.name, 'path': str(f)})
    return result


def do_crop(image_path: str, cx: float, cy: float,
            size: float, out_dir: str, no_resize: bool = False) -> str:
    """
    裁切正方形区域。如果 no_resize=True，原样保存（不缩放）；
    否则缩放到 1024×1024。
    超出边界的部分用黑色填充。
    """
    img = Image.open(image_path)
    if img.mode not in ('RGB', 'RGBA'):
        img = img.convert('RGB')

    size_int = int(size)
    half = size / 2
    left = int(cx - half)
    upper = int(cy - half)

    canvas = Image.new('RGB', (size_int, size_int), (0, 0, 0))

    src_left = max(0, left)
    src_upper = max(0, upper)
    src_right = min(img.width, left + size_int)
    src_lower = min(img.height, upper + size_int)

    if src_left < src_right and src_upper < src_lower:
        region = img.crop((src_left, src_upper, src_right, src_lower))
        canvas.paste(region, (src_left - left, src_upper - upper))

    # 缩放到 1024×1024（原始模式跳过缩放，保留像素精度）
    if no_resize:
        result = canvas
    else:
        result = canvas.resize((1024, 1024), Image.LANCZOS)

    base_name = Path(image_path).stem
    output_dir = Path(out_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    output_path = output_dir / f"{base_name}_crop.png"
    counter = 1
    while output_path.exists():
        output_path = output_dir / f"{base_name}_crop_{counter}.png"
        counter += 1

    result.save(output_path, 'PNG')
    return str(output_path)


# ── 路由 ────────────────────────────────────────────

@app.route('/')
def index():
    """主页面"""
    return render_template('index.html')


@app.route('/api/list-images', methods=['POST'])
def api_list_images():
    """扫描文件夹，返回图片列表"""
    data = request.get_json()
    folder = data.get('folder', '')
    images = scan_images(folder)
    return jsonify({'images': images})


@app.route('/api/image')
def api_image():
    """提供本地图片文件"""
    path = unquote(request.args.get('path', ''))
    if not os.path.isfile(path):
        return 'File not found', 404
    return send_file(path)


@app.route('/api/thumbnail')
def api_thumbnail():
    """生成并返回缩略图（150px 宽，内存中处理，不落盘）"""
    path = unquote(request.args.get('path', ''))
    if not os.path.isfile(path):
        return 'File not found', 404
    try:
        img = Image.open(path)
        img = img.convert('RGB')  # 统一转 RGB，避免 RGBA 无法存 JPEG
        ratio = 150 / img.width
        thumb = img.resize((150, int(img.height * ratio)), Image.LANCZOS)
        buf = io.BytesIO()
        thumb.save(buf, format='JPEG', quality=75)
        buf.seek(0)
        return send_file(buf, mimetype='image/jpeg')
    except Exception:
        return 'Error', 500


@app.route('/api/crop', methods=['POST'])
def api_crop():
    """裁切图片"""
    data = request.get_json()
    try:
        saved = do_crop(
            image_path=data['image_path'],
            cx=float(data['crop_x']),
            cy=float(data['crop_y']),
            size=float(data['crop_size']),
            out_dir=data['output_folder'],
            no_resize=data.get('no_resize', False),
        )
        return jsonify({'success': True, 'saved_path': saved})
    except Exception as exc:
        return jsonify({'success': False, 'error': str(exc)})


@app.route('/api/browse-folder', methods=['POST'])
def api_browse_folder():
    """通过 tkinter 子进程打开原生文件夹选择对话框"""
    code = '''
import tkinter.filedialog as fd
import tkinter as tk
root = tk.Tk()
root.withdraw()
root.attributes("-topmost", True)
try:
    folder = fd.askdirectory(title="选择文件夹")
    print(folder if folder else "", flush=True)
except Exception:
    print("", flush=True)
root.destroy()
'''
    try:
        result = subprocess.run(
            [sys.executable, '-c', code],
            capture_output=True, text=True, timeout=60,
        )
        folder = result.stdout.strip()
        return jsonify({'folder': folder if folder else None})
    except Exception as exc:
        return jsonify({'folder': None, 'error': str(exc)})


@app.route('/api/browse-output', methods=['POST'])
def api_browse_output():
    """通过 tkinter 子进程打开原生文件夹选择对话框（输出目录）"""
    return api_browse_folder()


# ── 启动 ────────────────────────────────────────────

if __name__ == '__main__':
    # 用 threading 模式避免 reloader 导致 tkinter 子进程问题
    app.run(host='127.0.0.1', port=8080, debug=False, threaded=True)
