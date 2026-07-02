from autopodcast.text.normalize import normalize_codeswitch


def test_hyphen_between_alphanumerics_becomes_space():
    # 避免 TTS 把 "-" 讀成「減 / minus」
    assert normalize_codeswitch("用 GPT-5 跑 F5-TTS") == "用 GPT 5 跑 F5 TTS"


def test_hyphen_in_chinese_context_untouched():
    # 中文破折號/連字號不在英數之間，不動
    assert normalize_codeswitch("這是——重點") == "這是——重點"


def test_pronunciation_map_applied_longest_first():
    pron = {"NVIDIA": "輝達", "GPU": "G P U"}
    assert normalize_codeswitch("NVIDIA 的 GPU", pron) == "輝達 的 G P U"


def test_pronunciation_map_longest_match_wins():
    pron = {"H100": "H 一百", "H1": "H 一"}
    assert normalize_codeswitch("跑在 H100 上", pron) == "跑在 H 一百 上"


def test_none_map_is_safe():
    assert normalize_codeswitch("純中文一句話") == "純中文一句話"
