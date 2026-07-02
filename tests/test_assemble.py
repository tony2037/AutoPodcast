import numpy as np
from autopodcast.audio.assemble import assemble


def _clip(sec, sr=16000):
    return (np.ones(int(sec * sr), dtype=np.float32) * 0.1, sr)


def test_inserts_pauses_and_tracks_time():
    clips = [_clip(1.0), _clip(1.0)]
    roles = ["a", "a"]  # 同段 → within_pause
    audio, sr, times = assemble(clips, roles, within_pause=(0.3, 0.3),
                                boundary_pause=(0.8, 0.8), edge_fade_ms=0, seed=1)
    # 兩個 1s clip + 0.3s 停頓 = 2.3s
    assert abs(len(audio) / sr - 2.3) < 0.01
    assert times[0] == (0.0, 1.0)
    assert times[1] == (1.3, 2.3)   # 第二段從 1.0+0.3 開始


def test_boundary_pause_longer_on_role_change():
    clips = [_clip(1.0), _clip(1.0)]
    roles = ["a", "b"]  # 跨段 → boundary_pause
    audio, sr, times = assemble(clips, roles, within_pause=(0.3, 0.3),
                                boundary_pause=(0.8, 0.8), edge_fade_ms=0, seed=1)
    assert abs(len(audio) / sr - 2.8) < 0.01
    assert times[1][0] == 1.8   # 1.0 + 0.8 邊界停頓


def test_first_clip_no_leading_pause():
    clips = [_clip(0.5)]
    audio, sr, times = assemble(clips, ["a"], edge_fade_ms=0)
    assert times[0][0] == 0.0
    assert abs(len(audio) / sr - 0.5) < 0.01
