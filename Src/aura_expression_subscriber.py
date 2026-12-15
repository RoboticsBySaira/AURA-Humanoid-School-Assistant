#!/usr/bin/env python3

import rclpy
from rclpy.node import Node
from std_msgs.msg import String

from aura_wave_greet import set_expression

VALID_EXPRESSIONS = {
    "listening",
    "thinking",
    "speaking",
    "happy",
    "blinking",
}


class AuraExpressionSubscriber(Node):
    def __init__(self):
        super().__init__("aura_expression_subscriber")

        self.subscription = self.create_subscription(
            String,
            "/aura/expression",
            self.expression_callback,
            10
        )

        self.get_logger().info(
            "AURA expression subscriber ready. Waiting for commands."
        )

    def expression_callback(self, msg):
        expression = msg.data.strip().lower()

        if expression not in VALID_EXPRESSIONS:
            self.get_logger().warning(
                f"Unknown expression: {expression}"
            )
            return

        try:
            self.get_logger().info(
                f"Displaying expression: {expression}"
            )
            set_expression(expression)
        except Exception as error:
            self.get_logger().error(
                f"Expression update failed: {error}"
            )


def main(args=None):
    rclpy.init(args=args)
    node = AuraExpressionSubscriber()

    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
