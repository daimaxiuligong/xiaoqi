# -*- coding: utf-8 -*-
"""按键、关键词或 trigger() 唤醒。对话期间暂停关键词，让出麦克风。"""

from __future__ import annotations

import threading
import time
from typing import Callable, Optional


class WakeGate:
    """汇总多种唤醒源的薄封装。"""

    def __init__(
        self,
        *,
        button_gpio: int = -1,
        use_keyword: bool = False,
        keyword: str = "xiaoqi",
        on_wake: Optional[Callable[[str], None]] = None,
        kws_model_dir: str = "",
        keywords_file: str = "",
        score_threshold: float = 1.5,
        cooldown_ms: int = 1500,
        audio_device: Optional[str] = None,
    ) -> None:
        self.button_gpio = button_gpio
        self.use_keyword = use_keyword
        self.keyword = keyword
        self.on_wake = on_wake
        self.kws_model_dir = kws_model_dir
        self.keywords_file = keywords_file
        self.score_threshold = score_threshold
        self.cooldown_ms = cooldown_ms
        self.audio_device = audio_device
        self._stop = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._kws = None

    def trigger(self, source: str = "software") -> None:
        """主动触发一次唤醒。"""
        if self.on_wake:
            self.on_wake(source)

    def start(self) -> None:
        """启动后台监听线程（按键 / 关键词）。"""
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()
        if self.use_keyword:
            self._start_kws()

    def stop(self) -> None:
        self._stop.set()
        if self._kws is not None:
            self._kws.stop()

    def pause_keyword(self) -> None:
        if self._kws is not None:
            self._kws.pause()

    def resume_keyword(self) -> None:
        if self._kws is not None:
            self._kws.resume()

    def _start_kws(self) -> None:
        try:
            from xiaoqi_agent.kws import SherpaKwsEngine

            self._kws = SherpaKwsEngine(
                model_dir=self.kws_model_dir,
                keywords_file=self.keywords_file,
                score_threshold=self.score_threshold,
                device=self.audio_device,
                on_detect=lambda _src: self.trigger("keyword"),
                cooldown_ms=self.cooldown_ms,
            )
            self._kws.start()
        except Exception as exc:  # noqa: BLE001
            print(f"[local_voice] 关键词唤醒未启动: {exc}", flush=True)
            self._kws = None

    def _loop(self) -> None:
        gpio = None
        if self.button_gpio >= 0:
            try:
                from gpiozero import Button  # type: ignore

                btn = Button(self.button_gpio, pull_up=True)
                btn.when_pressed = lambda: self.trigger("button")
                gpio = btn
            except Exception:
                gpio = None

        while not self._stop.is_set():
            time.sleep(0.1)
        if gpio is not None:
            try:
                gpio.close()
            except Exception:
                pass
