"""診斷 0.5B 咬字：對各類短句逐一合成→ASR→CER，找出什麼 token 會糊。"""
from __future__ import annotations
import time
import numpy as np
from autopodcast.audio.asr import transcribe
from autopodcast.text.similarity import cer, length_ratio
from autopodcast.tts.voxcpm_backend import VoxCPMBackend
from autopodcast.tts.base import TTSRequest

REF_WAV = "voice/ref/ref.wav"
REF_TEXT = ("哈囉大家好，歡迎回到節目。我是 Tony，一個在 NVIDIA 寫程式的工程師。"
            "今天我們來聊一件事：為什麼這一波 AI 的浪潮，真正賺到錢的，不見得是做模型的那些人。")

PROBES = [
    ("純中文A", "今天我們來聊一個重要的主題。"),
    ("純中文B", "資料中心的需求還是遠大於供給。"),
    ("英文品牌", "今天我們來聊 NVIDIA 的財報。"),
    ("中文品牌", "今天我們來聊 輝達 的財報。"),
    ("英縮寫原樣", "這張 GPU 真的很貴。"),
    ("英縮寫拆字", "這張 G P U 真的很貴。"),
    ("縮寫中文", "這張 圖形處理器 真的很貴。"),
    ("數字百分比", "營收年增大概百分之七十三。"),
    ("阿拉伯數字", "營收年增大概 73%。"),
    ("英文名字", "我是 Tony，一個工程師。"),
]


def main():
    be = VoxCPMBackend(model_id="openbmb/VoxCPM-0.5B")  # retry_badcase 關
    print(f"{'label':<10}{'CER':>6}{'len':>6}  got")
    print("-" * 80)
    for label, text in PROBES:
        t0 = time.time()
        r = be.synthesize(TTSRequest(text=text, ref_wav_path=REF_WAV,
                                     ref_text=REF_TEXT, seed=42, timesteps=30))
        got = transcribe(r.audio, model_size="large-v3", sample_rate=r.sample_rate)
        c = cer(text, got)
        lr = length_ratio(text, got)
        print(f"{label:<10}{c:>6.2f}{lr:>6.2f}  {got}  ({time.time()-t0:.0f}s)")


if __name__ == "__main__":
    main()
