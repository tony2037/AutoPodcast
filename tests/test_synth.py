import numpy as np

from autopodcast.config import load_show
from autopodcast.models import Segment
from autopodcast.tts.base import TTSRequest, TTSResult, TTSBackend
from autopodcast.synth import synthesize_transcript


class FakeBackend(TTSBackend):
    """回傳長度與文字成比例的靜音（16kHz）。"""
    def synthesize(self, req: TTSRequest) -> TTSResult:
        n = max(1600, len(req.text) * 1600)  # ~0.1s/字
        return TTSResult(audio=np.full(n, 0.01, dtype=np.float32), sample_rate=16000)


def test_synthesize_transcript_produces_audio_and_units():
    ctx = load_show("tech-invest")
    segs = [
        Segment(id=1, role="cold_open", text="歡迎回來，今天聊一個硬核主題。"),
        Segment(id=2, role="main", text="NVIDIA 的 GPU 需求還是遠大於供給，這很關鍵。"),
    ]
    # 假 ASR：直接回傳 chunk 文字（去標點），保證通過驗證
    def fake_asr(audio, sr):
        return "".join(ch for ch in fake_asr.current if ch not in "，。！？")
    fake_asr.current = ""

    # 包一層：合成前把當前 chunk 記給 fake_asr。改用 monkeypatch 太繞，
    # 這裡直接讓 fake_asr 回一個「長度合理且非空」的字串以通過 len 檢查即可。
    def asr(audio, sr):
        # 回傳與音長成比例的假字（長度比≈1）：每 0.1s 一字
        n_chars = max(1, int(len(audio) / sr / 0.1))
        return "字" * n_chars

    clips, units, results = synthesize_transcript(
        ctx, FakeBackend(), segs, asr, log=lambda m: None,
    )
    assert len(clips) == len(units) >= 2         # clips 對齊 units
    assert all(c[1] == 16000 for c in clips)     # sr
    assert all(u[2] > 0 for u in units)          # 每段有時長
    roles = {u[0] for u in units}
    assert roles == {"cold_open", "main"}


def test_synthesize_transcript_no_verify_mode():
    """transcribe_fn=None：每句只生一次，不在迴圈內 ASR。"""
    ctx = load_show("tech-invest")
    segs = [Segment(id=1, role="main", text="NVIDIA 的 GPU 需求很強，這很關鍵。")]
    clips, units, results = synthesize_transcript(
        ctx, FakeBackend(), segs, None, log=lambda m: None,
    )
    assert len(clips) == len(units) >= 1
    assert all(r.accepted for r in results)     # 純長度守門模式:FakeBackend 0.1s/字→cps10 通過
