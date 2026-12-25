# 从接线到手机预览

[返回项目首页](../README.md) · [性能数据](measurements.md) · [调试笔记](debug.md)

## 1. 桌面上怎么接

| 设备 | 我的接法 | 怎么确认 |
|---|---|---|
| Raspberry Pi 5 | 官方电源接 USB-C，64 GB TF 卡装 Raspberry Pi OS Lite 64 位 | 开机进入终端 |
| HDH Webcam USB | 摄像头自带 USB 线直接接树莓派的 USB-A 口，打开镜头挡板，固定线材 | `lsusb` 能看到 `145f:02ec` |
| Windows 电脑 | 网线直连树莓派，两端有线网卡配在同一网段 | 两台设备局域网互通，能通过 SSH 操作树莓派 |
| iPhone | 与电脑加入同一可互访的局域网，用 Safari 访问电脑 | 手机能看到网页上的实时画面 |

网线负责树莓派和电脑之间的通信，直连本身不提供互联网。电脑可以同时使用有线和 Wi-Fi。测试服务没有登录限制，只在可信局域网内运行，测试后按 Ctrl+C 停止。公开仓库没有附带实际设备地址、模型或抓拍记录。

## 2. 先测摄像头

以下命令从仓库根目录运行。树莓派使用系统 Python，需有 `v4l-utils` 和 `python3-opencv`。先查看设备，再运行脚本。

```bash
lsusb
v4l2-ctl --list-devices
v4l2-ctl -d /dev/video0 -D
v4l2-ctl -d /dev/video0 --list-formats-ext
python3 pi/camera.py
python3 pi/test_fps.py
python3 pi/save_photo.py
```

前三个采集脚本默认读设备 0。如果图像节点编号变了，先核对 [设备能力](debug.md)，再改脚本里的设备号。打开成功、读帧成功、输出形状为 `(1080, 1920, 3)` 是本次配置的检查点。保存脚本会在当前目录写入 `test.jpg`，重复运行会覆盖同名文件。

## 3. 让电脑看到画面

在树莓派运行下面这条命令并保持窗口打开。

```bash
python3 pi/stream.py
```

脚本优先取第一个匹配 `/dev/v4l/by-id/*-video-index0` 的设备。当前用单线程 HTTPServer，**同一时间只开一个直接读树莓派视频流的客户端**。电脑浏览器直接预览后要先关掉该页面，再启动接收脚本。

Windows 使用 Python 3.12。在项目根目录打开 PowerShell，首次使用可单独创建环境。若已有包含 OpenCV、NumPy 和 Ultralytics 的 Python 环境，可跳过安装，使用对应的解释器。

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install opencv-python numpy ultralytics
```

在同一个 PowerShell 窗口设置本次连接参数。把尖括号及里面的文字一起替换成实际值。识别与网页模式需要提前准备兼容的 YOLO26n 权重文件。

```powershell
$env:PI_STREAM_URL = "http://<树莓派有线地址>:8000"
$env:YOLO_MODEL = "<本地模型目录>\yolo26n.pt"
.\.venv\Scripts\python.exe receive.py
```

画面应已转正。按 `x` 退出，然后任选一种方式运行。

| 目的 | Windows 命令 | 结果 |
|---|---|---|
| 在电脑上看检测框 | `.\.venv\Scripts\python.exe car_detect.py` | 当前目录保存照片，按 `x` 退出 |
| 在手机上查看 | `.\.venv\Scripts\python.exe web_monitor.py` | 预览、切换参数、查看抓拍，按 Ctrl+C 退出 |

网页在电脑本机可用 `http://localhost:5000` 打开。手机用 `http://<电脑在手机所在局域网的地址>:5000`，双网卡时要核对终端给出的地址。确认画面随现场变化再开始读数。网页允许在相机离线时回看已有抓拍，新下载的仓库没有历史抓拍。即使只看历史，启动脚本也需要设置流地址并准备模型。

网页对第一个检测框检查置信度是否达到 0.45，抓拍之间至少间隔 5 秒。原始抓拍存到 `captures/`，时间、类别、分数和文件名写入 `captures/records.csv`。窗口版的冷却和保存逻辑独立。

## 4. 单独验证 ROS 2

不需要接摄像头。用 WSL2 的 Ubuntu 24.04 和 ROS 2 Jazzy，在仓库根目录打开三个终端，每个终端先运行 `source /opt/ros/jazzy/setup.bash`。

| 终端 | 命令 | 预期结果 |
|---|---|---|
| A | `python3 ros2_demo/car_pub.py` | 每 2 秒向 `/vehicle_event` 发布一条模拟字符串 |
| B | `python3 ros2_demo/car_sub.py` | 持续打印接收时间和消息 |
| C | `python3 ros2_demo/car_sub_once.py` | 最多等待 3 秒，处理一次回调或超时后退出 |

先单独运行 C 观察超时，再同时开 A、B，最后重开 C。对比两个窗口的车辆序号。停止 A、B 用 Ctrl+C。消息里的 0.92 是练习时写死的数值，和模型输出无关。接收时间取自订阅节点本地时钟，尚未写入数据库。
