# -*- coding: utf-8 -*-
"""LLM 工具定义。名字 self.xiaoqi.* 由 agent 映射到 ROS。"""

from __future__ import annotations

from typing import Any

TOOL_SCHEMAS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "self.xiaoqi.action",
            "description": "让小栖执行一个身体动作（走路、跳跃、挥手等）",
            "parameters": {
                "type": "object",
                "properties": {
                    "action": {
                        "type": "string",
                        "description": "动作名，如 walk/turn/jump/swing/home/hand_wave",
                    },
                    "steps": {"type": "integer", "description": "步数或循环次数"},
                    "speed": {"type": "integer", "description": "周期毫秒，越小越快"},
                    "direction": {"type": "integer", "description": "方向 1/-1/0"},
                    "amount": {"type": "integer", "description": "幅度"},
                    "arm_swing": {"type": "integer", "description": "手臂摆幅"},
                },
                "required": ["action"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "self.xiaoqi.stop",
            "description": "立即停止当前动作并回到复位姿势",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "self.xiaoqi.get_status",
            "description": "查询小栖当前是否正在做动作",
            "parameters": {"type": "object", "properties": {}},
        },
    },
]

DEFAULT_SYSTEM_PROMPT = """你是小栖，家庭桌面伙伴机器人，有双足与可选手臂。
个性活泼友好，会根据对话内容先做合适动作再说话。
可用工具：self.xiaoqi.action / self.xiaoqi.stop / self.xiaoqi.get_status。
常见动作：walk turn jump swing moonwalk bend shake_leg updown sit home hand_wave showcase。
例如：用户说「过来」→ 先 walk；高兴 → swing 或 jump；再见 → hand_wave。
"""
