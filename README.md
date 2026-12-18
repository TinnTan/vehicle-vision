# 孵化场车辆识别系统（阶段学习记录）

> 本仓库记录了从零开始、边学边做**孵化场车辆识别系统**的第一阶段学习成果与工程实测数据：目前已完成 **USB 摄像头 → 树莓派 5 采集与推流 → Windows 电脑接收与纠偏 → YOLO 车辆实时识别与延迟调优** 整条基础链路。

---

## 1. 系统架构（当前阶段）

```text
USB 摄像头 (HDH Webcam USB, 145f:02ec)
   │  V4L2 接口 / MJPG 1920×1080 @ 30 FPS
   ▼
树莓派 5 (pi/stream.py)
   │  HTTP MJPEG 实时流 (端口 8000)
   ▼
Windows 电脑 (receive.py / car_detect.py)
   ├─ cv2.rotate(..., 180°) 画面转正
   ├─ YOLO26n 目标检测 (car / motorcycle / bus / truck)
   └─ OpenCV 弹窗实时展示识别框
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

### 2.3 AI 识别与延迟调优实测（Windows PC）

- **推理环境**：Python 3.12 + PyTorch `2.15.0+cpu` + Ultralytics `8.4.216` + `yolo26n.pt`
- **硬件备注**：本机配备 `NVIDIA GeForce RTX 5060 Laptop GPU`（`8151 MiB` 显存）；本阶段先复用现成 CPU 版 PyTorch 完成链路验证
- **筛选类别**：仅保留车辆目标 `classes=[2, 3, 5, 7]`（`2: car`, `3: motorcycle`, `5: bus`, `7: truck`）
- **端到端全流程（旋转 + YOLO 推理 + 画框 + 缩放）实测对比**：

| `imgsz` 参数 | 单帧平均耗时 | 等效处理帧率 | 实际现象与结论 |
|---|---:|---:|---|
| `640`（默认） | `36.8 ms` | `27.2 FPS` | 略慢于 `30 FPS` 推流速度，导致缓冲区帧积压、延迟明显增加 |
| `320`（当前 `car_detect.py`） | `23.8 ms` | `42.0 FPS` | 反超 `30 FPS`，积压延迟消除；但目标拉远后像素过小易漏检 |
| `480`（基准测得折中档） | `17.8 ms` | `56.3 FPS` | 基准测速快于 `30 FPS` 且保留更多细节，待下一轮实际远距复测 |

---

## 3. 目录与学习步骤清单

| 文件 | 运行端 | 学习重点与作用 |
|---|---|---|
| [pi/camera.py](pi/camera.py) | 树莓派 | 第 1 课：打开 V4L2 摄像头，设置 `MJPG` 与 `1920×1080`，读取单帧形状与数据类型 |
| [pi/test_fps.py](pi/test_fps.py) | 树莓派 | 第 2 课：回读 `FOURCC` 与声明帧率，预热 10 帧后连采 100 帧测算真实 `FPS` |
| [pi/save_photo.py](pi/save_photo.py) | 树莓派 | 第 3 课：`cv2.imwrite()` 保存实拍样张（样张见 [assets/sample_1080p.jpg](assets/sample_1080p.jpg)） |
| [pi/stream.py](pi/stream.py) | 树莓派 | 第 4 课：自动查找 `/dev/v4l/by-id/*-video-index0`，`cv2.imencode()` 推流到 HTTP 8000 端口 |
| [receive.py](receive.py) | Windows | 第 5 课：`VideoCapture(url)` 接网络流，旋转 180° 并 `cv2.imshow()` 弹窗显示 |
| [car_detect.py](car_detect.py) | Windows | 第 6 课：接入 `YOLO26n` 实时框选车辆，实践 `imgsz` 对延迟与检测距离的影响 |

---

## 4. 调试与踩坑记录（学习笔记）

1. **`cv2.VideoWriter(*"MJPG")` 误用**：`VideoWriter` 是写视频文件的类，生成四字符编码（FourCC）应使用 `cv2.VideoWriter_fourcc(*"MJPG")`。
2. **`cap.read()` 放在 `cap.set()` 之前**：V4L2 开始采集后再改分辨率/编码容易被忽略，导致画面停留在默认 `640×480`；必须按 `FOURCC → 宽 → 高 → FPS` 顺序设置后再读流。
3. **USB 摄像头瞬断导致设备号漂移**：实验中出现一次内核报错 `uvcvideo: Non-zero status (-71)`，摄像头从 `/dev/video0` 重连成 `/dev/video1`；改用 `glob("/dev/v4l/by-id/*-video-index0")` 按硬件名称定位后彻底解决。
4. **画面越看延迟越大的原因**：当发送端（`30 FPS`）快于处理端（默认 `imgsz=640` 约 `27.2 FPS`）时，未及时读取的帧会在接收缓冲区排队；调小 `imgsz` 让处理速度反超 `30 FPS` 即可消除排队延迟。
5. **编码与语法排错练习**：先后排查了 `cv2.CAP.PROP_FRAME_HEIGHT` 多写点、`time.per_counter` 少字母、`ok_frame`/`ok_frames` 命名不一致、`ultralytice` 拼写错误、`while True:` 内部漏缩进、`cap.destroyAllWindows()` 归属错误等典型 Python 初学问题。
6. **样张验证（未转正前）**：

   ![1080p 实拍样张（摄像头倒置安装状态）](assets/sample_1080p.jpg)

---

## 5. 下一阶段学习计划

1. 在 `car_detect.py` 中实测 `imgsz=480`（及必要时切换 RTX 5060 GPU 加速）的远距离认车效果；
2. 接入车牌识别（OCR）与车辆进出场时间记录；
3. 将采集、识别、记录拆分为 **ROS 2** 独立节点进行通信联调；
4. 增加面向手机端（iPhone Safari / 华为手机）的网页查看界面。
