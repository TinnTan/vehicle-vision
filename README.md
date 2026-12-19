# 汽车类型检测系统（阶段学习记录）

> 本仓库记录了从零开始、边学边做**汽车类型检测系统**的阶段学习成果与工程实测数据：目前已完成 **树莓派 5 采集推流 → Windows AI 认车与定时抓拍 → 轻量监控网页与多模式传输效率实测 → ROS 2 话题发布/订阅通信验证**。

---

## 1. 系统架构（当前阶段）

```text
USB 摄像头 (HDH Webcam USB, 145f:02ec)
   │  V4L2 接口 / MJPG 1920×1080 @ 30 FPS
   ▼
树莓派 5 (pi/stream.py)
   │  HTTP MJPEG 实时流 (端口 8000)
   ▼
Windows 电脑
   ├─ car_detect.py      ──► 旋转纠偏 + YOLO26n 认车 + 5 秒冷却时间戳抓拍（当前目录）
   ├─ web_monitor.py     ──► 最新帧防积压缓冲 + 轻量监控网页 (:5000，电脑/手机同 Wi-Fi 可看)
   └─ ros2_demo/ (WSL2)  ──► ROS 2 Jazzy /vehicle_event 话题发布与记账订阅验证
```

---

## 2. 实测硬件与性能参数台账

### 2.1 采集端（树莓派 5 + USB 摄像头）

| 项目 | 实测参数 / 配置 | 说明 |
|---|---|---|
| 主板与系统 | Raspberry Pi 5 / Raspberry Pi OS Lite (Debian 13) | 无桌面精简系统，SSH 远程开发 |
| 运行环境 | Python 3.13.5 + OpenCV 4.10.0 | 视频采集后端：`V4L2` |
| 摄像头型号 | `HDH Webcam USB`（VID:PID `145f:02ec`） | 通过 `/dev/v4l/by-id/*-video-index0` 固定绑定 |
| 编码格式 | `MJPG`（Motion-JPEG） | 同分辨率下 `YUYV` 仅支持 `5 FPS`，`MJPG` 可达 `30 FPS` |
| 分辨率与格式 | `1920 × 1080`，`uint8`，3 通道 BGR | 单帧未压缩内存占用 `6,220,800` 字节（约 `5.93 MiB`） |
| 树莓派本地采集实测 | `100 / 100` 帧耗时 `3.34 s` → **`29.98 FPS`** | 声明帧率 `30.0 FPS`，跑满标称帧率（见 `pi/test_fps.py`） |

### 2.2 传输与接收端（树莓派 → Windows PC）

| 项目 | 实测参数 / 配置 | 说明 |
|---|---|---|
| 推流协议 | HTTP `multipart/x-mixed-replace`（MJPEG） | 端口 `8000`，Windows 浏览器与 OpenCV 均可直接接入 |
| Windows 接收环境 | Python 3.12 + OpenCV 4.13.0 / 5.1.0（FFmpeg + WIN32UI） | 接收脚本：`receive.py` |
| Windows 接收实测 | `60 / 60` 帧 → **`29.93 FPS`**，`(1080, 1920, 3)` | 局域网有线/直连几乎零丢帧 |
| 画面姿态校正 | `cv2.rotate(frame, cv2.ROTATE_180)` | 模组倒置安装，软件侧旋转 180° 校正 |

### 2.3 单机 AI 识别与延迟调优实测（`car_detect.py`）

- **推理环境**：Python 3.12 + PyTorch `2.15.0+cpu` + Ultralytics `8.4.216` + `yolo26n.pt`

- **筛选类别**：仅保留车辆目标 `classes=[2, 3, 5, 7]`（`2: car`, `3: motorcycle`, `5: bus`, `7: truck`）
- **端到端单循环（旋转 + YOLO 推理 + 画框 + 缩放）基准对比**：

| `imgsz` 参数 | 单帧平均耗时 | 等效处理帧率 | 实际现象与结论 |
|---|---:|---:|---|
| `640`（默认） | `36.8 ms` | `27.2 FPS` | 略慢于 `30 FPS` 推流速度，单线程直读会导致缓冲区帧积压延迟 |
| `320` | `23.8 ms` | `42.0 FPS` | 反超 `30 FPS`，积压延迟消除；但目标拉远后像素过小易漏检 |
| `480`（当前 `car_detect.py`） | `17.8 ms` | `56.3 FPS` | 兼顾低延迟与远距离识别，已通过屏幕实测验证 |

