from autopodcast.text.chunk import chunk_text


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
