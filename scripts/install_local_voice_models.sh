#!/usr/bin/env bash
# 下载 1GB 本地听说模型到 /opt/xiaoqi/models（不进 git）。
# KWS 常开 + zipformer-small ASR + Piper huayan x_low。
set -euo pipefail
ROOT="${XIAOQI_MODEL_ROOT:-/opt/xiaoqi/models}"
mkdir -p "$ROOT/piper"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

fetch() {
  local url="$1"
  local out="$2"
  echo "GET $url"
  curl -L --fail --retry 3 -o "$out" "$url"
}

echo "Installing voice models into $ROOT"

KWS_TGZ="$TMP/kws.tar.bz2"
fetch "https://github.com/k2-fsa/sherpa-onnx/releases/download/kws-models/sherpa-onnx-kws-zipformer-wenetspeech-3.3M-2024-01-01-mobile.tar.bz2" "$KWS_TGZ"
tar -xjf "$KWS_TGZ" -C "$TMP"
rm -rf "$ROOT/kws-wenetspeech-3.3M-mobile"
mv "$TMP"/sherpa-onnx-kws-zipformer-wenetspeech-3.3M-2024-01-01* "$ROOT/kws-wenetspeech-3.3M-mobile"

ASR_TGZ="$TMP/asr.tar.bz2"
fetch "https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/sherpa-onnx-streaming-zipformer-small-ctc-zh-int8-2025-04-01.tar.bz2" "$ASR_TGZ"
tar -xjf "$ASR_TGZ" -C "$TMP"
rm -rf "$ROOT/zipformer-small-ctc-zh-int8"
mv "$TMP"/sherpa-onnx-streaming-zipformer-small-ctc-zh-int8* "$ROOT/zipformer-small-ctc-zh-int8"

fetch "https://huggingface.co/rhasspy/piper-voices/resolve/main/zh/zh_CN/huayan/x_low/zh_CN-huayan-x_low.onnx" \
  "$ROOT/piper/zh_CN-huayan-x_low.onnx"
fetch "https://huggingface.co/rhasspy/piper-voices/resolve/main/zh/zh_CN/huayan/x_low/zh_CN-huayan-x_low.onnx.json" \
  "$ROOT/piper/zh_CN-huayan-x_low.onnx.json"

KEYWORDS="$ROOT/kws-wenetspeech-3.3M-mobile/keywords.txt"
printf '%s\n' 'xiǎo qī @小栖' > "$KEYWORDS"

echo "Disk:"
du -sh "$ROOT"/* || true
echo "Next:"
echo "  ros2 launch xiaoqi_bringup xiaoqi.launch.py mem_profile:=core adapter_mode:=local_voice backend:=onboard"
