#!/usr/bin/env python3
"""无 ROS 冒烟：运动、对话适配器、视觉 stub。"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [
    str(ROOT / "robot" / "src" / "xiaoqi_motion"),
    str(ROOT / "robot" / "src" / "xiaoqi_agent"),
    str(ROOT / "robot" / "src" / "xiaoqi_vision"),
]


def smoke_motion() -> None:
    from xiaoqi_motion.body import KNOWN_ACTIONS, XiaoqiBody
    from xiaoqi_motion.servo_backend import StubServoBackend, angle_to_duty_ns

    assert angle_to_duty_ns(90, 20_000_000, 500, 2500) == 1_500_000
    assert len(KNOWN_ACTIONS) >= 20
    body = XiaoqiBody(StubServoBackend(), has_hands=False)
    for name in ("home", "walk", "turn", "jump", "swing", "sit", "showcase"):
        body.perform(name, steps=1, speed=200, direction=1, amount=12, arm_swing=0)
    try:
        body.perform("not_a_real_action")
        raise AssertionError("unknown action should fail")
    except ValueError:
        pass
    print("[motion] ok", "actions=", len(KNOWN_ACTIONS))


def smoke_agent() -> None:
    from xiaoqi_agent.adapters import create_adapters
    from xiaoqi_agent.tools import TOOL_SCHEMAS

    asr, llm, tts = create_adapters("stub")
    text = asr.transcribe(b"\x00\x00" * 100)
    result = llm.chat(
        [{"role": "system", "content": "test"}, {"role": "user", "content": text}],
        TOOL_SCHEMAS,
    )
    audio = tts.synthesize(result.text or "hi")
    assert result.tool_calls, "stub llm should emit tool call"
    assert audio.startswith(b"RIFF"), "stub tts should return wav"
    print("[agent] ok", "tools=", len(result.tool_calls), "tts_bytes=", len(audio))


def smoke_vision() -> None:
    from xiaoqi_vision.camera_source import create_camera_source

    src = create_camera_source("stub", width=320, height=240)
    src.open()
    jpeg = src.read_jpeg()
    assert jpeg and jpeg.startswith(b"\xff\xd8") and jpeg.endswith(b"\xff\xd9")
    src.close()
    print("[vision] ok", "jpeg_bytes=", len(jpeg))


def smoke_local_voice_optional() -> None:
    import os

    asr_dir = os.environ.get("XIAOQI_ASR_MODEL_DIR", "/opt/xiaoqi/models/zipformer-small-ctc-zh-int8")
    tts_path = os.environ.get("XIAOQI_TTS_MODEL", "/opt/xiaoqi/models/piper/zh_CN-huayan-x_low.onnx")
    if not os.path.isdir(asr_dir) or not os.path.isfile(tts_path):
        print("[local_voice] skip (no models)")
        return
    from xiaoqi_agent.adapters import create_adapters

    asr, _llm, tts = create_adapters("local_voice", asr_model_dir=asr_dir, tts_model_path=tts_path)
    text = asr.transcribe(b"\x00\x00" * 1600)
    audio = tts.synthesize("你好")
    assert isinstance(text, str)
    assert audio.startswith(b"RIFF")
    print("[local_voice] ok", "text=", text)


def main() -> int:
    smoke_motion()
    smoke_agent()
    smoke_vision()
    smoke_local_voice_optional()
    print("SMOKE_OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
