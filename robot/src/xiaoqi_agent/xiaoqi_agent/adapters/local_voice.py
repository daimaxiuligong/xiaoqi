# -*- coding: utf-8 -*-
"""本地超小 ASR / TTS。模型在每次调用内加载，用完释放，避免和对方同时常驻。"""

from __future__ import annotations

import gc
import glob
import os
import subprocess
import tempfile
import wave
from array import array


def _log(message: str) -> None:
    print(f"[local_voice] {message}", flush=True)


def _pcm16_to_float(pcm: bytes) -> list[float]:
    samples = array("h")
    usable = len(pcm) - (len(pcm) % 2)
    if usable <= 0:
        return []
    samples.frombytes(pcm[:usable])
    return [sample / 32768.0 for sample in samples]


def _first(model_dir: str, patterns: list[str]) -> str:
    for pattern in patterns:
        matches = sorted(glob.glob(os.path.join(model_dir, pattern)))
        if matches:
            return matches[0]
    raise RuntimeError(f"{model_dir} 缺少文件 {patterns}")


class SherpaZipformerSmallAsr:
    """streaming zipformer-small CTC int8。transcribe 内 load → 识别 → 释放。"""

    def __init__(self, model_dir: str, num_threads: int = 2) -> None:
        self.model_dir = model_dir
        self.num_threads = num_threads

    def transcribe(self, pcm16k_mono: bytes) -> str:
        if not self.model_dir or not os.path.isdir(self.model_dir):
            raise RuntimeError(f"ASR 模型目录不存在: {self.model_dir}")
        _log(f"ASR load {self.model_dir}")
        recognizer = None
        try:
            import sherpa_onnx  # type: ignore

            tokens = _first(self.model_dir, ["tokens.txt"])
            model = _first(self.model_dir, ["model.int8.onnx", "*int8*.onnx", "*.onnx"])
            recognizer = sherpa_onnx.OnlineRecognizer.from_zipformer2_ctc(
                tokens=tokens,
                model=model,
                num_threads=self.num_threads,
                sample_rate=16000,
                feature_dim=80,
                decoding_method="greedy_search",
            )
            stream = recognizer.create_stream()
            samples = _pcm16_to_float(pcm16k_mono)
            if samples:
                stream.accept_waveform(16000, samples)
            stream.accept_waveform(16000, [0.0] * 3200)
            stream.input_finished()
            while recognizer.is_ready(stream):
                recognizer.decode_stream(stream)
            result = recognizer.get_result(stream)
            if isinstance(result, str):
                return result.strip()
            return str(getattr(result, "text", result) or "").strip()
        finally:
            del recognizer
            gc.collect()
            _log("ASR unload")


class PiperXLowTts:
    """zh_CN-huayan-x_low。优先 piper 命令行，其次 piper Python 包。"""

    def __init__(self, model_path: str) -> None:
        self.model_path = model_path

    def synthesize(self, text: str) -> bytes:
        if not self.model_path or not os.path.isfile(self.model_path):
            raise RuntimeError(f"TTS 模型不存在: {self.model_path}")
        spoken = (text or "").strip() or "嗯"
        _log(f"TTS load {self.model_path}")
        try:
            wav = self._via_cli(spoken)
            if wav is None:
                wav = self._via_python(spoken)
            if not wav.startswith(b"RIFF"):
                raise RuntimeError("Piper 没有返回 WAV")
            return wav
        finally:
            gc.collect()
            _log("TTS unload")

    def _via_cli(self, text: str) -> bytes | None:
        fd, path = tempfile.mkstemp(suffix=".wav")
        os.close(fd)
        try:
            proc = subprocess.run(
                ["piper", "--model", self.model_path, "--output_file", path],
                input=text.encode("utf-8"),
                capture_output=True,
                check=False,
            )
            if proc.returncode != 0 or not os.path.isfile(path) or os.path.getsize(path) < 44:
                return None
            with open(path, "rb") as handle:
                return handle.read()
        except FileNotFoundError:
            return None
        finally:
            try:
                os.remove(path)
            except OSError:
                pass

    def _via_python(self, text: str) -> bytes:
        try:
            from piper.voice import PiperVoice  # type: ignore
        except ImportError as exc:
            raise RuntimeError("未找到 piper 命令，也未安装 piper Python 包") from exc
        voice = PiperVoice.load(self.model_path)
        fd, path = tempfile.mkstemp(suffix=".wav")
        os.close(fd)
        try:
            with wave.open(path, "wb") as wav_file:
                voice.synthesize(text, wav_file)
            with open(path, "rb") as handle:
                data = handle.read()
        finally:
            del voice
            try:
                os.remove(path)
            except OSError:
                pass
        return data
