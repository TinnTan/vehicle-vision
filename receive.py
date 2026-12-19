import os
import cv2

# 把以前括号里的 0，换成树莓派的直播网址
cap = cv2.VideoCapture(os.environ["PI_STREAM_URL"])

while True:
    ret, frame = cap.read()
    if not ret:
        print("没接到画面，请检查树莓派是否启动了 stream.py")
        break

    # 1. 把倒立的画面转正（旋转 180 度）
    frame = cv2.rotate(frame, cv2.ROTATE_180)

    # 2. 缩小一半方便在电脑窗口看（原图 frame 依然是 1920x1080）
    show = cv2.resize(frame, (960, 540))

    # 3. 弹出窗口显示画面
    cv2.imshow("pi to windows", show)

    # 4. 刷新画面（等 1 毫秒）；按键盘上的 q 键退出
    if cv2.waitKey(1) == ord("x"):
        break

cap.release()
cv2.destroyAllWindows()
