# -*- coding: utf-8 -*-
"""舵机输出。stub 只记日志；onboard 写板载 PWM sysfs。"""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Sequence


class ServoBackend(ABC):
    @abstractmethod
    def set_angles(self, angles: Sequence[float]) -> None:
        """写入最多 6 路绝对角度（度，建议 0–180）。未接的路可忽略。"""

    @abstractmethod
    def close(self) -> None:
        """释放设备句柄。"""


class StubServoBackend(ServoBackend):
    """无硬件后端：只保存角度并可打调试日志。"""

    def __init__(self, logger=None) -> None:
        self._angles = [90.0] * 6
        self._logger = logger

    def set_angles(self, angles: Sequence[float]) -> None:
        self._angles = [float(a) for a in angles]
        if self._logger:
            self._logger.debug(f"stub angles={[round(a, 1) for a in self._angles]}")

    @property
    def angles(self) -> list[float]:
        return list(self._angles)

    def close(self) -> None:
        pass


def angle_to_duty_ns(angle: float, period_ns: int, min_us: int, max_us: int) -> int:
    """逻辑角 0–180° → 高电平脉宽（纳秒），用于 50Hz 舵机。"""
    angle = max(0.0, min(180.0, float(angle)))
    us = min_us + (max_us - min_us) * (angle / 180.0)
    duty = int(us * 1000)
    return max(0, min(period_ns, duty))


class OnboardPwmServoBackend(ServoBackend):
    """香橙派 Zero 3W 板载硬件 PWM（Linux sysfs）。

    默认 4 路（不接手），与官方手册 PWM 脚对应：
      左腿 Pin7  / PWM0-0
      右腿 Pin32 / PWM0-1
      左脚 Pin36 / PWM0-2
      右脚 Pin33 / PWM0-3
    避开 I2S 占用的 Pin12/35/38/40，因此可以同时开板载 I2S。

    使用前需在板上用 orangepi-config 打开 pwm0~pwm3 设备树叠加，
    并确认 /sys/class/pwm/pwmchip* 已出现。芯片序号因叠加顺序可能变化，
    可用参数 pwm_chips / pwm_channels 或 pwm_paths 覆盖。
    """

    def __init__(
        self,
        chips: Sequence[int] | None = None,
        channels: Sequence[int] | None = None,
        paths: Sequence[str] | None = None,
        period_ns: int = 20_000_000,
        min_us: int = 500,
        max_us: int = 2500,
        logger=None,
    ) -> None:
        self._period_ns = int(period_ns)
        self._min_us = int(min_us)
        self._max_us = int(max_us)
        self._logger = logger
        self._channels: list[Path] = []

        if paths:
            self._channels = [Path(p) for p in paths]
        else:
            chip_list = list(chips if chips is not None else (0, 1, 2, 3))
            chan_list = list(channels if channels is not None else (0, 0, 0, 0))
            if len(chan_list) < len(chip_list):
                chan_list.extend([0] * (len(chip_list) - len(chan_list)))
            for chip, chan in zip(chip_list, chan_list):
                self._channels.append(self._export_channel(int(chip), int(chan)))

        for path in self._channels:
            self._configure(path)

        if self._logger:
            self._logger.info(
                f"onboard PWM 就绪 n={len(self._channels)} period_ns={self._period_ns} "
                f"paths={[str(p) for p in self._channels]}"
            )

    def _export_channel(self, chip: int, channel: int) -> Path:
        chip_dir = Path(f"/sys/class/pwm/pwmchip{chip}")
        if not chip_dir.exists():
            raise RuntimeError(
                f"找不到 {chip_dir}。请先用 orangepi-config 启用对应 PWM 叠加（pwm0~pwm3），"
                f"或用参数 pwm_paths / pwm_chips 指定实际芯片号。"
            )
        pwm_dir = chip_dir / f"pwm{channel}"
        if not pwm_dir.exists():
            try:
                (chip_dir / "export").write_text(str(channel), encoding="ascii")
            except OSError as exc:
                raise RuntimeError(f"export pwmchip{chip} channel {channel} 失败: {exc}") from exc
            if not pwm_dir.exists():
                raise RuntimeError(f"export 后仍无 {pwm_dir}")
        return pwm_dir

    def _write(self, path: Path, name: str, value: str) -> None:
        (path / name).write_text(value, encoding="ascii")

    def _configure(self, path: Path) -> None:
        """设 50Hz 周期并使能；改 period 前先清 duty，避免内核拒绝。"""
        try:
            self._write(path, "enable", "0")
        except OSError:
            pass
        self._write(path, "duty_cycle", "0")
        self._write(path, "period", str(self._period_ns))
        mid = angle_to_duty_ns(90.0, self._period_ns, self._min_us, self._max_us)
        self._write(path, "duty_cycle", str(mid))
        self._write(path, "enable", "1")

    def set_angles(self, angles: Sequence[float]) -> None:
        for idx, angle in enumerate(angles):
            if idx >= len(self._channels):
                break
            duty = angle_to_duty_ns(angle, self._period_ns, self._min_us, self._max_us)
            try:
                self._write(self._channels[idx], "duty_cycle", str(duty))
            except OSError as exc:
                if self._logger:
                    self._logger.error(f"写 PWM[{idx}] 失败: {exc}")

    def close(self) -> None:
        for path in self._channels:
            try:
                self._write(path, "enable", "0")
            except OSError:
                pass


def create_backend(name: str, logger=None, **kwargs) -> ServoBackend:
    """按名字创建后端：stub | onboard。"""
    key = (name or "stub").lower()
    if key in ("stub", "sim"):
        return StubServoBackend(logger=logger)
    if key in ("onboard", "sysfs", "hwpwm", "pwm"):
        return OnboardPwmServoBackend(logger=logger, **kwargs)
    raise ValueError(f"未知舵机后端: {name}（支持 stub|onboard）")
