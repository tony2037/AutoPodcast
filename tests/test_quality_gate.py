from autopodcast.config import load_show
from autopodcast.models import Transcript, Segment
from autopodcast.quality_gate import check_quality


def _tr(segments):
    return Transcript(show_id="tech-invest", episode_id="e", title_working="w",
                      segments=segments)


def test_passes_good_transcript():
    ctx = load_show("tech-invest")
    segs = [
        Segment(id=1, role="cold_open", text="一個反直覺的開場。"),
        Segment(id=2, role="main", text="今天聊 NVIDIA 的 GPU。"),
        Segment(id=3, role="outro", text="以上為個人觀點分享，非投資建議。"),
    ]
    r = check_quality(ctx, _tr(segs))
    assert r.passed, r.issues


def test_fails_missing_disclaimer():
    ctx = load_show("tech-invest")
    segs = [
        Segment(id=1, role="cold_open", text="開場。"),
        Segment(id=2, role="main", text="主題。"),
        Segment(id=3, role="outro", text="下次見。"),
    ]
    r = check_quality(ctx, _tr(segs))
    assert not r.passed
    assert any("免責" in i for i in r.issues)


def test_fails_too_few_segments():
    ctx = load_show("tech-invest")
    r = check_quality(ctx, _tr([Segment(id=1, role="main", text="非投資建議")]))
    assert not r.passed
    assert any("段數" in i for i in r.issues)


def test_fails_high_filler_density():
    ctx = load_show("tech-invest")
    # 大量禁語
    segs = [
        Segment(id=1, role="cold_open", text="讓我們深入探討讓我們深入探討"),
        Segment(id=2, role="main", text="眾所周知眾所周知毫無疑問"),
        Segment(id=3, role="outro", text="非投資建議"),
    ]
    r = check_quality(ctx, _tr(segs))
    assert not r.passed
    assert any("禁語" in i for i in r.issues)
