import os
import csv
import json
import socket
import threading
import time
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import cv2
import numpy as np
from ultralytics import YOLO

PI_STREAM_URL = os.environ["PI_STREAM_URL"]
MODEL_PATH = os.getenv("YOLO_MODEL", "yolo26n.pt")
BASE_DIR = Path(__file__).resolve().parent
CAPTURES_DIR = BASE_DIR / "captures"
RECORDS_CSV = CAPTURES_DIR / "records.csv"
PORT = 5000


class MonitorState:
    def __init__(self):
        self.lock = threading.Lock()
        self.ai_enabled = True
        self.imgsz = 480
        self.preview_w = 960
        self.preview_h = 540
        self.jpeg_q = 75

        self.connected = False
        self.rx_fps = 0.0
        self.ai_ms = 0.0
        self.web_fps = 0.0
        self.frame_kb = 0.0
        self.mbps = 0.0
        self.last_vehicle = "等待画面..."

        self.raw_frame = None
        self.raw_seq = 0
        self.out_jpg = b""
        self.out_seq = 0
        self.records = []


state = MonitorState()


def load_existing_records():
    CAPTURES_DIR.mkdir(parents=True, exist_ok=True)
    loaded = {}
    if RECORDS_CSV.exists():
        with RECORDS_CSV.open("r", encoding="utf-8", newline="") as f:
            for row in csv.DictReader(f):
                loaded[row["file"]] = row

    for jpg in sorted(CAPTURES_DIR.glob("*.jpg"), reverse=True):
        if jpg.name in loaded:
            state.records.append(loaded[jpg.name])
        else:
            parts = jpg.stem.split("_")
            label = parts[-1] if len(parts) >= 3 else "vehicle"
            ts_text = f"{parts[0]} {parts[1]}" if len(parts) >= 2 else jpg.stem
            state.records.append(
                {
                    "time": ts_text,
                    "vehicle": label,
                    "conf": "-",
                    "file": jpg.name,
                }
            )
    state.records = state.records[:20]


def append_record(ts_text, vehicle, conf_val, filename):
    is_new = not RECORDS_CSV.exists()
    with RECORDS_CSV.open("a", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["time", "vehicle", "conf", "file"])
        if is_new:
            writer.writeheader()
        row = {
            "time": ts_text,
            "vehicle": vehicle,
            "conf": f"{conf_val:.2f}",
            "file": filename,
        }
        writer.writerow(row)
    with state.lock:
        state.records.insert(0, row)
        state.records = state.records[:20]


def make_placeholder_jpg(text):
    canvas = np.zeros((360, 640, 3), dtype=np.uint8)
    canvas[:] = (28, 32, 38)
    cv2.putText(canvas, text, (30, 175), cv2.FONT_HERSHEY_SIMPLEX, 0.75, (230, 230, 230), 2)
    cv2.putText(
        canvas,
        "Stream offline",
        (30, 215),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.55,
        (140, 190, 255),
        1,
    )
    ok, jpg = cv2.imencode(".jpg", canvas, [cv2.IMWRITE_JPEG_QUALITY, 75])
    return jpg.tobytes() if ok else b""


def capture_loop():
    """后台线程持续拉取树莓派视频流，只保留最新一帧，避免排队积压延迟。"""
    while True:
        cap = cv2.VideoCapture(PI_STREAM_URL)
        if not cap.isOpened():
            with state.lock:
                state.connected = False
                state.rx_fps = 0.0
                state.last_vehicle = "未连接树莓派流"
            cap.release()
            time.sleep(2.0)
            continue

        with state.lock:
            state.connected = True

        win_start = time.perf_counter()
        win_frames = 0
        while True:
            ret, frame = cap.read()
            if not ret:
                break
            frame = cv2.rotate(frame, cv2.ROTATE_180)
            win_frames += 1
            now = time.perf_counter()
            if now - win_start >= 1.0:
                fps = win_frames / (now - win_start)
                win_start = now
                win_frames = 0
                with state.lock:
                    state.rx_fps = round(fps, 2)

            with state.lock:
                state.raw_frame = frame
                state.raw_seq += 1

        cap.release()
        with state.lock:
            state.connected = False
            state.rx_fps = 0.0
        time.sleep(1.0)


