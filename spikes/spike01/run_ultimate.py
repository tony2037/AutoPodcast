"""試 VoxCPM2 的進階克隆（reference_wav_path / ref_audio tokens）＝俗稱 Ultimate Cloning。
只合成一句話以控制時間（2B 在 MPS 上很慢）。
用法：uv run python spikes/spike01/run_ultimate.py
"""
from __future__ import annotations
import time
from pathlib import Path

import numpy as np
import soundfile as sf
import yaml

from autopodcast.text.normalize import normalize_codeswitch

HERE = Path(__file__).parent
REF_WAV = "voice/ref/ref.wav"
REF_TEXT = (
    "哈囉大家好，歡迎回到節目。我是 Tony，一個在 NVIDIA 寫程式的工程師。"
    "今天我們來聊一件事：為什麼這一波 AI 的浪潮，真正賺到錢的，不見得是做模型的那些人。"
)
TEXT = "歡迎回來，今天我們聊一個很硬核的主題：NVIDIA 最新的 GPU 財報。"
SEED = 20260702


def main() -> None:
    from voxcpm import VoxCPM
    import torch, random
    pron = yaml.safe_load((HERE / "pronunciations.yaml").read_text())
    text = normalize_codeswitch(TEXT, pron)
    print(f"[text] {text}")

    model = VoxCPM.from_pretrained("openbmb/VoxCPM2", load_denoiser=False)

    random.seed(SEED); np.random.seed(SEED); torch.manual_seed(SEED)
    if torch.backends.mps.is_available():
        torch.mps.manual_seed(SEED)

    t0 = time.time()
    # Ultimate Cloning：reference_wav_path（ref_audio tokens）＋ prompt（audio+text）三者齊上
    wav = model.generate(
        text=text,
        prompt_wav_path=REF_WAV,
        prompt_text=REF_TEXT,
        reference_wav_path=REF_WAV,
        normalize=True,
    )
    dt = time.time() - t0
    audio = np.asarray(wav, dtype=np.float32).reshape(-1)
    dur = len(audio) / 16000

    out = HERE / "out" / "episode_ultimate_2b.wav"
    sf.write(str(out), audio, 16000)
    print(f"[done] 音長 {dur:.1f}s / 合成 {dt:.1f}s (RTF {dt/max(dur,1e-6):.1f})")
    print(f"[out] {out}")


if __name__ == "__main__":
    main()
