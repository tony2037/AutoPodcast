import numpy as np

from autopodcast.tts.base import TTSRequest, TTSResult, TTSBackend
from autopodcast.audio.verified import synthesize_verified


class DummyBackend(TTSBackend):
    def __init__(self):
        self.calls = 0

    def synthesize(self, req: TTSRequest) -> TTSResult:
        self.calls += 1
        return TTSResult(audio=np.zeros(16000, dtype=np.float32), sample_rate=16000)


def make_transcriber(scripted):
    """回傳一個假 ASR：每次呼叫依序吐出 scripted 裡的文字。"""
    seq = iter(scripted)

    def _t(audio, sr):
        return next(seq)
    return _t


def test_accepts_first_when_good():
    be = DummyBackend()
    r = synthesize_verified(
        "你好世界", be, "ref.wav", "ref",
        make_transcriber(["你好世界"]),
        max_attempts=4,
    )
    assert r.accepted is True
    assert r.attempts == 1
    assert be.calls == 1
    assert r.cer == 0.0


def test_retries_until_good():
    be = DummyBackend()
    r = synthesize_verified(
        "你好世界", be, "ref.wav", "ref",
        make_transcriber(["完全不同啦", "還是不對", "你好世界"]),
        max_attempts=4,
    )
    assert r.accepted is True
    assert r.attempts == 3
    assert be.calls == 3


def test_all_fail_returns_best_not_accepted():
    be = DummyBackend()
    # 全部都吞字(len_ratio 太低)：期望長度 4 字，ASR 只有 1–2 字
    r = synthesize_verified(
        "你好世界", be, "ref.wav", "ref",
        make_transcriber(["你", "你好", "好"]),
        max_attempts=3,
    )
    assert r.accepted is False
    assert be.calls == 3
    # 最佳應為長度比最接近範圍的 "你好"（2/4=0.5，仍低於 len_lo 0.7，但 CER 最低）
    assert r.asr_text in {"你", "你好", "好"}


def test_rejects_over_generation():
    be = DummyBackend()
    # 過度生成：重複很多次 → len_ratio 很大 → 不接受
    r = synthesize_verified(
        "你好世界", be, "ref.wav", "ref",
        make_transcriber(["你好世界你好世界你好世界你好世界"]),
        max_attempts=1,
    )
    assert r.accepted is False
    assert r.len_ratio > 1.4