### 2.4 轻量监控网站多模式端到端传输效率实测（`web_monitor.py`）

`web_monitor.py` 采用**“后台抓取最新帧 + 独立处理线程 + ThreadingHTTPServer”**架构（丢弃来不及处理的旧帧，只保留最新一帧，避免队列积压延迟），并可在网页上实时切换 6 种模式。以下为连接树莓派 `1080p @ 30 FPS` 实时流时的实测数据（网页端 JPEG 压缩质量 `75`）：

| 测试模式 | 树莓派接入帧率 (`rx_fps`) | 处理+编码耗时 (`ai_ms`) | 网页实际输出帧率 (`web_fps`) | 单帧体积 (`KB`) | 网页传输带宽 (`Mbps`) |
|---|---:|---:|---:|---:|---:|
| 原画转发 (无 AI) · `960×540` | `30.06 FPS` | `2.3 ms` | `29.93 FPS` | `61.9 KB` | `15.18 Mbps` |
| 原画转发 (无 AI) · `640×360` | `29.98 FPS` | `1.0 ms` | `29.88 FPS` | `36.4 KB` | `8.92 Mbps` |
| AI `imgsz=320` · `960×540` | `30.13 FPS` | `17.1 ms` | `30.19 FPS` | `61.3 KB` | `15.20 Mbps` |
| AI `imgsz=480` · `960×540` | `29.96 FPS` | `33.4 ms` | `29.83 FPS` | `61.4 KB` | `15.01 Mbps` |
| AI `imgsz=640` · `960×540` | `29.93 FPS` | `42.4 ms` | `25.77 FPS` | `61.4 KB` | `12.96 Mbps` |
| AI `imgsz=480` · `640×360`（省流） | `29.91 FPS` | `26.3 ms` | `29.96 FPS` | `36.5 KB` | `8.95 Mbps` |

**实测结论**：
1. **零积压抗卡顿有效**：即使在 `AI imgsz=640`（`42.4 ms/帧`）重负载下，树莓派接入依然稳定在 `29.93 FPS`，网页输出自动降到 `25.77 FPS`，通过丢弃过期帧避免画面延迟越积越大。
2. **手机端省流效果明显**：保持高精度 `AI imgsz=480` 不变，仅把网页预览改为 `640×360`，单帧体积从 `61.4 KB` 降至 `36.5 KB`，带宽从 `15.01 Mbps` 降至 `8.95 Mbps`（节省约 **40%**），输出帧率稳定跑满 **`29.96 FPS`**。

---

## 3. 目录与学习步骤清单

| 文件 / 目录 | 运行端 | 学习重点与作用 |
|---|---|---|
| [pi/camera.py](pi/camera.py) | 树莓派 | 第 1 课：打开 V4L2 摄像头，设置 `MJPG` 与 `1920×1080`，读取单帧形状与数据类型 |
| [pi/test_fps.py](pi/test_fps.py) | 树莓派 | 第 2 课：回读 `FOURCC` 与声明帧率，预热 10 帧后连采 100 帧测算真实 `FPS` |
| [pi/save_photo.py](pi/save_photo.py) | 树莓派 | 第 3 课：`cv2.imwrite()` 保存实拍样张（样张见 [assets/sample_1080p.jpg](assets/sample_1080p.jpg)） |
| [pi/stream.py](pi/stream.py) | 树莓派 | 第 4 课：自动查找 `/dev/v4l/by-id/*-video-index0`，`cv2.imencode()` 推流到 HTTP 8000 端口 |
| [receive.py](receive.py) | Windows | 第 5 课：`VideoCapture(url)` 接网络流，旋转 180° 并 `cv2.imshow()` 弹窗显示 |
| [car_detect.py](car_detect.py) | Windows | 第 6 课：接入 `YOLO26n` 实时框选并读取车型/把握度，`imgsz=480` 优化及 5 秒冷却自动抓拍 |
| [ros2_demo/car_pub.py](ros2_demo/car_pub.py) | WSL2 (ROS 2) | 第 7 课（上）：`rclpy` 节点 `car_detector` 向 `/vehicle_event` 发布车辆事件 |
| [ros2_demo/car_sub.py](ros2_demo/car_sub.py) | WSL2 (ROS 2) | 第 7 课（下）：`rclpy` 订阅节点 `car_logger` 回调接收事件并记录时间戳 |
| [web_monitor.py](web_monitor.py) | Windows | 轻量监控网站：实时视频预览、模式切换、传输效率仪表盘、抓拍记录画廊（`captures/`） |
| `captures/` | 本地抓拍 | 网页抓拍目录，照片保留在本地 |

