import cv2
cap = cv2.VideoCapture(0,cv2.CAP_V4L2)
print(cap.isOpened())
cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1920)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 1080)
cap.set(cv2.CAP_PROP_FPS, 30)
ret, frame = cap.read()
print(ret)
if cap.isOpened():
    print("采集类型",cap.getBackendName())
if ret:
    print("照片形状",frame.shape)
    print("照片类型",type(frame))
    print("数据类型",frame.dtype)
    print("字节数量",frame.nbytes)
    print("左上角像素",frame[0,0])
cap.release()
