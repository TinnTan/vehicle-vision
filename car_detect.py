import os
import cv2
import time
from datetime import datetime
from ultralytics import YOLO
cap = cv2.VideoCapture(os.environ["PI_STREAM_URL"])
model = YOLO(os.getenv("YOLO_MODEL", "yolo26n.pt"))
last_save = 0
while True:
    ret,frame = cap.read()
    if not ret:
        print("没接到画面，请检查树莓派是否启动stream.py")
        break
    frame = cv2.rotate(frame, cv2.ROTATE_180)
    results = model.predict(frame, classes=[2, 3, 5, 7], imgsz = 480, verbose=False)
    for box in results[0].boxes:
        name = model.names[int(box.cls[0])]
        conf = float(box.conf[0])
        print(f"发现车辆:{name}, 把握度:{conf: .2f}")
        if time.time() - last_save >=5:
            t = datetime.now().strftime("%y%m%d_%H%M%S")
            cv2.imwrite(f"{t}_{name}.jpg", frame)
            last_save = time.time()
    frame = results[0].plot()
    show = cv2.resize(frame, (960, 540))
    cv2.imshow("pi to windows", show)
    if cv2.waitKey(1) == ord("x"):
        break
cap.release()
cv2.destroyAllWindows()
