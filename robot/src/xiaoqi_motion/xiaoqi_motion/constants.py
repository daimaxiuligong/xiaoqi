# -*- coding: utf-8 -*-
"""关节下标与方向。逻辑角 0–180，90 为中立。"""

from __future__ import annotations

FORWARD = 1
BACKWARD = -1
LEFT = 1
RIGHT = -1
BOTH = 0

# 板载 PWM 默认只接 0–3；4–5 为可选手臂
LEFT_LEG = 0
RIGHT_LEG = 1
LEFT_FOOT = 2
RIGHT_FOOT = 3
LEFT_HAND = 4
RIGHT_HAND = 5
SERVO_COUNT = 6
HAND_HOME = 45

JOINT_NAMES = (
    "left_leg",
    "right_leg",
    "left_foot",
    "right_foot",
    "left_hand",
    "right_hand",
)
