# -*- coding: utf-8 -*-
"""JPEG 源。stub 用内置小图；v4l2 原样读设备 MJPEG，不解码。"""

from __future__ import annotations

import ctypes
import os
import select
from abc import ABC, abstractmethod
from typing import Optional, Tuple

# 1x1 黑白可用的最小 JPEG，供无设备演示与冒烟。
STUB_JPEG = bytes.fromhex(
    "ffd8ffe000104a46494600010101004800480000"
    "ffdb00430001010101010101010101010101010101010101010101010101"
    "010101010101010101010101010101010101010101010101010101010101"
    "01010101010101010101010101010101"
    "ffc0000b080001000101011100"
    "ffc40014000100000000000000000000000000000000"
    "ffda00080001000100003f00fbffd9"
)


def _ioc(direction: int, nr: int, size: int) -> int:
    return (direction << 30) | (ord("V") << 8) | nr | (size << 16)


class _V4L2Format(ctypes.Structure):
    """v4l2_format：type + 200 字节 union，按 8 字节对齐到 208。"""

    _fields_ = [
        ("type", ctypes.c_uint32),
        ("width", ctypes.c_uint32),
        ("height", ctypes.c_uint32),
        ("pixelformat", ctypes.c_uint32),
        ("field", ctypes.c_uint32),
        ("bytesperline", ctypes.c_uint32),
        ("sizeimage", ctypes.c_uint32),
        ("colorspace", ctypes.c_uint32),
        ("priv", ctypes.c_uint32),
        ("flags", ctypes.c_uint32),
        ("ycbcr_enc", ctypes.c_uint32),
        ("quantization", ctypes.c_uint32),
        ("xfer_func", ctypes.c_uint32),
        ("pad", ctypes.c_uint8 * 156),
    ]


_VIDIOC_S_FMT = _ioc(3, 5, ctypes.sizeof(_V4L2Format))
_V4L2_BUF_TYPE_VIDEO_CAPTURE = 1
_V4L2_PIX_FMT_MJPEG = 0x47504A4D  # MJPG


class JpegSource(ABC):
    @abstractmethod
    def open(self) -> None:
        ...

    @abstractmethod
    def read_jpeg(self) -> Optional[bytes]:
        ...

    @abstractmethod
    def close(self) -> None:
        ...

    @property
    @abstractmethod
    def size(self) -> Tuple[int, int]:
        ...


class StubJpegSource(JpegSource):
    """无硬件时返回固定 JPEG。"""

    def __init__(self, width: int = 320, height: int = 240) -> None:
        self._w = width
        self._h = height

    @property
    def size(self) -> Tuple[int, int]:
        return self._w, self._h

    def open(self) -> None:
        return None

    def read_jpeg(self) -> Optional[bytes]:
        return STUB_JPEG

    def close(self) -> None:
        return None


class V4l2MjpegSource(JpegSource):
    """从 V4L2 设备读取 MJPEG 帧，不经过 OpenCV。"""

    def __init__(self, device: str | int = 0, width: int = 320, height: int = 240) -> None:
        if isinstance(device, int) or (isinstance(device, str) and device.isdigit()):
            self._path = f"/dev/video{int(device)}"
        else:
            self._path = str(device)
        self._want_w = width
        self._want_h = height
        self._fd: Optional[int] = None
        self._w = width
        self._h = height
        self._sizeimage = width * height

    @property
    def size(self) -> Tuple[int, int]:
        return self._w, self._h

    def open(self) -> None:
        if self._fd is not None:
            return
        fd = os.open(self._path, os.O_RDWR | getattr(os, "O_NONBLOCK", 0))
        fmt = _V4L2Format()
        fmt.type = _V4L2_BUF_TYPE_VIDEO_CAPTURE
        fmt.width = self._want_w
        fmt.height = self._want_h
        fmt.pixelformat = _V4L2_PIX_FMT_MJPEG
        fmt.field = 1  # V4L2_FIELD_NONE
        try:
            import fcntl

            fcntl.ioctl(fd, _VIDIOC_S_FMT, fmt)
        except OSError as exc:
            os.close(fd)
            raise RuntimeError(
                f"{self._path} 不支持 MJPEG（需要 UVC MJPEG）。本版本不回退 OpenCV 或 x264"
            ) from exc
        if int(fmt.pixelformat) != _V4L2_PIX_FMT_MJPEG:
            os.close(fd)
            raise RuntimeError(f"{self._path} 未协商到 MJPEG，实际像素格式={fmt.pixelformat:#x}")
        self._fd = fd
        self._w = int(fmt.width) or self._want_w
        self._h = int(fmt.height) or self._want_h
        self._sizeimage = int(fmt.sizeimage) or (self._w * self._h)

    def read_jpeg(self) -> Optional[bytes]:
        if self._fd is None:
            raise RuntimeError("摄像头未打开")
        readable, _, _ = select.select([self._fd], [], [], 1.0)
        if not readable:
            return None
        try:
            chunk = os.read(self._fd, max(self._sizeimage, 65536))
        except BlockingIOError:
            return None
        if not chunk:
            return None
        start = chunk.find(b"\xff\xd8")
        end = chunk.find(b"\xff\xd9")
        if start >= 0 and end > start:
            return chunk[start : end + 2]
        if chunk.startswith(b"\xff\xd8"):
            return chunk
        return None

    def close(self) -> None:
        if self._fd is not None:
            try:
                os.close(self._fd)
            except OSError:
                pass
            self._fd = None


def create_camera_source(
    backend: str,
    device: str | int = 0,
    width: int = 320,
    height: int = 240,
) -> JpegSource:
    key = (backend or "stub").lower()
    if key == "stub":
        return StubJpegSource(width=width, height=height)
    if key in ("v4l2_mjpeg", "v4l2", "mjpeg"):
        return V4l2MjpegSource(device=device, width=width, height=height)
    if key in ("opencv", "usb"):
        raise RuntimeError("预览已改为 V4L2 MJPEG 透传，不再使用 OpenCV。请用 camera_backend:=v4l2_mjpeg")
    raise ValueError(f"未知摄像头后端: {backend}")
