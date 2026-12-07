# -*- coding: utf-8 -*-
"""小栖摄像头节点。

默认不采集。SetCameraEnabled(true) 后才打开 V4L2，把设备 MJPEG 原样转到 HTTP :8081。
不加载 OpenCV，默认不往 rosbridge 推压缩图。
"""

from __future__ import annotations

import threading
import time
from typing import Optional

import rclpy
from rclpy.callback_groups import ReentrantCallbackGroup
from rclpy.executors import MultiThreadedExecutor
from rclpy.node import Node
from sensor_msgs.msg import CompressedImage
from std_msgs.msg import String

from xiaoqi_msgs.srv import GetCameraSnapshot, SetCameraEnabled
from xiaoqi_vision.camera_source import JpegSource, create_camera_source
from xiaoqi_vision.mjpeg_server import MjpegServer


class CameraNode(Node):
    def __init__(self) -> None:
        super().__init__("camera_node")
        self._cb = ReentrantCallbackGroup()

        self.declare_parameter("backend", "v4l2_mjpeg")
        self.declare_parameter("device", "0")
        self.declare_parameter("width", 320)
        self.declare_parameter("height", 240)
        self.declare_parameter("fps", 8.0)
        self.declare_parameter("enabled", False)
        self.declare_parameter("publish_ros_image", False)
        self.declare_parameter("mjpeg_http_port", 8081)
        self.declare_parameter("mjpeg_http_host", "0.0.0.0")

        self._backend = self.get_parameter("backend").get_parameter_value().string_value
        self._device = self.get_parameter("device").get_parameter_value().string_value
        self._width = int(self.get_parameter("width").get_parameter_value().integer_value)
        self._height = int(self.get_parameter("height").get_parameter_value().integer_value)
        self._fps = float(self.get_parameter("fps").get_parameter_value().double_value)
        self._publish_ros = bool(self.get_parameter("publish_ros_image").get_parameter_value().bool_value)
        self._enabled = False
        mjpeg_port = int(self.get_parameter("mjpeg_http_port").get_parameter_value().integer_value)
        mjpeg_host = self.get_parameter("mjpeg_http_host").get_parameter_value().string_value

        self._frame_lock = threading.Lock()
        self._latest_jpeg: Optional[bytes] = None
        self._source: Optional[JpegSource] = None
        self._stop = threading.Event()

        self._img_pub = self.create_publisher(CompressedImage, "/xiaoqi/camera/image/compressed", 1)
        self._status_pub = self.create_publisher(String, "/xiaoqi/camera/status", 10)

        self.create_service(GetCameraSnapshot, "/xiaoqi/camera/snapshot", self._snapshot_cb, callback_group=self._cb)
        self.create_service(
            SetCameraEnabled,
            "/xiaoqi/camera/set_camera_enabled",
            self._set_camera_enabled_cb,
            callback_group=self._cb,
        )

        self._mjpeg: Optional[MjpegServer] = None
        if mjpeg_port > 0:
            self._mjpeg = MjpegServer(mjpeg_host, mjpeg_port, self._get_latest_jpeg)
            self._mjpeg.start()
            self.get_logger().info(f"MJPEG 预览: http://<板IP>:{mjpeg_port}/stream.mjpg （打开预览前无画面）")

        self._thread = threading.Thread(target=self._capture_loop, daemon=True)
        self._thread.start()
        self._publish_status(f"idle backend={self._backend} enabled=false")
        self.get_logger().info("camera_node 待命：未打开设备、未加载 OpenCV")

    def _get_latest_jpeg(self) -> Optional[bytes]:
        with self._frame_lock:
            return self._latest_jpeg

    def _publish_status(self, text: str) -> None:
        msg = String()
        msg.data = text
        self._status_pub.publish(msg)

    def _open_source(self) -> tuple[bool, str]:
        if self._source is not None:
            return True, "已在采集"
        try:
            source = create_camera_source(
                self._backend,
                device=self._device,
                width=self._width,
                height=self._height,
            )
            source.open()
        except Exception as exc:  # noqa: BLE001
            self.get_logger().error(f"打开摄像头失败: {exc}")
            return False, str(exc)
        self._source = source
        self._width, self._height = source.size
        self._enabled = True
        self._publish_status(f"enabled=true backend={self._backend}")
        self.get_logger().info(f"开始 MJPEG 透传 {self._width}x{self._height}")
        return True, "推流已开启"

    def _close_source(self) -> None:
        self._enabled = False
        source = self._source
        self._source = None
        if source is not None:
            source.close()
        with self._frame_lock:
            self._latest_jpeg = None
        self._publish_status("enabled=false")
        self.get_logger().info("已关闭摄像头")

    def _capture_loop(self) -> None:
        period = 1.0 / max(1.0, self._fps)
        while not self._stop.is_set():
            t0 = time.time()
            source = self._source
            if self._enabled and source is not None:
                try:
                    jpeg = source.read_jpeg()
                except Exception as exc:  # noqa: BLE001
                    self.get_logger().error(f"读帧失败: {exc}")
                    jpeg = None
                if jpeg:
                    with self._frame_lock:
                        self._latest_jpeg = jpeg
                    if self._publish_ros:
                        msg = CompressedImage()
                        msg.header.stamp = self.get_clock().now().to_msg()
                        msg.header.frame_id = "camera"
                        msg.format = "jpeg"
                        msg.data = jpeg
                        self._img_pub.publish(msg)
            time.sleep(max(0.01, period - (time.time() - t0)))

    def _snapshot_cb(self, _req, res):
        jpeg = self._get_latest_jpeg()
        if not jpeg:
            res.ok = False
            res.message = "无可用画面"
            res.format = ""
            res.data = []
            res.width = 0
            res.height = 0
            return res
        res.ok = True
        res.message = "ok"
        res.format = "jpeg"
        res.data = list(jpeg)
        res.width = int(self._width)
        res.height = int(self._height)
        return res

    def _apply_enabled(self, on: bool) -> tuple[bool, str]:
        if on:
            return self._open_source()
        self._close_source()
        return True, "推流已关闭"

    def _set_camera_enabled_cb(self, req: SetCameraEnabled.Request, res: SetCameraEnabled.Response):
        ok, message = self._apply_enabled(bool(req.enabled))
        res.ok = ok
        res.message = message
        return res

    def destroy_node(self) -> bool:
        self._stop.set()
        self._close_source()
        if self._mjpeg:
            self._mjpeg.stop()
        return super().destroy_node()


def main(args=None) -> None:
    rclpy.init(args=args)
    node = CameraNode()
    executor = MultiThreadedExecutor(num_threads=2)
    executor.add_node(node)
    try:
        executor.spin()
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()
