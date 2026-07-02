from autopodcast.text.chunk import chunk_text, chunk_sentences


def test_empty_returns_empty():
    assert chunk_text("") == []
    assert chunk_text("   ") == []


def test_short_single_sentence_kept_and_terminated():
    out = chunk_text("今天聊 NVIDIA")
    assert out == ["今天聊 NVIDIA。"]


def test_each_chunk_within_max():
    text = "。".join(f"這是第{i}個句子內容還算普通長度" for i in range(30)) + "。"
    out = chunk_text(text, max_chars=40)
    assert out
    assert all(len(c) <= 40 + 12 for c in out)  # 允許尾段合併的輕微溢出


def test_over_long_single_clause_is_hard_split():
    text = "甲" * 500  # 無標點的超長段
    out = chunk_text(text, max_chars=100)
    assert all(len(c) <= 100 + 1 for c in out)  # +1 為補上的句號
    assert "".join(c.rstrip("。") for c in out) == "甲" * 500


def test_tiny_trailing_fragment_merged():
    out = chunk_text("完整的一句話內容在這裡。短", max_chars=40, min_chars=5)
    assert len(out) == 1  # "短" 太短，併入前段


def test_every_chunk_ends_with_terminator():
    out = chunk_text("第一句，還有一點，然後結束。接著第二句也結束。", max_chars=12)
    assert all(c[-1] in "。！？!?." for c in out)


# --- chunk_sentences：一句一段（VoxCPM 穩定性關鍵） ---

def test_sentences_one_per_chunk():
    out = chunk_sentences("第一句話。第二句話！第三句話？")
    assert out == ["第一句話。", "第二句話！", "第三句話？"]


def test_sentences_empty():
    assert chunk_sentences("") == []
    assert chunk_sentences("   ") == []


def test_sentences_terminator_appended():
    assert chunk_sentences("沒有句號的一句") == ["沒有句號的一句。"]


def test_sentences_overlong_split_by_clause():
    # 一個超長句（無句末標點、只有逗號）→ 依從句切，每段不超過 max_chars
    text = "，".join([f"子句{i}內容有點長度" for i in range(10)]) + "。"
    out = chunk_sentences(text, max_chars=30)
    assert all(len(c) <= 30 + 1 for c in out)
    # 內容保留（去掉補上的標點後）
    joined = "".join(c.rstrip("。，") for c in out)
    assert "子句0內容有點長度" in joined and "子句9內容有點長度" in joined


def test_sentences_tiny_merged_into_previous():
    # 過短的碎句併入前一句，避免對 TTS 丟極短輸入
    out = chunk_sentences("這是完整的一句話。好。", min_chars=4)
    assert out == ["這是完整的一句話。好。"]
