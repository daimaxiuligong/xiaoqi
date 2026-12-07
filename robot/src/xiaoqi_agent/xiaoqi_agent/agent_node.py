# -*- coding: utf-8 -*-
"""对话节点。工具调用只走 ROS，不打开 PWM。同一时刻只跑一轮。"""

from __future__ import annotations

import json
import threading
from typing import Any, Optional

import rclpy
from rclpy.action import ActionClient
from rclpy.callback_groups import ReentrantCallbackGroup
from rclpy.executors import MultiThreadedExecutor
from rclpy.node import Node
from std_msgs.msg import String
from std_srvs.srv import Trigger

from xiaoqi_agent.adapters import create_adapters
from xiaoqi_agent.audio_io import AudioCapture, AudioPlayback
from xiaoqi_agent.tools import DEFAULT_SYSTEM_PROMPT, TOOL_SCHEMAS
from xiaoqi_agent.wake import WakeGate
from xiaoqi_msgs.action import PerformMotion
from xiaoqi_msgs.srv import GetMotionStatus, InjectText, StartListen


class AgentNode(Node):
    def __init__(self) -> None:
        super().__init__("agent_node")
        self._cb = ReentrantCallbackGroup()

        self.declare_parameter("adapter_mode", "stub")  # stub | cloud | local_voice
        self.declare_parameter("system_prompt", DEFAULT_SYSTEM_PROMPT)
        self.declare_parameter("auto_demo", False)  # 启动后自动跑一轮 stub 对话
        self.declare_parameter("audio_input_device", "default")
        self.declare_parameter("audio_output_device", "default")
        self.declare_parameter("button_gpio", -1)  # >=0 时尝试 gpiozero 按键唤醒
        self.declare_parameter("use_keyword_wake", False)
        self.declare_parameter("listen_max_seconds", 6.0)
        self.declare_parameter("vad_silence_ms", 800)
        self.declare_parameter("kws_model_dir", "/opt/xiaoqi/models/kws-wenetspeech-3.3M-mobile")
        self.declare_parameter("asr_model_dir", "/opt/xiaoqi/models/zipformer-small-ctc-zh-int8")
        self.declare_parameter("tts_model_path", "/opt/xiaoqi/models/piper/zh_CN-huayan-x_low.onnx")
        self.declare_parameter("kws_keywords_file", "")
        self.declare_parameter("kws_score_threshold", 1.5)
        self.declare_parameter("kws_cooldown_ms", 1500)

        mode = self.get_parameter("adapter_mode").get_parameter_value().string_value
        self._system = self.get_parameter("system_prompt").get_parameter_value().string_value
        asr_dir = self.get_parameter("asr_model_dir").get_parameter_value().string_value
        tts_path = self.get_parameter("tts_model_path").get_parameter_value().string_value
        self._asr, self._llm, self._tts = create_adapters(mode, asr_model_dir=asr_dir, tts_model_path=tts_path)

        in_dev = self.get_parameter("audio_input_device").get_parameter_value().string_value
        out_dev = self.get_parameter("audio_output_device").get_parameter_value().string_value
        self._capture = AudioCapture(device=None if in_dev == "default" else in_dev)
        self._playback = AudioPlayback(device=None if out_dev == "default" else out_dev)
        self._listen_max = self.get_parameter("listen_max_seconds").get_parameter_value().double_value
        self._silence_ms = self.get_parameter("vad_silence_ms").get_parameter_value().integer_value

        self._state = "Idle"
        self._busy = threading.Lock()
        self._cancel_listen = threading.Event()
        self._history: list[dict[str, Any]] = []

        self._state_pub = self.create_publisher(String, "/xiaoqi/dialog_state", 10)
        self._emotion_pub = self.create_publisher(String, "/xiaoqi/emotion", 10)

        self._motion = ActionClient(self, PerformMotion, "/xiaoqi/perform_motion", callback_group=self._cb)
        self._stop_cli = self.create_client(Trigger, "/xiaoqi/stop_motion", callback_group=self._cb)
        self._status_cli = self.create_client(GetMotionStatus, "/xiaoqi/get_motion_status", callback_group=self._cb)

        self.create_service(InjectText, "/xiaoqi/inject_text", self._inject_cb, callback_group=self._cb)
        self.create_service(StartListen, "/xiaoqi/start_listen", self._start_listen_cb, callback_group=self._cb)
        self.create_service(Trigger, "/xiaoqi/interrupt", self._interrupt_cb, callback_group=self._cb)

        gpio = self.get_parameter("button_gpio").get_parameter_value().integer_value
        use_kw = self.get_parameter("use_keyword_wake").get_parameter_value().bool_value
        self._wake = WakeGate(
            button_gpio=gpio,
            use_keyword=use_kw,
            on_wake=lambda src: self._spawn_turn(source=src),
            kws_model_dir=self.get_parameter("kws_model_dir").get_parameter_value().string_value,
            keywords_file=self.get_parameter("kws_keywords_file").get_parameter_value().string_value,
            score_threshold=self.get_parameter("kws_score_threshold").get_parameter_value().double_value,
            cooldown_ms=self.get_parameter("kws_cooldown_ms").get_parameter_value().integer_value,
            audio_device=None if in_dev == "default" else in_dev,
        )
        self._wake.start()

        self._set_state("Idle")
        self._set_emotion("idle")
        self.get_logger().info(f"agent_node 就绪 adapter_mode={mode}")

        if self.get_parameter("auto_demo").get_parameter_value().bool_value:
            self._spawn_turn(source="auto_demo", user_text=None, use_mic=False)

    def _set_state(self, state: str) -> None:
        self._state = state
        msg = String()
        msg.data = state
        self._state_pub.publish(msg)

    def _set_emotion(self, emotion: str) -> None:
        msg = String()
        msg.data = emotion
        self._emotion_pub.publish(msg)

    def _spawn_turn(
        self,
        source: str = "software",
        user_text: Optional[str] = None,
        use_mic: bool = True,
        speak: bool = True,
    ) -> None:
        threading.Thread(
            target=self._run_turn,
            kwargs={"source": source, "user_text": user_text, "use_mic": use_mic, "speak": speak},
            daemon=True,
        ).start()

    def _inject_cb(self, req: InjectText.Request, res: InjectText.Response):
        text = (req.text or "").strip()
        if not text:
            res.ok = False
            res.message = "文本为空"
            return res
        self._spawn_turn(source="inject", user_text=text, use_mic=False, speak=bool(req.speak))
        res.ok = True
        res.message = "已受理"
        return res

    def _start_listen_cb(self, _req: StartListen.Request, res: StartListen.Response):
        self._spawn_turn(source="start_listen", use_mic=True)
        res.ok = True
        res.message = "开始聆听"
        return res

    def _interrupt_cb(self, _req: Trigger.Request, res: Trigger.Response):
        self._cancel_listen.set()
        if self._stop_cli.wait_for_service(timeout_sec=0.5):
            self._stop_cli.call(Trigger.Request())
        self._set_state("Idle")
        self._set_emotion("idle")
        res.success = True
        res.message = "已打断"
        return res

    def _run_turn(
        self,
        source: str,
        user_text: Optional[str],
        use_mic: bool,
        speak: bool,
    ) -> None:
        if not self._busy.acquire(blocking=False):
            self.get_logger().warn(f"忙线，忽略来源 {source}")
            return
        self._wake.pause_keyword()
        try:
            self._cancel_listen.clear()
            self.get_logger().info(f"回合开始 source={source}")
            self._set_state("Listening")
            self._set_emotion("listen")

            if user_text is not None:
                text = user_text
            elif use_mic:
                pcm = self._capture.record_until_silence(
                    max_seconds=self._listen_max,
                    silence_ms=self._silence_ms,
                    cancel_event=self._cancel_listen,
                )
                if self._cancel_listen.is_set():
                    return
                text = self._asr.transcribe(pcm)
            else:
                text = self._asr.transcribe(b"")

            text = (text or "").strip()
            self.get_logger().info(f"用户: {text}")
            if not text:
                self._set_state("Idle")
                self._set_emotion("idle")
                return

            self._set_state("Thinking")
            self._set_emotion("think")
            messages = [{"role": "system", "content": self._system}]
            messages.extend(self._history[-6:])
            messages.append({"role": "user", "content": text})
            result = self._llm.chat(messages, TOOL_SCHEMAS)
            for call in result.tool_calls:
                self._dispatch_tool(call)

            reply = (result.text or "").strip()
            self._history.append({"role": "user", "content": text})
            self._history.append({"role": "assistant", "content": reply})
            self._history = self._history[-8:]

            if speak and reply:
                self._set_state("Speaking")
                self._set_emotion("speak")
                audio = self._tts.synthesize(reply)
                self._playback.play_wav_bytes(audio)
            self.get_logger().info(f"助手: {reply}")
        except Exception as exc:  # noqa: BLE001
            self.get_logger().error(f"回合失败: {exc}")
        finally:
            self._wake.resume_keyword()
            self._set_state("Idle")
            self._set_emotion("idle")
            self._busy.release()

    def _dispatch_tool(self, call: dict[str, Any]) -> None:
        name = call.get("name", "")
        args = call.get("arguments") or {}
        if name == "self.xiaoqi.stop":
            if self._stop_cli.wait_for_service(timeout_sec=2.0):
                self._stop_cli.call(Trigger.Request())
            return
        if name == "self.xiaoqi.get_status":
            if self._status_cli.wait_for_service(timeout_sec=2.0):
                self._status_cli.call(GetMotionStatus.Request())
            return
        if name == "self.xiaoqi.action":
            if not self._motion.wait_for_server(timeout_sec=5.0):
                self.get_logger().warn("perform_motion 不可用")
                return
            goal = PerformMotion.Goal()
            goal.action = str(args.get("action", "home"))
            goal.steps = int(args.get("steps", 3))
            goal.speed = int(args.get("speed", 700))
            goal.direction = int(args.get("direction", 1))
            goal.amount = int(args.get("amount", 30))
            goal.arm_swing = int(args.get("arm_swing", 50))
            # executor 已在 spin，这里用 future.result 等待即可
            send_fut = self._motion.send_goal_async(goal)
            goal_handle = send_fut.result(timeout=5.0)
            if goal_handle is None or not goal_handle.accepted:
                self.get_logger().warn(f"动作被拒绝: {goal.action}")
                return
            result_fut = goal_handle.get_result_async()
            result_fut.result(timeout=120.0)
            return
        self.get_logger().warn(f"未知工具: {name} args={json.dumps(args, ensure_ascii=False)}")


def main(args=None) -> None:
    rclpy.init(args=args)
    node = AgentNode()
    executor = MultiThreadedExecutor(num_threads=2)
    executor.add_node(node)
    try:
        executor.spin()
    finally:
        node._wake.stop()  # noqa: SLF001
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()
