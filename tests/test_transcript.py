from autopodcast.transcript import layout_units, build_srt, build_vtt, build_chapters, SpokenUnit


def test_layout_accounts_for_crossfade():
    units = layout_units([("a", "一", 2.0), ("a", "二", 2.0)], crossfade_s=0.15)
    assert units[0].start == 0.0 and units[0].end == 2.0
    # 第二段起點 = 2.0 - 0.15
    assert abs(units[1].start - 1.85) < 1e-6
    assert abs(units[1].end - 3.85) < 1e-6


def test_srt_format():
    units = [SpokenUnit("main", "你好", 0.0, 1.5)]
    srt = build_srt(units)
    assert "1\n00:00:00,000 --> 00:00:01,500\n你好" in srt


def test_vtt_header_and_format():
    units = [SpokenUnit("main", "你好", 0.0, 1.5)]
    vtt = build_vtt(units)
    assert vtt.startswith("WEBVTT")
    assert "00:00:00.000 --> 00:00:01.500\n你好" in vtt


def test_ts_hours():
    units = [SpokenUnit("main", "x", 3661.0, 3662.0)]  # 1:01:01
    assert "01:01:01,000" in build_srt(units)


def test_chapters_one_per_role_change():
    units = [
        SpokenUnit("cold_open", "a", 0.0, 1.0),
        SpokenUnit("cold_open", "b", 1.0, 2.0),
        SpokenUnit("main", "c", 2.0, 3.0),
        SpokenUnit("outro", "d", 3.0, 4.0),
    ]
    ch = build_chapters(units, role_labels={"cold_open": "冷開場", "main": "主題", "outro": "收尾"})
    assert ch["version"] == "1.2.0"
    titles = [c["title"] for c in ch["chapters"]]
    assert titles == ["冷開場", "主題", "收尾"]
    assert ch["chapters"][1]["startTime"] == 2.0
