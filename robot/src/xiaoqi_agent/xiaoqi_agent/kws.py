# -*- coding: utf-8 -*-
"""常开 sherpa-onnx 关键词唤醒。对话期间 pause 会关掉麦克风流。"""

from __future__ import annotations

import glob
import os
import threading
import time
from array import array
from typing import Callable, Optional


def _log(message: str) -> None:
    print(f"[local_voice] {message}", flush=True)


def _first(model_dir: str, patterns: list[str]) -> str:
    for pattern in patterns:
        matches = sorted(glob.glob(os.path.join(model_dir, pattern)))
        if matches:
            return matches[0]
    raise RuntimeError(f"{model_dir} 缺少 {patterns}")


def _pcm_to_float(raw: bytes) -> list[float]:
    samples = array("h")
    usable = len(raw) - (len(raw) % 2)
    if usable <= 0:
        return []
    samples.frombytes(raw[:usable])
    return [sample / 32768.0 for sample in samples]


class SherpaKwsEngine:
    def __init__(
        self,
        model_dir: str,
        keywords_file: str,
        score_threshold: float,
        device: Optional[str],
        on_detect: Callable[[str], None],
        cooldown_ms: int = 1500,
    ) -> None:
        if not model_dir or not os.path.isdir(model_dir):
            raise RuntimeError(f"KWS 模型目录不存在: {model_dir}")
        self.model_dir = model_dir
        self.keywords_file = keywords_file or os.path.join(model_dir, "keywords.txt")
        if not os.path.isfile(self.keywords_file):
            raise RuntimeError(f"缺少唤醒词文件: {self.keywords_file}")
        self.score_threshold = float(score_threshold)
        self.device = None if device in ("", "default", None) else device
        self.on_detect = on_detect
        self.cooldown_ms = max(0, int(cooldown_ms))
        self._pause = threading.Event()
        self._paused_ack = threading.Event()
        self._stop = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._next_allowed = 0.0

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, name="xiaoqi-kws", daemon=True)
        self._thread.start()

    def pause(self) -> None:
        self._paused_ack.clear()
        self._pause.set()
        self._paused_ack.wait(timeout=1.5)

    def resume(self) -> None:
        self._pause.clear()

    def stop(self) -> None:
        self._stop.set()
        self._pause.clear()

    def _build_spotter(self):
        import sherpa_onnx  # type: ignore

        tokens = _first(self.model_dir, ["tokens.txt"])
        encoder = _first(self.model_dir, ["*encoder*.onnx", "*encoder*.int8.onnx"])
        decoder = _first(self.model_dir, ["*decoder*.onnx"])
        joiner = _first(self.model_dir, ["*joiner*.onnx", "*joiner*.int8.onnx"])
        kwargs = dict(
            tokens=tokens,
            encoder=encoder,
            decoder=decoder,
            joiner=joiner,
            keywords_file=self.keywords_file,
            num_threads=1,
            sample_rate=16000,
            feature_dim=80,
        )
        try:
            return sherpa_onnx.KeywordSpotter(keywords_score=self.score_threshold, **kwargs)
        except TypeError:
            return sherpa_onnx.KeywordSpotter(**kwargs)

    def _loop(self) -> None:
        try:
            import sounddevice as sd  # type: ignore
        except Exception as exc:  # noqa: BLE001
            _log(f"KWS 无法导入 sounddevice: {exc}")
            return
        try:
            spotter = self._build_spotter()
        except Exception as exc:  # noqa: BLE001
            _log(f"KWS 加载失败: {exc}")
            return
        _log(f"KWS load {self.model_dir}")
        stream = spotter.create_stream()
        block = 1600  # 100ms @ 16k
        audio = None
        try:
            while not self._stop.is_set():
                if self._pause.is_set():
                    if audio is not None:
                        audio.close()
                        audio = None
                    self._paused_ack.set()
                    time.sleep(0.05)
                    continue
                if audio is None:
                    audio = sd.RawInputStream(
                        samplerate=16000,
                        channels=1,
                        dtype="int16",
                        blocksize=block,
                        device=self.device,
                    )
                    audio.start()
                raw, _ = audio.read(block)
                samples = _pcm_to_float(bytes(raw))
                if not samples:
                    continue
                stream.accept_waveform(16000, samples)
                while spotter.is_ready(stream):
                    spotter.decode_stream(stream)
                    result = spotter.get_result(stream)
                    keyword = result if isinstance(result, str) else str(getattr(result, "keyword", "") or "")
                    if keyword.strip():
                        now = time.time()
                        if now >= self._next_allowed:
                            self._next_allowed = now + self.cooldown_ms / 1000.0
                            _log(f"KWS hit {keyword.strip()}")
                            self.on_detect("keyword")
                        spotter.reset_stream(stream)
                        break
        finally:
            if audio is not None:
                audio.close()
            _log("KWS stop")
