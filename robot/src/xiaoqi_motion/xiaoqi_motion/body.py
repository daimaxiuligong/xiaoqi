# -*- coding: utf-8 -*-
"""动作名到六路舵机时序。request_cancel() 后循环尽快返回。"""

from __future__ import annotations

import math
import threading
import time
from typing import Sequence

from xiaoqi_motion.constants import (
    BOTH,
    FORWARD,
    HAND_HOME,
    LEFT,
    LEFT_FOOT,
    LEFT_HAND,
    LEFT_LEG,
    RIGHT,
    RIGHT_FOOT,
    RIGHT_HAND,
    RIGHT_LEG,
    SERVO_COUNT,
)
from xiaoqi_motion.servo_backend import ServoBackend


def _deg2rad(g: float) -> float:
    return g * math.pi / 180.0


def _ease_out_cubic(t: float) -> float:
    inv = 1.0 - t
    return 1.0 - inv * inv * inv


class XiaoqiBody:
    """六关节双足运动库（不依赖 ROS，便于单测与 dry-run）。"""

    def __init__(self, backend: ServoBackend, has_hands: bool = False) -> None:
        self._backend = backend
        self._has_hands = has_hands
        self._pos = [90.0] * SERVO_COUNT
        self._pos[LEFT_HAND] = float(HAND_HOME)
        self._pos[RIGHT_HAND] = float(180 - HAND_HOME)
        self._trim = [0.0] * SERVO_COUNT
        self._resting = False
        self._cancel = False
        self._lock = threading.Lock()
        self._apply(self._pos)

    @property
    def has_hands(self) -> bool:
        return self._has_hands

    def request_cancel(self) -> None:
        self._cancel = True

    def clear_cancel(self) -> None:
        self._cancel = False

    def is_cancelled(self) -> bool:
        return self._cancel

    def _cancelled(self) -> bool:
        return self._cancel

    def set_trims(self, trims: Sequence[float]) -> None:
        for i, t in enumerate(trims):
            if i < SERVO_COUNT:
                self._trim[i] = float(t)

    def _apply(self, angles: Sequence[float]) -> None:
        out = []
        for i in range(SERVO_COUNT):
            if i >= 4 and not self._has_hands:
                out.append(max(0.0, min(180.0, self._pos[i] + self._trim[i])))
                continue
            a = max(0.0, min(180.0, float(angles[i]) + self._trim[i]))
            out.append(a)
            self._pos[i] = float(angles[i])
        self._backend.set_angles(out)

    def move_servos(self, duration_ms: int, target: Sequence[float]) -> None:
        self._resting = False
        if duration_ms <= 10:
            self._apply(target)
            time.sleep(max(duration_ms, 1) / 1000.0)
            return
        start = list(self._pos)
        steps = max(1, duration_ms // 10)
        for step in range(1, steps + 1):
            if self._cancelled():
                return
            t = _ease_out_cubic(step / steps)
            frame = [start[i] + (float(target[i]) - start[i]) * t for i in range(SERVO_COUNT)]
            self._apply(frame)
            time.sleep(0.01)
        self._apply(target)

    def oscillate(
        self,
        amplitude: Sequence[float],
        offset: Sequence[float],
        period_ms: int,
        phase_diff: Sequence[float],
        cycle: float = 1.0,
    ) -> None:
        self._resting = False
        period_ms = max(100, int(period_ms))
        samples = max(2, period_ms // 20)
        dt = period_ms / 1000.0 / samples
        total = int(samples * max(0.0, cycle))
        for n in range(total):
            if self._cancelled():
                return
            phase = 2.0 * math.pi * (n / samples)
            angles = [
                90.0 + offset[i] + amplitude[i] * math.sin(phase + phase_diff[i])
                for i in range(SERVO_COUNT)
            ]
            self._apply(angles)
            time.sleep(dt)

    def execute(
        self,
        amplitude: Sequence[float],
        offset: Sequence[float],
        period_ms: int,
        phase_diff: Sequence[float],
        steps: float,
    ) -> None:
        cycles = int(steps)
        for _ in range(max(0, cycles)):
            if self._cancelled():
                return
            self.oscillate(amplitude, offset, period_ms, phase_diff, 1.0)
        frac = steps - cycles
        if frac > 0.01 and not self._cancelled():
            self.oscillate(amplitude, offset, period_ms, phase_diff, frac)

    def execute2(
        self,
        amplitude: Sequence[float],
        center_angle: Sequence[float],
        period_ms: int,
        phase_diff: Sequence[float],
        steps: float,
    ) -> None:
        offset = [float(c) - 90.0 for c in center_angle]
        self.execute(amplitude, offset, period_ms, phase_diff, steps)

    def home(self, hands_down: bool = True) -> None:
        if self._resting:
            time.sleep(0.05)
            return
        homes = [90.0] * SERVO_COUNT
        homes[LEFT_HAND] = float(HAND_HOME) if hands_down else self._pos[LEFT_HAND]
        homes[RIGHT_HAND] = float(180 - HAND_HOME) if hands_down else self._pos[RIGHT_HAND]
        max_delta = max(abs(homes[i] - self._pos[i]) for i in range(SERVO_COUNT))
        home_time = int(min(1700, max(500, 500 + max_delta * 9)))
        self.move_servos(home_time, homes)
        self._resting = True
        time.sleep(0.15)

    def jump(self, steps: float = 1.0, period: int = 2000) -> None:
        for _ in range(max(1, int(steps))):
            if self._cancelled():
                return
            self.move_servos(period, [90, 90, 150, 30, HAND_HOME, 180 - HAND_HOME])
            self.move_servos(period, [90, 90, 90, 90, HAND_HOME, 180 - HAND_HOME])

    def walk(
        self, steps: float = 3.0, period: int = 1000, direction: int = FORWARD, arm_swing: int = 0
    ) -> None:
        a = [30, 30, 30, 30, 0, 0]
        o = [0, 0, 5, -5, HAND_HOME - 90, HAND_HOME]
        ph = [0.0, 0.0, _deg2rad(direction * -90), _deg2rad(direction * -90), 0.0, 0.0]
        if arm_swing > 0 and self._has_hands:
            a[LEFT_HAND] = arm_swing
            a[RIGHT_HAND] = arm_swing
            ph[LEFT_HAND] = ph[RIGHT_LEG]
            ph[RIGHT_HAND] = ph[LEFT_LEG]
        self.execute(a, o, period, ph, steps)

    def turn(
        self, steps: float = 3.0, period: int = 1000, direction: int = LEFT, arm_swing: int = 0
    ) -> None:
        a = [30, 30, 30, 30, 0, 0]
        o = [0, 0, 5, -5, HAND_HOME - 90, HAND_HOME]
        ph = [0.0, 0.0, _deg2rad(-90), _deg2rad(-90), 0.0, 0.0]
        if direction == LEFT:
            a[LEFT_LEG], a[RIGHT_LEG] = 30, 0
        else:
            a[LEFT_LEG], a[RIGHT_LEG] = 0, 30
        if arm_swing > 0 and self._has_hands:
            a[LEFT_HAND] = arm_swing
            a[RIGHT_HAND] = arm_swing
            ph[LEFT_HAND] = ph[LEFT_LEG]
            ph[RIGHT_HAND] = ph[RIGHT_LEG]
        self.execute(a, o, period, ph, steps)

    def swing(self, steps: float = 3.0, period: int = 1000, amount: int = 30) -> None:
        h = amount
        self.execute(
            [0, 0, h, h, 0, 0],
            [0, 0, h / 2, -h / 2, HAND_HOME, 180 - HAND_HOME],
            period,
            [0.0] * SERVO_COUNT,
            steps,
        )

    def updown(self, steps: float = 2.0, period: int = 1000, amount: int = 20) -> None:
        h = amount
        self.execute(
            [0, 0, h, h, 0, 0],
            [0, 0, h, -h, HAND_HOME, 180 - HAND_HOME],
            period,
            [0.0, 0.0, _deg2rad(-90), _deg2rad(90), 0.0, 0.0],
            steps,
        )

    def moonwalk(
        self, steps: float = 3.0, period: int = 900, direction: int = LEFT, amount: int = 20
    ) -> None:
        h = amount
        phi = -direction * 90
        self.execute(
            [0, 0, h, h, 0, 0],
            [0, 0, h / 2 + 2, -h / 2 - 2, HAND_HOME, 180 - HAND_HOME],
            period,
            [0.0, 0.0, _deg2rad(phi), _deg2rad(-60 * direction + phi), 0.0, 0.0],
            steps,
        )

    def bend(self, steps: float = 1.0, period: int = 1400, direction: int = LEFT) -> None:
        for _ in range(max(1, int(steps))):
            if self._cancelled():
                return
            bend = list(self._pos)
            if direction == LEFT:
                bend[LEFT_LEG] = 30
            else:
                bend[RIGHT_LEG] = 150
            self.move_servos(period // 2, bend)
            self.home(hands_down=False)

    def shake_leg(self, steps: float = 1.0, period: int = 2000, direction: int = RIGHT) -> None:
        for _ in range(max(1, int(steps))):
            if self._cancelled():
                return
            raised = [90, 90, 90, 90, HAND_HOME, 180 - HAND_HOME]
            if direction == RIGHT:
                raised[RIGHT_LEG] = 40
                raised[RIGHT_FOOT] = 40
            else:
                raised[LEFT_LEG] = 140
                raised[LEFT_FOOT] = 140
            self.move_servos(period // 3, raised)
            a = [0] * SERVO_COUNT
            o = [p - 90 for p in raised]
            ph = [0.0] * SERVO_COUNT
            if direction == RIGHT:
                a[RIGHT_FOOT] = 40
            else:
                a[LEFT_FOOT] = 40
            self.execute(a, o, period // 3, ph, 2.0)
            self.home(hands_down=False)

    def sit(self) -> None:
        self.move_servos(600, [120, 60, 0, 180, 45, 135])

    def jitter(self, steps: float = 3.0, period: int = 500, amount: int = 20) -> None:
        h = min(25, amount)
        self.execute(
            [h, h, 0, 0, 0, 0],
            [0, 0, 0, 0, HAND_HOME, 180 - HAND_HOME],
            period,
            [_deg2rad(-90), _deg2rad(90), 0, 0, 0, 0],
            steps,
        )

    def flapping(
        self, steps: float = 3.0, period: int = 1000, amount: int = 20, direction: int = FORWARD
    ) -> None:
        h = amount
        self.execute(
            [12, 12, h, h, 0, 0],
            [0, 0, h - 10, -h + 10, HAND_HOME, 180 - HAND_HOME],
            period,
            [0.0, _deg2rad(180), _deg2rad(-90 * direction), _deg2rad(90 * direction), 0.0, 0.0],
            steps,
        )

    def whirlwind_leg(self, steps: float = 4.0, period: int = 300, amount: int = 30) -> None:
        self.move_servos(100, [90, 90, 180, 90, 45, 20])
        self.move_servos(500, [90, 90, 180, 160, 45, 20])
        time.sleep(0.3)
        self.execute2(
            [amount, 0, 0, 0, amount if self._has_hands else 0, 0],
            [90, 90, 180, 160, 45, 20],
            period,
            [_deg2rad(20), 0, 0, 0, _deg2rad(20), 0],
            steps,
        )
        self.home()

    def hand_wave(self, direction: int = LEFT) -> None:
        if not self._has_hands:
            return
        if direction == LEFT:
            self.execute2([0, 0, 0, 0, 20, 0], [90, 90, 90, 90, 160, 135], 300, [0, 0, 0, 0, _deg2rad(90), 0], 5)
        elif direction == RIGHT:
            self.execute2([0, 0, 0, 0, 0, 20], [90, 90, 90, 90, 45, 20], 300, [0, 0, 0, 0, 0, _deg2rad(90)], 5)
        else:
            self.execute2(
                [0, 0, 0, 0, 20, 20],
                [90, 90, 90, 90, 160, 20],
                300,
                [0, 0, 0, 0, _deg2rad(90), _deg2rad(90)],
                5,
            )
        self.home()

    def hands_up(self, period: int = 1000, direction: int = BOTH) -> None:
        if not self._has_hands:
            return
        t = list(self._pos)
        if direction in (LEFT, BOTH, 0):
            t[LEFT_HAND] = 170
        if direction in (RIGHT, BOTH, 0):
            t[RIGHT_HAND] = 10
        if direction == 0:
            t[LEFT_HAND], t[RIGHT_HAND] = 170, 10
        self.move_servos(period, t)

    def hands_down(self, period: int = 1000, direction: int = BOTH) -> None:
        if not self._has_hands:
            return
        t = list(self._pos)
        if direction in (LEFT, BOTH, 0):
            t[LEFT_HAND] = HAND_HOME
        if direction in (RIGHT, BOTH, 0):
            t[RIGHT_HAND] = 180 - HAND_HOME
        if direction == 0:
            t[LEFT_HAND], t[RIGHT_HAND] = HAND_HOME, 180 - HAND_HOME
        self.move_servos(period, t)

    def windmill(self, steps: float = 10.0, period: int = 500, amount: int = 90) -> None:
        if not self._has_hands:
            return
        self.execute2(
            [0, 0, 0, 0, amount, amount],
            [90, 90, 90, 90, 90, 90],
            period,
            [0, 0, 0, 0, _deg2rad(90), _deg2rad(90)],
            steps,
        )
        self.home()

    def takeoff(self, steps: float = 5.0, period: int = 300, amount: int = 40) -> None:
        if not self._has_hands:
            return
        self.home(True)
        self.execute2(
            [0, 0, 0, 0, amount, amount],
            [90, 90, 90, 90, 90, 90],
            period,
            [0, 0, 0, 0, _deg2rad(90), _deg2rad(-90)],
            steps,
        )
        self.home()

    def fitness(self, steps: float = 5.0, period: int = 1000, amount: int = 25) -> None:
        if not self._has_hands:
            return
        self.execute2(
            [0, 0, 0, 0, amount, amount],
            [90, 90, 90, 90, 45, 135],
            period,
            [0, 0, 0, 0, 0, _deg2rad(180)],
            steps,
        )
        self.home()

    def greeting(self, direction: int = LEFT, steps: float = 5.0) -> None:
        if not self._has_hands:
            return
        self.hands_up(600, direction)
        self.hand_wave(direction)

    def shy(self, direction: int = LEFT, steps: float = 5.0) -> None:
        _ = steps
        pose = [100, 80, 90, 90, HAND_HOME, 180 - HAND_HOME]
        if self._has_hands:
            if direction == LEFT:
                pose[LEFT_HAND] = 120
            else:
                pose[RIGHT_HAND] = 60
        self.move_servos(500, pose)
        time.sleep(0.4)
        self.home()

    def radio_calisthenics(self) -> None:
        self.updown(2, 800, 20)
        if self._cancelled():
            return
        self.swing(2, 800, 25)
        if self._cancelled():
            return
        if self._has_hands:
            self.fitness(3, 700, 30)
        self.home()

    def magic_circle(self) -> None:
        self.turn(4, 700, LEFT, 40)
        if self._cancelled():
            return
        self.moonwalk(3, 800, RIGHT, 25)
        self.home()

    def showcase(self) -> None:
        self.swing(2, 800, 25)
        if self._cancelled():
            return
        self.walk(2, 900, FORWARD, 40)
        if self._cancelled():
            return
        self.jump(1, 1000)
        if self._cancelled():
            return
        if self._has_hands:
            self.hand_wave(LEFT)
        self.home()

    def perform(
        self,
        action: str,
        steps: int = 3,
        speed: int = 700,
        direction: int = 1,
        amount: int = 30,
        arm_swing: int = 50,
    ) -> None:
        self.clear_cancel()
        name = (action or "").strip().lower()
        period = max(100, min(3000, int(speed)))
        st = float(max(1, min(100, int(steps))))
        handlers = {
            "home": lambda: self.home(),
            "walk": lambda: (self.walk(st, period, direction, arm_swing), self.home()),
            "turn": lambda: (self.turn(st, period, direction, arm_swing), self.home()),
            "jump": lambda: (self.jump(st, period), self.home()),
            "swing": lambda: (self.swing(st, period, amount), self.home()),
            "moonwalk": lambda: (self.moonwalk(st, period, direction, amount), self.home()),
            "bend": lambda: self.bend(st, period, direction),
            "shake_leg": lambda: self.shake_leg(st, period, direction),
            "updown": lambda: (self.updown(st, period, amount), self.home()),
            "sit": lambda: self.sit(),
            "jitter": lambda: (self.jitter(st, period, amount), self.home()),
            "flapping": lambda: (self.flapping(st, period, amount, direction), self.home()),
            "whirlwind_leg": lambda: self.whirlwind_leg(st, period, amount),
            "hand_wave": lambda: self.hand_wave(direction),
            "hands_up": lambda: self.hands_up(period, direction),
            "hands_down": lambda: self.hands_down(period, direction),
            "windmill": lambda: self.windmill(st, period, amount),
            "takeoff": lambda: self.takeoff(st, period, amount),
            "fitness": lambda: self.fitness(st, period, amount),
            "greeting": lambda: self.greeting(direction, st),
            "shy": lambda: self.shy(direction, st),
            "radio_calisthenics": lambda: self.radio_calisthenics(),
            "magic_circle": lambda: self.magic_circle(),
            "showcase": lambda: self.showcase(),
            "show": lambda: self.showcase(),
        }
        fn = handlers.get(name)
        if fn is None:
            raise ValueError(f"unknown action: {action}")
        fn()


KNOWN_ACTIONS = (
    "home",
    "walk",
    "turn",
    "jump",
    "swing",
    "moonwalk",
    "bend",
    "shake_leg",
    "updown",
    "sit",
    "jitter",
    "flapping",
    "whirlwind_leg",
    "hand_wave",
    "hands_up",
    "hands_down",
    "windmill",
    "takeoff",
    "fitness",
    "greeting",
    "shy",
    "radio_calisthenics",
    "magic_circle",
    "showcase",
)