def process_loop():
    """后台线程取最新帧做可选 AI 识别与 JPEG 压缩，供网页读取最新结果。"""
    model = YOLO(MODEL_PATH)
    last_seq = 0
    last_save = 0.0
    out_win_start = time.perf_counter()
    out_win_frames = 0
    bytes_sum = 0
    placeholder = make_placeholder_jpg("Waiting for Raspberry Pi Stream...")

    with state.lock:
        state.out_jpg = placeholder
        state.out_seq = 1

    while True:
        with state.lock:
            connected = state.connected
            seq = state.raw_seq
            frame = state.raw_frame
            ai_enabled = state.ai_enabled
            imgsz = state.imgsz
            pw, ph = state.preview_w, state.preview_h
            jq = state.jpeg_q

        if not connected or frame is None:
            with state.lock:
                state.out_jpg = placeholder
                state.web_fps = 0.0
                state.ai_ms = 0.0
                state.mbps = 0.0
            time.sleep(0.2)
            continue

        if seq == last_seq:
            time.sleep(0.005)
            continue
        last_seq = seq

        t0 = time.perf_counter()
        work_frame = frame
        vehicle_summary = "预览转码中（未开 AI）"

        if ai_enabled:
            results = model.predict(work_frame, classes=[2, 3, 5, 7], imgsz=imgsz, verbose=False)
            boxes = results[0].boxes
            if len(boxes) > 0:
                best = boxes[0]
                name = model.names[int(best.cls[0])]
                conf = float(best.conf[0])
                vehicle_summary = f"{name} ({conf:.2f})"
                now_ts = time.time()
                if conf >= 0.45 and now_ts - last_save >= 5.0:
                    dt_file = datetime.now().strftime("%y%m%d_%H%M%S")
                    dt_show = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    fname = f"{dt_file}_{name}.jpg"
                    cv2.imwrite(str(CAPTURES_DIR / fname), work_frame)
                    append_record(dt_show, name, conf, fname)
                    last_save = now_ts
            else:
                vehicle_summary = "画面中暂无车辆"
            work_frame = results[0].plot()

        if work_frame.shape[1] != pw or work_frame.shape[0] != ph:
            work_frame = cv2.resize(work_frame, (pw, ph))

        ok, jpg = cv2.imencode(".jpg", work_frame, [cv2.IMWRITE_JPEG_QUALITY, jq])
        proc_ms = (time.perf_counter() - t0) * 1000.0
        if not ok:
            continue

        jpg_bytes = jpg.tobytes()
        frame_kb = len(jpg_bytes) / 1024.0
        out_win_frames += 1
        bytes_sum += len(jpg_bytes)
        now = time.perf_counter()
        web_fps_val = None
        mbps_val = None
        if now - out_win_start >= 1.0:
            dt = now - out_win_start
            web_fps_val = round(out_win_frames / dt, 2)
            mbps_val = round((bytes_sum * 8.0) / (dt * 1_000_000.0), 2)
            out_win_start = now
            out_win_frames = 0
            bytes_sum = 0

        with state.lock:
            state.out_jpg = jpg_bytes
            state.out_seq += 1
            state.ai_ms = round(proc_ms, 1)
            state.frame_kb = round(frame_kb, 1)
            state.last_vehicle = vehicle_summary
            if web_fps_val is not None:
                state.web_fps = web_fps_val
                state.mbps = mbps_val


