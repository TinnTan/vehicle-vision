import cv2
from ultralytics import YOLO
cap = cv2.VideoCapture("http://192.168.137.2:8000")
model = YOLO(r"D:\CodexProjects\YOLO-Learning\assets\yolo26n.pt")
while True:
    ret,frame = cap.read()
    if not ret:
        print("没接到画面，请检查树莓派是否启动stream.py")
        break
    frame = cv2.rotate(frame, cv2.ROTATE_180)
    results = model.predict(frame, classes=[2, 3, 5, 7], imgsz = 320, verbose=False)
    frame = results[0].plot()
    show = cv2.resize(frame, (960, 540))
    cv2.imshow("pi to windows", show)
    if cv2.waitKey(1) == ord("x"):
        break
cap.release()
cv2.destroyAllWindows()
