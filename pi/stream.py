import glob
from http.server import BaseHTTPRequestHandler, HTTPServer
import cv2

devices = sorted(glob.glob("/dev/v4l/by-id/*-video-index0"))
source = devices[0] if devices else 0
print("使用摄像头设备:", source)

cap = cv2.VideoCapture(source, cv2.CAP_V4L2)
cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1920)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 1080)
cap.set(cv2.CAP_PROP_FPS, 30)

if not cap.isOpened():
    raise RuntimeError("无法打开摄像头，请检查 USB 连接")


class StreamHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/":
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=frame")
        self.end_headers()
        while True:
            ret, frame = cap.read()
            if not ret:
                break
            ok, jpg = cv2.imencode(".jpg", frame)
            if not ok:
                continue
            try:
                self.wfile.write(b"--frame\r\nContent-Type: image/jpeg\r\n\r\n")
                self.wfile.write(jpg.tobytes())
                self.wfile.write(b"\r\n")
            except (BrokenPipeError, ConnectionResetError):
                break


print("直播已启动，请在 Windows 浏览器打开: http://192.168.137.2:8000")
print("按 Ctrl + C 可停止")
try:
    HTTPServer(("0.0.0.0", 8000), StreamHandler).serve_forever()
except KeyboardInterrupt:
    print("\n已停止直播")
finally:
    cap.release()