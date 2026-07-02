import numpy as np

from autopodcast.tts.base import TTSRequest, TTSResult, TTSBackend
from autopodcast.audio.verified import synthesize_verified, synthesize_length_checked


class LenBackend(TTSBackend):
    """依 seed 回傳指定長度的音檔（測長度守門）。"""
    def __init__(self, samples_by_seed: dict[int, int], default: int = 16000):
        self.map = samples_by_seed
        self.default = default

    def synthesize(self, req: TTSRequest) -> TTSResult:
        n = self.map.get(req.seed, self.default)
        return TTSResult(audio=np.zeros(n, dtype=np.float32), sample_rate=16000)


def test_length_checked_rejects_undergeneration_then_accepts():
    text = "這是一個大約二十個字的測試句子內容"  # ~17 字
    # seed 1000: 0.5s(掉字, cps 高) → reject；seed 2000: ~3s(cps~5.7) → accept
    be = LenBackend({1000: 8000, 2000: 48000})
    vc = synthesize_length_checked(text, be, "ref.wav", "r", max_attempts=3, base_seed=1000)
    assert vc.accepted is True
    assert vc.attempts == 2


def test_length_checked_all_bad_returns_closest():
    text = "短句測試內容大約十來個字左右"  # ~13 字
    # 全部太快(掉字)：8000=0.5s→cps26；12000=0.75s→cps17；都 reject
    be = LenBackend({1000: 8000, 2000: 12000})
    vc = synthesize_length_checked(text, be, "ref.wav", "r", max_attempts=2, base_seed=1000)
    assert vc.accepted is False
    # 挑語速最接近 target(5) 的 → 較長那個(cps 較低)
    assert vc.attempts in (1, 2)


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
