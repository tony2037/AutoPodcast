from autopodcast.text.normalize import normalize_codeswitch, expand_numbers

# 這些測 pron/hyphen 邏輯，關掉數字展開以隔離


def test_hyphen_between_alphanumerics_becomes_space():
    assert normalize_codeswitch("用 GPT-5 跑 F5-TTS", expand_nums=False) == "用 GPT 5 跑 F5 TTS"


def test_hyphen_in_chinese_context_untouched():
    assert normalize_codeswitch("這是——重點", expand_nums=False) == "這是——重點"


def test_pronunciation_map_applied_longest_first():
    pron = {"NVIDIA": "輝達", "GPU": "G P U"}
    assert normalize_codeswitch("NVIDIA 的 GPU", pron, expand_nums=False) == "輝達 的 G P U"


def test_pronunciation_map_longest_match_wins():
    pron = {"H100": "H 一百", "H1": "H 一"}
    assert normalize_codeswitch("跑在 H100 上", pron, expand_nums=False) == "跑在 H 一百 上"


def test_none_map_is_safe():
    assert normalize_codeswitch("純中文一句話", expand_nums=False) == "純中文一句話"


def test_expand_numbers_percent():
    # wetext 把百分比展開成中文唸法
    out = expand_numbers("年增 154%")
    assert "百分之" in out and "154" not in out


def test_normalize_full_pipeline_expands_numbers():
    out = normalize_codeswitch("營收年增 154%")
    assert "百分之" in out
