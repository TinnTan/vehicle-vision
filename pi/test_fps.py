import time
import cv2

cap = cv2.VideoCapture(0, cv2.CAP_V4L2)
cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1920)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 1080)
cap.set(cv2.CAP_PROP_FPS, 30)

fourcc_int = int(cap.get(cv2.CAP_PROP_FOURCC))
fourcc_str = "".join([chr((fourcc_int >> 8 * i) & 0xFF) for i in range(4)])
print("实际编码格式", fourcc_str)
print("声明分辨率", int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), "X", int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)))
print("声明帧率", cap.get(cv2.CAP_PROP_FPS))

for _ in range(10):
    cap.read()

total_frames = 100
ok_frames = 0
start = time.perf_counter()

for _ in range(total_frames):
    ret, frame = cap.read()
    if ret:
        ok_frames += 1

elapsed = time.perf_counter() - start
real_fps = ok_frames / elapsed
print(f"成功采集: {ok_frames}/{total_frames}帧")
print(f"总耗时: {elapsed:.2f} 秒")
print(f"实测帧率: {real_fps:.2f} FPS")
if ret:
    print("预热后左上角像素:", frame[0, 0])

cap.release()