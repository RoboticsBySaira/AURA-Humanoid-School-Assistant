#!/usr/bin/env python3

import time
import rclpy
from rclpy.node import Node
from std_msgs.msg import String


VALID_EXPRESSIONS = [
    "listening",
    "thinking",
    "speaking",
    "happy",
    "blinking",
]


class AuraExpressionPublisher(Node):
    def __init__(self):
        super().__init__("aura_expression_publisher")

        self.publisher = self.create_publisher(
            String,
            "/aura/expression",
            10
        )

        self.get_logger().info("AURA expression publisher started.")


def main(args=None):
    rclpy.init(args=args)
    node = AuraExpressionPublisher()

    try:
        print("Waiting for AURA expression subscriber...")

        while rclpy.ok() and node.publisher.get_subscription_count() == 0:
            rclpy.spin_once(node, timeout_sec=0.2)
            time.sleep(0.2)

        print("\nAURA is ready!")
        print("Available expressions:", ", ".join(VALID_EXPRESSIONS))
        print("Type 'exit' to stop.\n")

        while rclpy.ok():
            expression = input("Enter expression: ").strip().lower()

            if expression == "exit":
                break

            if expression not in VALID_EXPRESSIONS:
                print("Invalid expression. Please try again.")
                continue

            msg = String()
            msg.data = expression
            node.publisher.publish(msg)

            print(f"Sent to AURA: {expression}")

    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
