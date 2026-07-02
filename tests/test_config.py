from autopodcast.config import load_show


def test_load_tech_invest_show():
    ctx = load_show("tech-invest")
    assert ctx.show_id == "tech-invest"
    assert ctx.show["title"]
    assert ctx.show["hosts"][0]["id"] == "tony"
    assert "NVIDIA" in ctx.soul
    assert "投資" in ctx.theme
    assert isinstance(ctx.pronunciations, dict)   # 目前留空（讓雙語模型唸原生英文）
    # network 共用設定
    assert ctx.network["tts"]["model_id"]
    assert ctx.network["llm"]["default_model"].startswith("us/aws/anthropic")


def test_ref_wav_path_absolute(tmp_path):
    ctx = load_show("tech-invest")
    assert "voice/ref/" in ctx.ref_wav and ctx.ref_wav.endswith(".wav")


def test_episode_dir_created():
    ctx = load_show("tech-invest")
    d = ctx.episode_dir("2099-01-01")
    assert d.exists() and d.name == "2099-01-01"
    d.rmdir()  # cleanup
