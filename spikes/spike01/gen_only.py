"""只跑 TTS（不 import faster-whisper，隔離 av 衝突）：
0.5B + ts30 + retry_badcase=True + medium chunk，生成整段存 wav。"""
from __future__ import annotations
import sys, time
from pathlib import Path
import numpy as np
import soundfile as sf
import yaml

from autopodcast.text.normalize import normalize_codeswitch
from autopodcast.text.chunk import chunk_text
from autopodcast.audio.stitch import stitch, peak_normalize
from autopodcast.tts.voxcpm_backend import VoxCPMBackend
from autopodcast.tts.base import TTSRequest

HERE = Path(__file__).parent
REF_WAV = "voice/ref/ref.wav"
REF_TEXT = ("哈囉大家好，歡迎回到節目。我是 Tony，一個在 NVIDIA 寫程式的工程師。"
            "今天我們來聊一件事：為什麼這一波 AI 的浪潮，真正賺到錢的，不見得是做模型的那些人。")
SCRIPT = ("歡迎回來，我是 Tony。今天我們聊 NVIDIA 最新的 GPU 財報。"
          "資料中心營收年增大概 154%，需求還是遠大於供給。"
          "我自己的看法是，長期真正的護城河是 CUDA 這套軟體生態。")
MODEL = sys.argv[1] if len(sys.argv) > 1 else "openbmb/VoxCPM-0.5B"
OUT = HERE / "out" / (sys.argv[2] if len(sys.argv) > 2 else "gen_only.wav")


def main():
    pron = yaml.safe_load((HERE / "pronunciations.yaml").read_text())
    norm = normalize_codeswitch(SCRIPT, pron)
    chunks = chunk_text(norm, max_chars=45, min_chars=16)
    print(f"[model] {MODEL}  chunks={len(chunks)}", flush=True)
    be = VoxCPMBackend(model_id=MODEL, default_timesteps=30, retry_badcase=True, normalize=False)
    clips = []
    t0 = time.time()
    for i, c in enumerate(chunks):
        s = time.time()
        r = be.synthesize(TTSRequest(text=c, ref_wav_path=REF_WAV, ref_text=REF_TEXT,
                                     seed=100 + i, timesteps=30))
        dur = len(r.audio) / r.sample_rate
        clips.append((r.audio, r.sample_rate))
        print(f"  段{i}: 音長 {dur:.1f}s / {time.time()-s:.0f}s :: {c}", flush=True)
    audio, sr = stitch(clips, 0.15)
    audio = peak_normalize(audio)
    OUT.parent.mkdir(exist_ok=True)
    sf.write(str(OUT), audio, sr)
    print(f"[done] 總音長 {len(audio)/sr:.1f}s / {time.time()-t0:.0f}s → {OUT}", flush=True)


if __name__ == "__main__":
    main()
