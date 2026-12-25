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
    rclpy.spin(node)
except (KeyboardInterrupt, ExternalShutdownException):
    pass
finally:
    node.destroy_node()
    rclpy.try_shutdown()
