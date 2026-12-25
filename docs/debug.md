# 调试笔记 · 先分清是哪里出了问题

[返回项目首页](../README.md) · [接线与运行](run.md) · [性能数据](measurements.md)

## 第一张照片全黑，第三张打不开

| 文件 | 当时看到的现象 | 我怎么查 |
|---|---|---|
| `first.jpg` | 约 41 KiB，能打开，一片黑 | 镜头挡板没打开。拍到黑画面，仍然可以生成正常的 JPEG |
| `second.jpg` | 约 59 KiB，能看到灯，周围很暗 | 打开挡板后有了画面。改变取景和预热帧数时要分开做，才能判断哪个因素起作用 |
| `third.jpg` | 0 字节，电脑打不开 | 在树莓派上查文件大小就已经是 0。复制到电脑也不会产生图像数据，写空的具体原因未确定 |
| `debug.jpg` | 约 89 KiB，可以打开 | 改正 `--set-fmt-video` 的拼写，重新抓取，检查文件后再复制 |

有一次重新登录后直接保存到 `images/`，命令提示无法写入。回头看 `pwd` 才发现当前目录已经变了。另一次我在树莓派终端执行了带 Windows 盘符的复制命令，工具把盘符当成远程主机。现在先看终端提示符，再看路径。

## 插了一只摄像头，怎么出现两个 video？

`v4l2-ctl --list-devices` 会把图像处理和视频解码设备也列出来。我先看 USB 摄像头分组，再用 `v4l2-ctl -d /dev/video0 -D` 查看 **Device Caps**，也对另一个节点做相同检查。

- 当时 `video0` 支持 Video Capture，能取画面。`video1` 是 Metadata Capture，提供附加数据。
- 重新插拔后设备号可能变化。推流脚本启动时找 `video-index0`。这只解决启动时找设备的问题，掉线后仍要检查连接和重新打开设备。
- 早期打开相机只拿到 640 × 480。我把 MJPG、宽、高、帧率放在第一次读帧之前设置，再读回确认。设置四字符格式用 `cv2.VideoWriter_fourcc(*"MJPG")`。

## 1080p 的 YUYV 为什么会卡住？

驱动列出的 5 FPS 说明它提供这个档位。我尝试采 50 帧时看到设置成功，但一直等不到画面，限时运行返回 124。相同摄像头改用 MJPG 后，1080p 连续采集正常。

按 YUYV 每像素 2 字节估算，1920 × 1080 × 2 × 5 = **20.736 MB/s**。USB 显示的 480 Mb/s 是链路标称速率。单看这两个数还无法确定卡在哪一步。日志出现过 USB 重置、断开和 `uvcvideo ... (-71)`，[Linux USB 错误说明](https://docs.kernel.org/driver-api/usb/error-codes.html)列出了线材、设备、固件和断连等可能性。没有足够证据把这次超时归因于其中一项。

### 摄像头会被调坏吗？

在驱动列出的范围内改帧率、曝光或切换 MJPG / YUYV，常见问题是画质变化、参数未生效或取不到帧。判断是否损坏前，先把摄像头恢复到已跑通的设置。

1. **保护镜头和传感器。** 不拿激光笔测试过曝，避开直射和反射激光，也不把镜头长时间对准太阳。电子快门控制电荷积累时间，无法挡住进入镜头的光。[激光风险说明](https://www.sony.com.hk/en/electronics/support/digital-cameras-lenses/articles/00205361) · [强光使用注意事项](https://helpguide.sony.net/ilc/2390/v1/en/print.pdf#page=16)
2. **检查供电和线材。** 摄像头用原 USB 线直接接板子，避免接头受力。不要自行给 USB 线额外接电。劣质有源集线器还可能向树莓派反向供电。[树莓派 USB 供电说明](https://www.raspberrypi.com/documentation/computers/raspberry-pi.html)
3. **逐项排查。** 先停掉占用摄像头的脚本，查插头、线材、设备节点，再单独跑 `pi/test_fps.py`。如仍异常，换一个完好的 USB 口或电脑对照。有明显破损、焦味或异常发烫时先断电，停止测试。[USB 摄像头排查参考](https://hub.sync.logitech.com/c925e/post/personal-collaboration-webcams-basic-troubleshooting-HRIEmorLaLycZcR)

## 只缓存 3 秒，为什么也可能用掉半个多 GB？

用仓库里的同一张 [1080p 样张](../assets/sample_1080p.jpg) 分别查看压缩文件和 OpenCV 解码后的像素数组。可在装有 OpenCV 的电脑上从仓库根目录重做。

```python
from pathlib import Path
import cv2

photo = Path("assets/sample_1080p.jpg")
frame = cv2.imread(str(photo), cv2.IMREAD_COLOR)
if frame is None:
    raise ValueError("样张解码失败")
print(photo.stat().st_size)
print(frame.shape, frame.dtype, frame.nbytes)
```

| 对象 | 一张 | 按相同大小估算 90 张 |
|---|---:|---:|
| 仓库里的 JPEG 文件 | 190,339 字节 | 约 16.3 MiB |
| 解码后的 BGR 像素数组 | 6,220,800 字节 | 约 533.9 MiB |

第二行按 1920 × 1080 × 3 计算。第一行只适用于这个样张，每张 JPEG 大小都会变。两行都没算额外的对象、队列和模型开销。

30 FPS 下 90 张约为 3 秒。当前推流脚本使用 `cap.read()` 得到 BGR，再编码成 JPEG。下一步想直接缓存相机发来的 JPEG，识别时选最新的一张解码。需要先验证能否直接取到压缩帧，再用时间戳确认缓存实际覆盖了多久。

## ROS 2 为什么有时收不到消息？

发布者每 2 秒发一次。我把持续等待的 `spin` 换成 `spin_once`，第一次最多等 1 秒，没收到就退出了。改成 3 秒后，收到一条就返回。等待上限和定时执行回调是两件事，结果还和订阅者启动的时机有关。

12 月 26 日在 WSL2 复测，先不开发布者，单次订阅超时退出。再开发布者，两个订阅者都收到第 2 条，单次订阅退出，持续订阅又收到第 3 条。

这次还遇到 `rcl_shutdown already called`。退出信号已经触发关闭，脚本又调用了一次 `shutdown()`。把清理放进 `finally`，改用 `rclpy.try_shutdown()` 后，发布者和持续订阅者都通过了中断退出测试。
