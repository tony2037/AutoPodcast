"""客觀清晰度檢測：把合成音檔用 Whisper 轉回文字，與「餵給 TTS 的文字」比對算 CER。
用法：uv run python spikes/spike01/asr_check.py
CER 低 = 咬字清楚；length_ratio >>1 = 過度生成/重複；<<1 = 吞字。
（數字如 154% 會因模型內部 normalize 展開造成少量 benign CER；同時看 ASR 文字最準。）
"""
from __future__ import annotations
from pathlib import Path

import yaml

from autopodcast.text.normalize import normalize_codeswitch
from autopodcast.text.similarity import cer, length_ratio
from autopodcast.audio.asr import transcribe

HERE = Path(__file__).parent
OUT = HERE / "out"
pron = yaml.safe_load((HERE / "pronunciations.yaml").read_text())

CLARITY = "歡迎回來，今天我們聊 NVIDIA 最新的 GPU 財報。這一季資料中心營收年增大概 154%。"
EPISODE = (HERE / "sample_script_zh_en.txt").read_text().strip()
ULTIMATE = "歡迎回來，今天我們聊一個很硬核的主題：NVIDIA 最新的 GPU 財報。"

# 檔名 → 餵給 TTS 的原文
EXPECTED = {
    "clarity_0.5b_ts10_norm.wav": CLARITY,
    "clarity_0.5b_ts30_norm.wav": CLARITY,
    "clarity_0.5b_ts30_raw.wav": CLARITY,
    "clarity_2b_ts30_norm.wav": CLARITY,
    "episode_0.5b.wav": EPISODE,
    "episode_0.5b_chunked.wav": EPISODE,
    "episode.wav": EPISODE,
    "episode_ultimate_2b.wav": ULTIMATE,
}


def main() -> None:
    print(f"{'file':<28} {'CER':>6} {'len':>6}  ASR 文字")
    print("-" * 100)
    for fname, raw_expected in EXPECTED.items():
        p = OUT / fname
        if not p.exists():
            continue
        expected = normalize_codeswitch(raw_expected, pron)
        hyp = transcribe(str(p))
        c = cer(expected, hyp)
        lr = length_ratio(expected, hyp)
        flag = "  ⚠️過長" if lr > 1.3 else ("  ⚠️吞字" if lr < 0.7 else "")
        print(f"{fname:<28} {c:>6.2f} {lr:>6.2f}{flag}")
        print(f"    ASR: {hyp}")
    print("-" * 100)
    print("判讀：CER 越低越清楚；len(≈1 正常, >1.3 過度生成, <0.7 吞字)")


if __name__ == "__main__":
    main()
