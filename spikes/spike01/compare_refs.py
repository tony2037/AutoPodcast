"""客觀對比:舊 ref vs 新 ref,中英混合 chunk 各生成 N 次,比 CER + 英文術語辨識率。
用 AsrWorker(large-v3) 轉錄。用法:uv run python spikes/spike01/compare_refs.py [N]
"""
from __future__ import annotations
import re
import sys
import statistics as st

from autopodcast.tts.voxcpm_backend import VoxCPMBackend
from autopodcast.tts.base import TTSRequest
from autopodcast.text.normalize import normalize_codeswitch
from autopodcast.text.similarity import cer
from autopodcast.audio.asr_worker import AsrWorker

N = int(sys.argv[1]) if len(sys.argv) > 1 else 10

REFS = {
    "舊(含英文,16s)": ("voice/ref/ref_short.wav", open("voice/ref/ref_short_text.txt").read().strip()),
    "新(純中文,16s)": ("voice/ref/ref_new.wav", open("voice/ref/ref_new_text.txt").read().strip()),
}
CHUNKS = [
    "今天我們來聊 NVIDIA 最新的 GPU 財報。",
    "訓練用 HBM，推理用 SRAM，這才是重點。",
]


def terms(s):
    return re.findall(r"[A-Za-z]+", s)


def main():
    be = VoxCPMBackend(model_id="openbmb/VoxCPM-0.5B", default_timesteps=30,
                       retry_badcase=True, normalize=False)
    w = AsrWorker(model_size="large-v3")
    try:
        for chunk in CHUNKS:
            nt = normalize_codeswitch(chunk)
            want_terms = terms(chunk)
            print(f"\n{'='*70}\nchunk: {chunk}  英文術語={want_terms}\n{'='*70}", flush=True)
            for label, (rw, rt) in REFS.items():
                cers, recalls, samples = [], [], []
                for i in range(N):
                    r = be.synthesize(TTSRequest(text=nt, ref_wav_path=rw, ref_text=rt,
                                                 seed=100 + i, timesteps=30))
                    got = w.transcribe(r.audio, r.sample_rate)
                    cers.append(cer(nt, got))
                    got_low = got.lower()
                    recalls.append(sum(t.lower() in got_low for t in want_terms) / max(1, len(want_terms)))
                    if i < 3:
                        samples.append(got)
                print(f"  [{label}] CER 平均 {st.mean(cers):.2f}(±{st.pstdev(cers):.2f})  "
                      f"英文術語辨識率 {st.mean(recalls)*100:.0f}%", flush=True)
                for s in samples:
                    print(f"      例: {s}", flush=True)
    finally:
        w.close()


if __name__ == "__main__":
    main()