HTML_PAGE = """<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>汽车类型检测 · 轻量传输监控台</title>
<style>
  body { font-family: system-ui, -apple-system, sans-serif; background:#0f172a; color:#e2e8f0; margin:0; padding:16px; }
  .wrap { max-width: 980px; margin: 0 auto; }
  h1 { font-size: 20px; margin: 0 0 12px; }
  .card { background:#1e293b; border-radius:12px; padding:14px; margin-bottom:14px; border:1px solid #334155; }
  .video-box img { width:100%; border-radius:8px; background:#020617; display:block; }
  .controls { display:flex; flex-wrap:wrap; gap:8px; margin-top:10px; }
  button { background:#334155; color:#f8fafc; border:none; padding:8px 12px; border-radius:8px; cursor:pointer; font-size:13px; }
  button.active { background:#2563eb; }
  .grid { display:grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap:10px; }
  .metric { background:#0f172a; padding:10px 12px; border-radius:8px; }
  .metric .k { font-size:12px; color:#94a3b8; }
  .metric .v { font-size:20px; font-weight:700; margin-top:4px; color:#38bdf8; }
  .records { display:grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); gap:10px; }
  .rec { background:#0f172a; border-radius:8px; overflow:hidden; border:1px solid #334155; }
  .rec img { width:100%; height:120px; object-fit:cover; display:block; }
  .rec .meta { padding:8px 10px; font-size:12px; line-height:1.5; }
  .badge { display:inline-block; padding:2px 8px; border-radius:999px; font-size:12px; background:#0369a1; }
</style>
</head>
<body>
<div class="wrap">
  <h1>汽车类型检测 · 轻量传输监控台 <span id="status" class="badge">检测中</span></h1>

  <div class="card video-box">
    <img id="stream" src="/video" alt="实时画面">
    <div class="controls">
      <button onclick="setCfg('ai=0')" id="btn-raw">预览转码 (无 AI)</button>
      <button onclick="setCfg('ai=1&imgsz=320')" id="btn-320">AI imgsz=320</button>
      <button onclick="setCfg('ai=1&imgsz=480')" id="btn-480">AI imgsz=480</button>
      <button onclick="setCfg('ai=1&imgsz=640')" id="btn-640">AI imgsz=640</button>
      <button onclick="setCfg('preview=960x540')" id="btn-960">预览 960×540</button>
      <button onclick="setCfg('preview=640x360')" id="btn-640p">省流 640×360</button>
    </div>
  </div>

  <div class="card">
    <div class="grid">
      <div class="metric"><div class="k">电脑接收帧率</div><div class="v" id="rx_fps">-</div></div>
      <div class="metric"><div class="k">最近一帧处理与编码耗时</div><div class="v" id="ai_ms">-</div></div>
      <div class="metric"><div class="k">服务器生成帧率</div><div class="v" id="web_fps">-</div></div>
      <div class="metric"><div class="k">单帧体积 / JPEG 码率</div><div class="v" id="bw">-</div></div>
    </div>
    <p style="margin:10px 0 0; font-size:13px; color:#cbd5e1;">当前识别：<strong id="last_vehicle">-</strong></p>
  </div>

  <div class="card">
    <h2 style="font-size:15px; margin:0 0 10px;">最近抓拍记录（全局冷却 5 秒）</h2>
    <div class="records" id="records"></div>
  </div>
</div>

<script>
async function setCfg(q) {
  await fetch('/api/config?' + q);
  refreshStats();
}
async function refreshStats() {
  try {
    const r = await fetch('/api/stats');
    const d = await r.json();
    document.getElementById('status').textContent = d.connected ? '树莓派已连接' : '未连树莓派 (离线展示模式)';
    document.getElementById('rx_fps').textContent = d.rx_fps + ' FPS';
    document.getElementById('ai_ms').textContent = d.ai_ms + ' ms';
    document.getElementById('web_fps').textContent = d.web_fps + ' FPS';
    document.getElementById('bw').textContent = d.frame_kb + ' KiB / ' + d.mbps + ' Mbps';
    document.getElementById('last_vehicle').textContent = d.last_vehicle;

    ['btn-raw','btn-320','btn-480','btn-640'].forEach(id => document.getElementById(id).classList.remove('active'));
    if (!d.ai_enabled) document.getElementById('btn-raw').classList.add('active');
    else document.getElementById('btn-' + d.imgsz)?.classList.add('active');

    document.getElementById('btn-960').classList.toggle('active', d.preview === '960x540');
    document.getElementById('btn-640p').classList.toggle('active', d.preview === '640x360');

    const box = document.getElementById('records');
    box.innerHTML = d.records.slice(0, 8).map(x => `
      <div class="rec">
        <img src="/captures/${encodeURIComponent(x.file)}" loading="lazy">
        <div class="meta"><b>${x.vehicle}</b>（把握 ${x.conf}）<br>${x.time}</div>
      </div>
    `).join('');
  } catch (e) {}
}
refreshStats();
setInterval(refreshStats, 1000);
</script>
</body>
</html>
"""


class WebHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        return

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path

        if path == "/":
            body = HTML_PAGE.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        if path == "/api/stats":
            with state.lock:
                payload = {
                    "connected": state.connected,
                    "ai_enabled": state.ai_enabled,
                    "imgsz": state.imgsz,
                    "preview": f"{state.preview_w}x{state.preview_h}",
                    "rx_fps": state.rx_fps,
                    "ai_ms": state.ai_ms,
                    "web_fps": state.web_fps,
                    "frame_kb": state.frame_kb,
                    "mbps": state.mbps,
                    "last_vehicle": state.last_vehicle,
                    "records": list(state.records),
                }
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        if path == "/api/config":
            qs = parse_qs(parsed.query)
            with state.lock:
                if "ai" in qs:
                    state.ai_enabled = qs["ai"][0] == "1"
                if "imgsz" in qs and qs["imgsz"][0] in {"320", "480", "640"}:
                    state.imgsz = int(qs["imgsz"][0])
                if "preview" in qs:
                    if qs["preview"][0] == "640x360":
                        state.preview_w, state.preview_h = 640, 360
                    elif qs["preview"][0] == "960x540":
                        state.preview_w, state.preview_h = 960, 540
            body = b'{"ok":true}'
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(body)
            return

        if path.startswith("/captures/"):
            fname = Path(path).name
            target = CAPTURES_DIR / fname
            if not target.exists() or target.suffix.lower() != ".jpg":
                self.send_error(404)
                return
            data = target.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "image/jpeg")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return

        if path == "/video":
            self.send_response(200)
            self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=frame")
            self.end_headers()
            last_sent = -1
            while True:
                with state.lock:
                    seq = state.out_seq
                    jpg = state.out_jpg
                if seq == last_sent or not jpg:
                    time.sleep(0.01)
                    continue
                last_sent = seq
                try:
                    self.wfile.write(b"--frame\r\nContent-Type: image/jpeg\r\n\r\n")
                    self.wfile.write(jpg)
                    self.wfile.write(b"\r\n")
                except (BrokenPipeError, ConnectionResetError):
                    break
            return

        self.send_error(404)


def get_lan_ip():
    try:
        _, _, ips = socket.gethostbyname_ex(socket.gethostname())
        for ip in ips:
            if ip.startswith(("192.168.", "172.", "10.")) and ip != urlparse(PI_STREAM_URL).hostname:
                return ip
        for ip in ips:
            if not ip.startswith(("127.", "198.18.")):
                return ip
    except Exception:
        pass
    return "127.0.0.1"


if __name__ == "__main__":
    load_existing_records()
    threading.Thread(target=capture_loop, daemon=True).start()
    threading.Thread(target=process_loop, daemon=True).start()

    lan_ip = get_lan_ip()
    print(f"轻量监控网站已启动：")
    print(f"  电脑本地打开: http://127.0.0.1:{PORT}")
    print(f"  同一 Wi-Fi 下手机打开: http://{lan_ip}:{PORT}")
    print("按 Ctrl + C 停止")
    try:
        ThreadingHTTPServer(("0.0.0.0", PORT), WebHandler).serve_forever()
    except KeyboardInterrupt:
        print("\n已停止监控网站")
