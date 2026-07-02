from __future__ import annotations

_ENDERS = "。！？!?."
_CLAUSE = "，,、；;"


def _split_keep(text: str, delims: str) -> list[str]:
    """依 delims 切分，並保留分隔符在該段末尾。"""
    out, buf = [], ""
    for ch in text:
        buf += ch
        if ch in delims:
            out.append(buf)
            buf = ""
    if buf.strip():
        out.append(buf)
    return out


def chunk_text(text: str, max_chars: int = 180, min_chars: int = 12) -> list[str]:
    text = " ".join(text.split())
    if not text:
        return []

    # 1) 先切句子
    pieces = _split_keep(text, _ENDERS)

    # 2) 過長句子：先依從句切，仍過長則硬切
    norm: list[str] = []
    for p in pieces:
        if len(p) <= max_chars:
            norm.append(p)
            continue
        for c in _split_keep(p, _CLAUSE):
            if len(c) <= max_chars:
                norm.append(c)
            else:
                for i in range(0, len(c), max_chars):
                    norm.append(c[i:i + max_chars])

    # 3) 合併相鄰碎片，使每段 <= max_chars
    chunks: list[str] = []
    cur = ""
    for p in norm:
        if not cur:
            cur = p
        elif len(cur) + len(p) <= max_chars:
            cur += p
        else:
            chunks.append(cur)
            cur = p
    if cur:
        chunks.append(cur)

    # 4) 過短的尾段併入前一段
    if len(chunks) >= 2 and len(chunks[-1].strip()) < min_chars:
        chunks[-2] = chunks[-2] + chunks[-1]
        chunks.pop()

    # 5) 每段補句尾標點以穩定韻律
    fixed = []
    for c in chunks:
        c = c.strip()
        if c and c[-1] not in _ENDERS:
            c += "。"
        if c:
            fixed.append(c)
    return fixed
