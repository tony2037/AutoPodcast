"""SPIKE 01 runner：正規化 → 切段 → 逐段重錨合成 → 拼接 → peak 正規化 → 存檔。
用法：uv run python spikes/spike01/run_spike.py
前置：voice/ref/ref.wav 存在，且下方 REF_TEXT 為該音檔逐字內容。
"""
from __future__ import annotations
import os
import time
from pathlib import Path

import soundfile as sf
import yaml

from autopodcast.text.normalize import normalize_codeswitch
from autopodcast.text.chunk import chunk_text
from autopodcast.audio.stitch import stitch, peak_normalize
from autopodcast.tts.voxcpm_backend import VoxCPMBackend
from autopodcast.tts.base import TTSRequest

HERE = Path(__file__).parent
REF_WAV = "voice/ref/ref.wav"
# ref.wav 的逐字內容（Tony 照著念的稿）：
REF_TEXT = (
    "哈囉大家好，歡迎回到節目。我是 Tony，一個在 NVIDIA 寫程式的工程師。"
    "今天我們來聊一件事：為什麼這一波 AI 的浪潮，真正賺到錢的，不見得是做模型的那些人。"
    "你看，現在大家都在搶 GPU，一張 H100 貴得要命還常常缺貨；"
    "但講白了，真正的護城河其實是 CUDA 這一整套軟體生態。"
    "這就像淘金潮裡，最穩的生意從來不是挖金子，而是賣鏟子。"
    "所以從投資的角度，我只問一個問題：這家公司到底是在賺真錢，還是在燒未來？"
    "好，開場先聊到這，我們正式開始。"
)
SEED = 20260702
MODEL_ID = os.environ.get("VOXCPM_MODEL", "openbmb/VoxCPM2")
OUT_NAME = os.environ.get("SPIKE_OUT", "episode") + ".wav"
MAX_CHARS = int(os.environ.get("MAX_CHARS", "180"))
MIN_CHARS = int(os.environ.get("MIN_CHARS", "12"))


def main() -> None:
    if not Path(REF_WAV).exists():
        raise SystemExit(f"缺少參考音：{REF_WAV}（見 voice/ref/README.md）")
    print(f"[model] {MODEL_ID}")

    pron = yaml.safe_load((HERE / "pronunciations.yaml").read_text())
    script = (HERE / "sample_script_zh_en.txt").read_text().strip()

    norm = normalize_codeswitch(script, pron)
    chunks = chunk_text(norm, max_chars=MAX_CHARS, min_chars=MIN_CHARS)
    print(f"[chunk] {len(chunks)} 段：")
    for i, c in enumerate(chunks):
        print(f"  {i:02d} ({len(c):3d}字) {c}")

    be = VoxCPMBackend(model_id=MODEL_ID)
    clips, per_chunk = [], []
    t0 = time.time()
    for i, c in enumerate(chunks):
        s = time.time()
        r = be.synthesize(TTSRequest(text=c, ref_wav_path=REF_WAV,
                                     ref_text=REF_TEXT, seed=SEED))
        dt = time.time() - s
        dur = len(r.audio) / r.sample_rate
        per_chunk.append((dt, dur))
        clips.append((r.audio, r.sample_rate))
        print(f"[tts] 段 {i:02d}: 合成 {dt:.1f}s → 音長 {dur:.1f}s (RTF {dt/max(dur,1e-6):.2f})")

    audio, sr = stitch(clips, crossfade_s=0.15)
    audio = peak_normalize(audio, peak_db=-1.0)

    out_dir = HERE / "out"
    out_dir.mkdir(exist_ok=True)
    out_path = out_dir / OUT_NAME
    sf.write(str(out_path), audio, sr)

    total_dt = time.time() - t0
    total_dur = len(audio) / sr
    print("\n===== SPIKE 01 統計 =====")
    print(f"總音長 : {total_dur:.1f}s")
    print(f"總合成 : {total_dt:.1f}s（整體 RTF {total_dt/max(total_dur,1e-6):.2f}）")
    print(f"外推 12 分鐘一集約需：{total_dt/max(total_dur,1e-6)*720/60:.1f} 分鐘合成")
    print(f"輸出   : {out_path}")


if __name__ == "__main__":
    main()
