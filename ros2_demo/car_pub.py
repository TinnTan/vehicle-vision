import time
import rclpy
from std_msgs.msg import String
rclpy.init()
node = rclpy.create_node("car_detector")
pub = node.create_publisher(String, "/vehicle_event", 10)
count = 0
try:
    while rclpy.ok():
        count += 1
        msg = String()
        msg.data = (f"第{count}辆车,准确度: 0.92")
        pub.publish(msg)
        print("已发送-> ", msg.data)
        time.sleep(2)
except KeyboardInterrupt:
    pass
node.destroy_node()
rclpy.shutdown()

