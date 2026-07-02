"""咬字清晰度 A/B：只用 prompt-only 乾淨模式，掃 model / inference_timesteps / normalize。
一句短句、不切段，隔離「合成清晰度」這個變因。
用法：uv run python spikes/spike01/run_clarity.py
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
TEXT = "歡迎回來，今天我們聊 NVIDIA 最新的 GPU 財報。這一季資料中心營收年增大概 154%。"
SEED = 20260702

# (label, model_id, inference_timesteps, normalize)
VARIANTS = [
    ("0.5b_ts10_norm",  "openbmb/VoxCPM-0.5B", 10, True),
    ("0.5b_ts30_norm",  "openbmb/VoxCPM-0.5B", 30, True),
    ("0.5b_ts30_raw",   "openbmb/VoxCPM-0.5B", 30, False),
    ("2b_ts30_norm",    "openbmb/VoxCPM2",     30, True),
]


def _seed():
    import random, torch
    random.seed(SEED); np.random.seed(SEED); torch.manual_seed(SEED)
    if torch.backends.mps.is_available():
        torch.mps.manual_seed(SEED)


def main() -> None:
    from voxcpm import VoxCPM
    pron = yaml.safe_load((HERE / "pronunciations.yaml").read_text())
    text = normalize_codeswitch(TEXT, pron)
    print(f"[text] {text}\n")

    out_dir = HERE / "out"
    out_dir.mkdir(exist_ok=True)

    # 依 model 分組載入，避免重複載模型
    by_model: dict[str, list] = {}
    for v in VARIANTS:
        by_model.setdefault(v[1], []).append(v)

    for model_id, variants in by_model.items():
        print(f"=== load {model_id} ===")
        model = VoxCPM.from_pretrained(model_id, load_denoiser=False)
        for label, _mid, ts, norm in variants:
            _seed()
            t0 = time.time()
            wav = model.generate(
                text=text,
                prompt_wav_path=REF_WAV,
                prompt_text=REF_TEXT,
                inference_timesteps=ts,
                normalize=norm,
            )
            dt = time.time() - t0
            audio = np.asarray(wav, dtype=np.float32).reshape(-1)
            dur = len(audio) / 16000
            out = out_dir / f"clarity_{label}.wav"
            sf.write(str(out), audio, 16000)
            print(f"[{label}] 音長 {dur:.1f}s / 合成 {dt:.0f}s (RTF {dt/max(dur,1e-6):.1f}) → {out.name}")
        del model


if __name__ == "__main__":
    main()
