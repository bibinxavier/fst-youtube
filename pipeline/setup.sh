#!/usr/bin/env bash
# One-time setup per run: free neural voice (Kokoro, Apache-2.0) + browser automation.
set -e
cd "$(dirname "$0")"
pip install -q --break-system-packages kokoro-onnx soundfile playwright scipy pillow numpy 2>/dev/null || pip install -q kokoro-onnx soundfile playwright scipy pillow numpy
mkdir -p models
[ -f models/kokoro-v1.0.onnx ] || curl -sSL -o models/kokoro-v1.0.onnx https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.onnx
[ -f models/voices-v1.0.bin ] || curl -sSL -o models/voices-v1.0.bin https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin
command -v google-chrome >/dev/null || python3 -m playwright install chrome
command -v ffmpeg >/dev/null || echo "ffmpeg missing: install it"
echo "setup ok"
