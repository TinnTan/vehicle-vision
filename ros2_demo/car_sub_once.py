import rclpy
from rclpy.executors import ExternalShutdownException
from std_msgs.msg import String
from datetime import datetime


def on_car(msg):
    now = datetime.now().strftime("%H:%M:%S")
    print(f"[{now}] 记账本收到 -> {msg.data}")


rclpy.init()
node = rclpy.create_node("car_logger")
node.create_subscription(String, "/vehicle_event", on_car, 10)

print("记账本已启动，正在等待车辆消息...")
try:
    rclpy.spin_once(node, timeout_sec=3.0)
    print("spin_once 已结束，程序退出")
except (KeyboardInterrupt, ExternalShutdownException):
    pass
finally:
    node.destroy_node()
    rclpy.try_shutdown()
