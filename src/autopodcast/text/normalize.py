from __future__ import annotations
import re
from functools import lru_cache

_HYPHEN_BETWEEN_ALNUM = re.compile(r"(?<=[A-Za-z0-9])-(?=[A-Za-z0-9])")


@lru_cache(maxsize=1)
def _tn():
    from wetext import Normalizer
    return Normalizer(lang="zh", operator="tn")


@lru_cache(maxsize=1)
def _s2tw():
    import opencc
    return opencc.OpenCC("s2tw")


def expand_numbers(text: str) -> str:
    """用 wetext 把數字/百分比/單位展開成中文唸法（154% → 百分之一百五十四），
    再用 opencc 轉繁體（wetext 輸出簡體，本節目為 zh-TW）。
    失敗則原樣回傳（best-effort）。搭配 TTS normalize=False，文字與語音對齊。"""
    try:
        out = _tn().normalize(text)
    except Exception:
        out = text
    try:
        out = _s2tw().convert(out)
    except Exception:
        pass
    return out


def normalize_codeswitch(text: str, pronunciations: dict[str, str] | None = None,
                         expand_nums: bool = True) -> str:
    """中英混合可唸化：
    1) 套用唸法對照（最長字串優先）。
    2) 英數之間連字號轉空白（防 "-" 讀成 minus）。
    3) wetext 展開數字/單位（可關）。
    """
    pronunciations = pronunciations or {}
    for term in sorted(pronunciations, key=len, reverse=True):
        text = text.replace(term, pronunciations[term])
    text = _HYPHEN_BETWEEN_ALNUM.sub(" ", text)
    if expand_nums:
        text = expand_numbers(text)
    return text
