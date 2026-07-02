from __future__ import annotations
import re

# 比對前正規化：只保留數字、英文字母、CJK；英文小寫；丟掉標點與空白。
# 這樣「你好，世界」與「你好世界」視為相同，標點/空白差異不計入錯誤。
_KEEP = re.compile(r"[0-9a-zA-Z一-鿿]")


def _norm(s: str) -> str:
    return "".join(_KEEP.findall(s.lower()))


def _levenshtein(a: str, b: str) -> int:
    if a == b:
        return 0
    if not a:
        return len(b)
    if not b:
        return len(a)
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(
                prev[j] + 1,        # deletion
                cur[j - 1] + 1,     # insertion
                prev[j - 1] + (ca != cb),  # substitution
            ))
        prev = cur
    return prev[-1]


def cer(ref: str, hyp: str) -> float:
    """字錯率 = 編輯距離 / 參考長度（正規化後）。0.0 = 完全一致。"""
    r, h = _norm(ref), _norm(hyp)
    if not r:
        return 0.0 if not h else 1.0
    return _levenshtein(r, h) / len(r)


def length_ratio(ref: str, hyp: str) -> float:
    """正規化後 hyp/ref 的字數比。>>1 代表過度生成/重複；<<1 代表吞字。"""
    r, h = _norm(ref), _norm(hyp)
    if not r:
        return 0.0
    return len(h) / len(r)
