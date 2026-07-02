"""獨立 ASR 子進程入口：只 import faster-whisper（避開 torchaudio/PyAV 的 libav 衝突）。
用法：python -m autopodcast.audio.asr_cli <wav_path> [model_size]
輸出：一行 JSON {"text": "..."}
"""
from __future__ import annotations
import json
import sys


def main() -> int:
    wav_path = sys.argv[1]
    model_size = sys.argv[2] if len(sys.argv) > 2 else "large-v3"
    import soundfile as sf
    from autopodcast.audio.asr import transcribe
    audio, sr = sf.read(wav_path, dtype="float32")
    text = transcribe(audio, model_size=model_size, sample_rate=sr)
    print(json.dumps({"text": text}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
