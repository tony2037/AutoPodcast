"""驗證完整合成路徑（與 pipeline 相同）：AsrWorker + synthesize_transcript + 隔離最終 ASR。
用來確認新門檻下 chunk 會 accept 且音檔乾淨，且量測整段耗時。"""
from __future__ import annotations
import sys
import time
from pathlib import Path
import soundfile as sf

from autopodcast.config import load_show
from autopodcast.models import Segment
from autopodcast.synth import synthesize_transcript
from autopodcast.tts.voxcpm_backend import VoxCPMBackend
from autopodcast.audio.asr_worker import AsrWorker
from autopodcast.audio.asr import transcribe_isolated
from autopodcast.text.similarity import cer, length_ratio
from autopodcast.text.normalize import normalize_codeswitch

HERE = Path(__file__).parent
SEGS = [
    Segment(id=1, role="cold_open", text="歡迎回來，我是 Tony。今天聊 NVIDIA 最新的 GPU 財報。"),
    Segment(id=2, role="main", text="資料中心營收年增大概 154%，需求還是遠大於供給。"),
    Segment(id=3, role="opinion", text="我自己的看法是，長期真正的護城河是 CUDA 這套軟體生態。"),
]


def main():
    ctx = load_show("tech-invest")
    model_id = sys.argv[1] if len(sys.argv) > 1 else "openbmb/VoxCPM-0.5B"
    print(f"[model] {model_id}")
    be = VoxCPMBackend(model_id=model_id, default_timesteps=30,
                       retry_badcase=False, normalize=False)
    w = AsrWorker(model_size="medium")
    t0 = time.time()
    try:
        audio, sr, units, results = synthesize_transcript(ctx, be, SEGS, w.transcribe, log=print)
    finally:
        w.close()
    out = HERE / "out" / "verify_worker.wav"
    out.parent.mkdir(exist_ok=True)
    sf.write(str(out), audio, sr)
    dt = time.time() - t0
    full_norm = normalize_codeswitch("".join(s.text for s in SEGS), ctx.pronunciations)
    final = transcribe_isolated(str(out), model_size="large-v3")
    print(f"\n接受 {sum(r.accepted for r in results)}/{len(results)}  音長 {len(audio)/sr:.1f}s  耗時 {dt:.0f}s")
    print(f"整段 CER {cer(full_norm, final):.2f}  長度比 {length_ratio(full_norm, final):.2f}")
    print(f"整段 ASR: {final}")
    print(f"輸出: {out}")


if __name__ == "__main__":
    main()
