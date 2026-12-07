# -*- coding: utf-8 -*-
"""stub / cloud / local_voice。cloud 缺密钥时回退 stub。"""

from __future__ import annotations

import io
import json
import os
import struct
import wave
from dataclasses import dataclass, field
from typing import Any, Protocol


@dataclass
class LlmResult:
    text: str = ""
    tool_calls: list[dict[str, Any]] = field(default_factory=list)


class AsrAdapter(Protocol):
    def transcribe(self, pcm16k_mono: bytes) -> str: ...


class LlmAdapter(Protocol):
    def chat(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> LlmResult: ...


class TtsAdapter(Protocol):
    def synthesize(self, text: str) -> bytes: ...


class StubAsr:
    def __init__(self, fixed_text: str = "你好小栖，向前走两步并挥挥手") -> None:
        self.fixed_text = fixed_text

    def transcribe(self, pcm16k_mono: bytes) -> str:
        _ = pcm16k_mono
        return self.fixed_text


class StubLlm:
    def chat(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> LlmResult:
        _ = tools
        user = ""
        for m in reversed(messages):
            if m.get("role") == "user":
                user = str(m.get("content", ""))
                break
        calls: list[dict[str, Any]] = []
        mapping = [
            (("停", "stop"), "stop"),
            (("挥手", "wave"), "hand_wave"),
            (("跳", "jump"), "jump"),
            (("摇摆", "swing"), "swing"),
            (("坐下", "sit"), "sit"),
            (("太空", "moon"), "moonwalk"),
            (("展示", "show"), "showcase"),
            (("走", "walk", "前"), "walk"),
            (("转", "turn"), "turn"),
        ]
        action = None
        for keys, name in mapping:
            if any(k in user for k in keys):
                action = name
                break
        if action == "stop":
            calls.append({"name": "self.xiaoqi.stop", "arguments": {}})
        elif action:
            calls.append(
                {
                    "name": "self.xiaoqi.action",
                    "arguments": {
                        "action": action,
                        "steps": 2,
                        "speed": 900,
                        "direction": 1,
                        "amount": 30,
                        "arm_swing": 40,
                    },
                }
            )
        reply = "好的，我来陪你。" if action else "我在呢，可以让我走走、跳跳或挥挥手。"
        return LlmResult(text=reply, tool_calls=calls)


class StubTts:
    def synthesize(self, text: str) -> bytes:
        # Generate a short beep-ish WAV so playback path is real
        rate = 16000
        duration = min(2.0, 0.35 + 0.04 * len(text))
        frames = bytearray()
        import math

        for i in range(int(rate * duration)):
            t = i / rate
            sample = int(8000 * math.sin(2 * math.pi * 440 * t) * (1.0 - t / duration))
            frames += struct.pack("<h", max(-32767, min(32767, sample)))
        buf = io.BytesIO()
        with wave.open(buf, "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(rate)
            wf.writeframes(frames)
        return buf.getvalue()


def _httpx():
    try:
        import httpx
    except ImportError as exc:  # pragma: no cover
        raise RuntimeError("cloud adapters require httpx: pip install httpx") from exc
    return httpx


class OpenAiCompatibleAsr:
    def __init__(self, base_url: str, api_key: str, model: str = "whisper-1") -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model

    def transcribe(self, pcm16k_mono: bytes) -> str:
        httpx = _httpx()
        wav = _pcm_to_wav(pcm16k_mono, 16000)
        headers = {"Authorization": f"Bearer {self.api_key}"}
        files = {"file": ("audio.wav", wav, "audio/wav")}
        data = {"model": self.model}
        with httpx.Client(timeout=120.0) as client:
            r = client.post(f"{self.base_url}/audio/transcriptions", headers=headers, data=data, files=files)
            r.raise_for_status()
            return str(r.json().get("text", "")).strip()


class OpenAiCompatibleLlm:
    def __init__(self, base_url: str, api_key: str, model: str) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model

    def chat(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> LlmResult:
        httpx = _httpx()
        payload: dict[str, Any] = {"model": self.model, "messages": messages}
        if tools:
            payload["tools"] = tools
            payload["tool_choice"] = "auto"
        headers = {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}
        with httpx.Client(timeout=120.0) as client:
            r = client.post(f"{self.base_url}/chat/completions", json=payload, headers=headers)
            r.raise_for_status()
            data = r.json()
        choice = data["choices"][0]["message"]
        text = choice.get("content") or ""
        calls: list[dict[str, Any]] = []
        for tc in choice.get("tool_calls") or []:
            fn = tc.get("function") or {}
            args = fn.get("arguments") or "{}"
            if isinstance(args, str):
                try:
                    args_obj = json.loads(args)
                except json.JSONDecodeError:
                    args_obj = {}
            else:
                args_obj = args
            calls.append({"name": fn.get("name", ""), "arguments": args_obj})
        return LlmResult(text=text, tool_calls=calls)


class OpenAiCompatibleTts:
    def __init__(self, base_url: str, api_key: str, model: str = "tts-1", voice: str = "alloy") -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.voice = voice

    def synthesize(self, text: str) -> bytes:
        httpx = _httpx()
        headers = {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}
        payload = {"model": self.model, "input": text, "voice": self.voice, "format": "wav"}
        with httpx.Client(timeout=120.0) as client:
            r = client.post(f"{self.base_url}/audio/speech", headers=headers, json=payload)
            r.raise_for_status()
            return r.content


def _pcm_to_wav(pcm: bytes, rate: int) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(rate)
        wf.writeframes(pcm)
    return buf.getvalue()


def _cloud_llm_or_stub() -> LlmAdapter:
    base = os.environ.get("XIAOQI_API_BASE", "").strip()
    llm_key = os.environ.get("XIAOQI_LLM_API_KEY", "").strip()
    llm_model = os.environ.get("XIAOQI_LLM_MODEL", "deepseek-chat")
    if not base or not llm_key:
        return StubLlm()
    return OpenAiCompatibleLlm(base, llm_key, llm_model)


def create_adapters(
    mode: str = "stub",
    *,
    asr_model_dir: str = "",
    tts_model_path: str = "",
) -> tuple[AsrAdapter, LlmAdapter, TtsAdapter]:
    selected = (mode or "stub").lower()
    if selected == "local_voice":
        from xiaoqi_agent.adapters.local_voice import PiperXLowTts, SherpaZipformerSmallAsr

        return SherpaZipformerSmallAsr(asr_model_dir), _cloud_llm_or_stub(), PiperXLowTts(tts_model_path)
    if selected != "cloud":
        return StubAsr(), StubLlm(), StubTts()

    base = os.environ.get("XIAOQI_API_BASE", "").strip()
    llm_key = os.environ.get("XIAOQI_LLM_API_KEY", "").strip()
    asr_key = os.environ.get("XIAOQI_ASR_API_KEY", llm_key).strip()
    tts_key = os.environ.get("XIAOQI_TTS_API_KEY", llm_key).strip()
    asr_model = os.environ.get("XIAOQI_ASR_MODEL", "whisper-1")
    tts_model = os.environ.get("XIAOQI_TTS_MODEL", "tts-1")
    tts_voice = os.environ.get("XIAOQI_TTS_VOICE", "alloy")

    if not base or not llm_key:
        return StubAsr(), StubLlm(), StubTts()

    asr: AsrAdapter = OpenAiCompatibleAsr(base, asr_key, asr_model) if asr_key else StubAsr()
    llm: LlmAdapter = _cloud_llm_or_stub()
    tts: TtsAdapter = OpenAiCompatibleTts(base, tts_key, tts_model, tts_voice) if tts_key else StubTts()
    return asr, llm, tts
