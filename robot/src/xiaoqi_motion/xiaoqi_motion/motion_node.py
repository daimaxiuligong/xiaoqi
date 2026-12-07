# -*- coding: utf-8 -*-
"""运动节点。长动作与 cancel/stop 并发，所以用多线程执行器。"""

from __future__ import annotations

import threading

import rclpy
from rclpy.action import ActionServer, CancelResponse, GoalResponse
from rclpy.callback_groups import ReentrantCallbackGroup
from rclpy.executors import MultiThreadedExecutor
from rclpy.node import Node
from std_msgs.msg import String
from std_srvs.srv import Trigger

from xiaoqi_msgs.action import PerformMotion
from xiaoqi_msgs.srv import GetMotionStatus
from xiaoqi_motion.body import XiaoqiBody
from xiaoqi_motion.servo_backend import create_backend


class MotionNode(Node):
    def __init__(self) -> None:
        super().__init__("motion_node")

        self.declare_parameter("backend", "stub")  # stub | onboard
        self.declare_parameter("has_hands", False)  # 默认不接手；板载 PWM 只接 4 路腿脚
        self.declare_parameter("trims", [0, 0, 0, 0, 0, 0])
        # Zero 3W 默认 4 路：Pin7/32/36/33 → 叠加后常见 pwmchip0..3 的 channel0
        self.declare_parameter("pwm_chips", [0, 1, 2, 3])
        self.declare_parameter("pwm_channels", [0, 0, 0, 0])
        self.declare_parameter("pwm_paths", [""])  # 非空字符串列表时可直接指定 sysfs 路径
        self.declare_parameter("pwm_period_ns", 20_000_000)

        backend_name = self.get_parameter("backend").get_parameter_value().string_value
        has_hands = self.get_parameter("has_hands").get_parameter_value().bool_value
        trims = list(self.get_parameter("trims").get_parameter_value().integer_array_value)
        pwm_chips = list(self.get_parameter("pwm_chips").get_parameter_value().integer_array_value)
        pwm_channels = list(self.get_parameter("pwm_channels").get_parameter_value().integer_array_value)
        pwm_paths = [
            p
            for p in self.get_parameter("pwm_paths").get_parameter_value().string_array_value
            if p
        ]
        period_ns = self.get_parameter("pwm_period_ns").get_parameter_value().integer_value

        kwargs = {}
        if backend_name.lower() in ("onboard", "sysfs", "hwpwm", "pwm"):
            kwargs = {
                "chips": pwm_chips or [0, 1, 2, 3],
                "channels": pwm_channels or [0, 0, 0, 0],
                "period_ns": period_ns,
            }
            if pwm_paths:
                kwargs["paths"] = pwm_paths
        backend = create_backend(backend_name, logger=self.get_logger(), **kwargs)
        self._body = XiaoqiBody(backend, has_hands=has_hands)
        if trims:
            self._body.set_trims(trims)

        self._busy = False
        self._current = ""
        self._lock = threading.Lock()
        self._cb = ReentrantCallbackGroup()

        self._status_pub = self.create_publisher(String, "/xiaoqi/motion_status", 10)

        self._action = ActionServer(
            self,
            PerformMotion,
            "/xiaoqi/perform_motion",
            execute_callback=self._execute,
            goal_callback=self._goal_cb,
            cancel_callback=self._cancel_cb,
            callback_group=self._cb,
        )
        self.create_service(Trigger, "/xiaoqi/stop_motion", self._stop_cb, callback_group=self._cb)
        self.create_service(
            GetMotionStatus,
            "/xiaoqi/get_motion_status",
            self._status_cb,
            callback_group=self._cb,
        )
        self._publish_status("idle")
        self.get_logger().info(f"motion_node 就绪 backend={backend_name} has_hands={has_hands}")

    def _publish_status(self, text: str) -> None:
        msg = String()
        msg.data = text
        self._status_pub.publish(msg)

    def _goal_cb(self, _goal_request) -> GoalResponse:
        # 策略：一律接受；若已有动作，在 execute 里抢占
        return GoalResponse.ACCEPT

    def _cancel_cb(self, _goal_handle) -> CancelResponse:
        # 客户端或新 goal 取消时：通知身体模型尽快退出循环
        self._body.request_cancel()
        return CancelResponse.ACCEPT

    def _status_cb(self, _req, res):
        with self._lock:
            res.busy = self._busy
            res.current_action = self._current
            res.has_hands = self._body.has_hands
        return res

    def _stop_cb(self, _req, res):
        self._body.request_cancel()
        try:
            self._body.clear_cancel()
            self._body.home(hands_down=True)
            with self._lock:
                self._busy = False
                self._current = ""
            self._publish_status("idle")
            res.success = True
            res.message = "已停止并复位"
        except Exception as exc:  # noqa: BLE001
            res.success = False
            res.message = str(exc)
        return res

    def _execute(self, goal_handle):
        goal = goal_handle.request
        feedback = PerformMotion.Feedback()
        result = PerformMotion.Result()

        # 若上一个动作还在跑，先请求取消（抢占）
        with self._lock:
            if self._busy:
                self._body.request_cancel()
            self._busy = True
            self._current = goal.action

        self._body.clear_cancel()
        self._publish_status(f"running:{goal.action}")
        feedback.phase = "running"
        feedback.action = goal.action
        feedback.progress = 0.0
        goal_handle.publish_feedback(feedback)

        try:
            self._body.perform(
                action=goal.action,
                steps=goal.steps or 3,
                speed=goal.speed or 700,
                direction=goal.direction if goal.direction != 0 else 1,
                amount=goal.amount if goal.amount else 30,
                arm_swing=goal.arm_swing if goal.arm_swing else 50,
            )
            if goal_handle.is_cancel_requested or self._body.is_cancelled():
                goal_handle.canceled()
                result.ok = False
                result.message = "已取消"
            else:
                goal_handle.succeed()
                result.ok = True
                result.message = "完成"
        except Exception as exc:  # noqa: BLE001
            self.get_logger().error(f"动作失败: {exc}")
            goal_handle.abort()
            result.ok = False
            result.message = str(exc)
        finally:
            with self._lock:
                self._busy = False
                self._current = ""
            self._publish_status("idle")
        return result


def main(args=None) -> None:
    rclpy.init(args=args)
    node = MotionNode()
    # 多线程执行器：执行长动作时仍能处理 cancel/stop
    executor = MultiThreadedExecutor(num_threads=2)
    executor.add_node(node)
    try:
        executor.spin()
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()
