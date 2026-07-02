from __future__ import annotations
import re

_HYPHEN_BETWEEN_ALNUM = re.compile(r"(?<=[A-Za-z0-9])-(?=[A-Za-z0-9])")


def normalize_codeswitch(text: str, pronunciations: dict[str, str] | None = None) -> str:
    """中英混合可唸化：
    1) 套用唸法對照（最長字串優先，避免子字串誤替換）。
    2) 英數之間的連字號轉空白（防 "-" 被讀成 minus/減）。
    後續數字/單位的完整 TN 交由 WeTextProcessing（SPIKE 後整合），此處保持輕量可測。
    """
    pronunciations = pronunciations or {}
    for term in sorted(pronunciations, key=len, reverse=True):
        text = text.replace(term, pronunciations[term])
    text = _HYPHEN_BETWEEN_ALNUM.sub(" ", text)
    return text