---

## 4. 快速启动演示（含离线展示支持）

各端从仓库根目录运行。将 `<树莓派IP>` 替换成实际地址，接收程序也读取 `PI_STREAM_URL`。可用 `YOLO_MODEL` 指定本地模型路径。网页仅在可信局域网内使用。ROS 2 示例使用模拟消息，尚未接入实时检测。

1. **树莓派推流**（若未带树莓派，也可跳过此步，网页会自动进入离线展示模式展示历史抓拍）：
   ```bash
   python3 pi/stream.py
   ```
2. **启动轻量监控网站**（Windows 终端）：
   ```powershell
   $env:PI_STREAM_URL = "http://<树莓派IP>:8000"
   python web_monitor.py
   ```
   然后浏览器打开 `http://127.0.0.1:5000`（同 Wi-Fi 手机打开终端输出的局域网地址）即可切换 6 种传输/识别模式并查看抓拍记录。
3. **ROS 2 话题通信演示**（WSL `Ubuntu-24.04` 开两个终端）：
   ```bash
   source /opt/ros/jazzy/setup.bash
   cd ros2_demo
   python3 car_pub.py   # 终端 1
   python3 car_sub.py   # 终端 2
   ```

---

## 5. 调试与踩坑记录（学习笔记）

1. **`cv2.VideoWriter(*"MJPG")` 误用**：`VideoWriter` 是写视频文件的类，生成四字符编码（FourCC）应使用 `cv2.VideoWriter_fourcc(*"MJPG")`。
2. **`cap.read()` 放在 `cap.set()` 之前**：V4L2 开始采集后再改分辨率/编码容易被忽略，导致停留在 `640×480`；必须按 `FOURCC → 宽 → 高 → FPS` 顺序设置后再读流。
3. **USB 摄像头瞬断导致设备号漂移**：实验中出现过内核日志 `uvcvideo: Non-zero status (-71)`，摄像头从 `/dev/video0` 重连成 `/dev/video1`；改用 `/dev/v4l/by-id/*-video-index0` 自动绑定后解决，移动摄像头时也需注意避免拉扯 USB 线。
4. **画面越看延迟越大的原因与解决**：单线程直读时，一旦消费慢于推流（`27.2 FPS < 30 FPS`）就会造成缓冲区积压；在 `web_monitor.py` 中改用“独立抓流线程覆盖最新一帧”后，即使开启较重的 `imgsz=640` 也不会越看越卡。
5. **Windows 记事本保存 `.py.txt` 与其他初学细节**：记录并排查了 Windows 记事本自动追加 `.txt`、相对路径保存位置随终端 `cd` 目录变化、`std_msgs.msg` / `datetime` 拼写、`%Y%m%d` 大小写（`%D` 带斜杠不可做文件名）、`try:` 冒号与缩进对齐等问题。
6. **阶段抓拍与样张实测**：

   ![1080p 实拍样张（未软件旋转前）](assets/sample_1080p.jpg)

---

## 6. 下一阶段学习计划

1. 深入学习并拆解 [web_monitor.py](web_monitor.py) 的“最新帧防积压”与网页接口原理；
2. 将 `car_detect.py` 从 `model.predict` 升级为 `model.track`，按车辆 ID 避免冷却期漏拍；
3. 接入车牌识别（OCR）与车辆进出场时间记录，并用 ROS 2 话题串起“识别 → 记账 → 网页展示”。
