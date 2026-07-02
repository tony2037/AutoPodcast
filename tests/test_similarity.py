from autopodcast.text.similarity import cer, length_ratio


def test_identical_is_zero():
    assert cer("你好世界", "你好世界") == 0.0


def test_punctuation_and_space_ignored():
    assert cer("你好，世界！", "你好 世界") == 0.0


def test_english_case_insensitive():
    assert cer("GPU", "gpu") == 0.0


def test_one_substitution_in_four():
    assert cer("今天天氣", "今天天真") == 0.25


def test_empty_ref_empty_hyp():
    assert cer("", "") == 0.0


def test_empty_ref_nonempty_hyp():
    assert cer("", "多出來") == 1.0


def test_length_ratio_over_generation():
    # hyp 重複一倍 → ratio 約 2
    assert length_ratio("你好世界", "你好世界你好世界") == 2.0


def test_length_ratio_under_generation():
    assert length_ratio("你好世界", "你好") == 0.5
