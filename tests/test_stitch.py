import numpy as np
import pytest
from autopodcast.audio.stitch import stitch, peak_normalize


def test_stitch_crossfade_reduces_total_length_by_overlap():
    sr = 16000
    a = np.ones(sr, dtype=np.float32)       # 1s
    b = np.ones(sr, dtype=np.float32)        # 1s
    out, out_sr = stitch([(a, sr), (b, sr)], crossfade_s=0.15)
    k = int(0.15 * sr)
    assert out_sr == sr
    assert len(out) == len(a) + len(b) - k


def test_stitch_single_clip_unchanged():
    sr = 16000
    a = np.linspace(-0.5, 0.5, sr, dtype=np.float32)
    out, out_sr = stitch([(a, sr)])
    assert np.allclose(out, a)
    assert out_sr == sr


def test_stitch_sample_rate_mismatch_raises():
    with pytest.raises(ValueError):
        stitch([(np.zeros(10, np.float32), 16000),
                (np.zeros(10, np.float32), 24000)])


def test_peak_normalize_scales_to_target():
    audio = np.array([0.1, -0.2, 0.05], dtype=np.float32)
    out = peak_normalize(audio, peak_db=-1.0)
    target = 10 ** (-1.0 / 20.0)
    assert np.isclose(np.max(np.abs(out)), target, atol=1e-4)


def test_peak_normalize_silence_is_safe():
    audio = np.zeros(100, dtype=np.float32)
    out = peak_normalize(audio)
    assert np.max(np.abs(out)) == 0.0
