from __future__ import annotations
import re
from functools import lru_cache

_HYPHEN_BETWEEN_ALNUM = re.compile(r"(?<=[A-Za-z0-9])-(?=[A-Za-z0-9])")


@lru_cache(maxsize=1)
def _tn():
    from wetext import Normalizer
    return Normalizer(lang="zh", operator="tn")


def expand_numbers(text: str) -> str:
    """用 wetext 把數字/百分比/單位展開成中文唸法（154% → 百分之一百五十四）。
    失敗則原樣回傳（best-effort）。這樣可讓 TTS 的 normalize=False，文字與語音對齊，
    避免內建 retry_badcase 因長度比失準而誤判打轉。"""
    try:
        return _tn().normalize(text)
    except Exception:
        return text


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
