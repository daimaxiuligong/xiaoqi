# -*- coding: utf-8 -*-
"""音频采集与播放。

采集：16kHz 单声道 PCM；用能量阈值近似 VAD（静音超时结束）。
播放：支持 WAV 或 raw PCM16。
sounddevice 在第一次听/说时才导入，空闲进程不拉 PortAudio。
"""

from __future__ import annotations

import math
import struct
import threading
import time
from typing import Optional


def _device(device: Optional[str]):
    return None if device in ("", "default", None) else device


class AudioCapture:
    """麦克风采集；无 sounddevice 时退化为静音生成器。"""

    def __init__(self, device: Optional[str] = None, sample_rate: int = 16000) -> None:
        self.sample_rate = sample_rate
        self.device = _device(device)
        self._sd = None
        self._sd_tried = False

    def _sounddevice(self):
        if self._sd_tried:
            return self._sd
        self._sd_tried = True
        try:
            import sounddevice as sd  # type: ignore

            self._sd = sd
        except Exception:
            self._sd = None
        return self._sd

    def record_until_silence(
        self,
        *,
        max_seconds: float = 6.0,
        silence_ms: int = 800,
        energy_threshold: float = 500.0,
        cancel_event: Optional[threading.Event] = None,
    ) -> bytes:
        sd = self._sounddevice()
        if sd is None:
            time.sleep(min(0.3, max_seconds))
            n = int(self.sample_rate * 0.3)
            return b"\x00\x00" * n

        frames: list[bytes] = []
        block = int(self.sample_rate * 0.05)
        silent_blocks = 0
        need_silent = max(1, int(silence_ms / 50))
        started = time.time()
        heard = False
        with sd.RawInputStream(
            samplerate=self.sample_rate,
            channels=1,
            dtype="int16",
            blocksize=block,
            device=self.device,
        ) as stream:
            while time.time() - started < max_seconds:
                if cancel_event and cancel_event.is_set():
                    break
                data, _ = stream.read(block)
                raw = bytes(data)
                frames.append(raw)
                rms = _rms16(raw)
                if rms >= energy_threshold:
                    heard = True
                    silent_blocks = 0
                elif heard:
                    silent_blocks += 1
                    if silent_blocks >= need_silent:
                        break
        return b"".join(frames)


class AudioPlayback:
    def __init__(self, device: Optional[str] = None, sample_rate: int = 16000) -> None:
        self.sample_rate = sample_rate
        self.device = _device(device)
        self._sd = None
        self._sd_tried = False

    def _sounddevice(self):
        if self._sd_tried:
            return self._sd
        self._sd_tried = True
        try:
            import sounddevice as sd  # type: ignore

            self._sd = sd
        except Exception:
            self._sd = None
        return self._sd

    def play_pcm16(self, pcm: bytes, sample_rate: Optional[int] = None) -> None:
        rate = sample_rate or self.sample_rate
        if not pcm:
            return
        sd = self._sounddevice()
        if sd is None:
            time.sleep(max(0.2, len(pcm) / 2 / rate))
            return
        # RawOutputStream 直接吃 int16 字节，避免为播放单独 import numpy。
        with sd.RawOutputStream(
            samplerate=rate,
            channels=1,
            dtype="int16",
            device=self.device,
        ) as stream:
            stream.write(pcm)

    def play_wav_bytes(self, data: bytes) -> None:
        if data.startswith(b"RIFF"):
            import io
            import wave

            with wave.open(io.BytesIO(data), "rb") as wf:
                rate = wf.getframerate()
                pcm = wf.readframes(wf.getnframes())
                if wf.getnchannels() == 2:
                    pcm = _stereo_to_mono(pcm)
                self.play_pcm16(pcm, rate)
            return
        self.play_pcm16(data)


def _rms16(data: bytes) -> float:
    if len(data) < 2:
        return 0.0
    n = len(data) // 2
    total = 0.0
    for i in range(n):
        (sample,) = struct.unpack_from("<h", data, i * 2)
        total += float(sample * sample)
    return math.sqrt(total / n)


def _stereo_to_mono(pcm: bytes) -> bytes:
    out = bytearray()
    for i in range(0, len(pcm) - 3, 4):
        left, right = struct.unpack_from("<hh", pcm, i)
        mono = int((left + right) / 2)
        out += struct.pack("<h", mono)
    return bytes(out)
