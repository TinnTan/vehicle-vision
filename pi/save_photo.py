import cv2
cap = cv2.VideoCapture(0, cv2.CAP_V4L2)
cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1920)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 1080)
cap.set(cv2.CAP_PROP_FPS, 30)
for _ in range(10):
    cap.read()
ret,frame = cap.read()
if ret:
    cv2.imwrite("test.jpg", frame)
    print("拍照成功，照片尺寸:", frame.shape)
else:
    print("拍照失败，请重试")
cap.release()
