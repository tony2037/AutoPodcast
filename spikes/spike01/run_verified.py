"""Phase A 驗證：中等長度 chunk + ASR 自癒重生 → 是否產出完整又清楚的音檔。
用法：uv run python spikes/spike01/run_verified.py [model_id] [asr_model]
"""
from __future__ import annotations
import sys
import time
from pathlib import Path

import numpy as np
import soundfile as sf
import yaml

from autopodcast.text.normalize import normalize_codeswitch
from autopodcast.text.chunk import chunk_text
from autopodcast.text.similarity import cer, length_ratio
from autopodcast.audio.stitch import stitch, peak_normalize
from autopodcast.audio.asr import transcribe
from autopodcast.audio.verified import synthesize_verified
from autopodcast.tts.voxcpm_backend import VoxCPMBackend

HERE = Path(__file__).parent
REF_WAV = "voice/ref/ref.wav"
REF_TEXT = (
    "哈囉大家好，歡迎回到節目。我是 Tony，一個在 NVIDIA 寫程式的工程師。"
    "今天我們來聊一件事：為什麼這一波 AI 的浪潮，真正賺到錢的，不見得是做模型的那些人。"
)
SCRIPT = (
    "歡迎回來，我是 Tony。今天我們聊 NVIDIA 最新的 GPU 財報。"
    "資料中心營收年增大概 154%，需求還是遠大於供給。"
    "我自己的看法是，長期真正的護城河是 CUDA 這套軟體生態。"
)
MODEL_ID = sys.argv[1] if len(sys.argv) > 1 else "openbmb/VoxCPM-0.5B"
ASR_MODEL = sys.argv[2] if len(sys.argv) > 2 else "medium"


def _asr(audio, sr):
    return transcribe(audio, model_size=ASR_MODEL, sample_rate=sr)


def main() -> None:
    pron = yaml.safe_load((HERE / "pronunciations.yaml").read_text())
    norm = normalize_codeswitch(SCRIPT, pron)
    chunks_text = chunk_text(norm, max_chars=45, min_chars=16)
    print(f"[model] {MODEL_ID}  [asr] {ASR_MODEL}")
    print(f"[chunk] {len(chunks_text)} 段：")
    for i, s in enumerate(chunks_text):
        print(f"  {i} ({len(s)}字): {s}")
    print()

    be = VoxCPMBackend(model_id=MODEL_ID)   # retry_badcase 預設關

    t0 = time.time()
    results = []
    for i, s in enumerate(chunks_text):
        vc = synthesize_verified(
            s, be, REF_WAV, REF_TEXT, _asr,
            max_cer=0.30, len_lo=0.7, len_hi=1.4, max_attempts=3,
            base_seed=1000 + i * 7,
        )
        results.append(vc)
        mark = "✅" if vc.accepted else "❌"
        print(f"{mark} 段{i} attempts={vc.attempts} cer={vc.cer:.2f} len={vc.len_ratio:.2f}")
        print(f"    want: {s}")
        print(f"    got : {vc.asr_text}")

    audio, sr = stitch([(c.audio, c.sample_rate) for c in results], crossfade_s=0.15)
    audio = peak_normalize(audio)
    out = HERE / "out" / "verified.wav"
    sf.write(str(out), audio, sr)

    # 整體：讀回檔案(用 soundfile→ndarray，避開 av)再 ASR 一次
    full_audio, full_sr = sf.read(str(out), dtype="float32")
    full_asr = transcribe(full_audio, model_size=ASR_MODEL, sample_rate=full_sr)
    dt = time.time() - t0
    dur = len(audio) / sr
    print("\n===== 整體 =====")
    print(f"接受 {sum(c.accepted for c in results)}/{len(results)}  總重試 {sum(c.attempts for c in results)}")
    print(f"整段 CER {cer(norm, full_asr):.2f}  長度比 {length_ratio(norm, full_asr):.2f}  音長 {dur:.1f}s  耗時 {dt:.0f}s")
    print(f"整段 ASR: {full_asr}")
    print(f"輸出: {out}")


if __name__ == "__main__":
    main()
