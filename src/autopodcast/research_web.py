"""免 API key 的網路素材蒐集（DuckDuckGo via ddgs）。best-effort：失敗回空字串。"""
from __future__ import annotations


def format_results(results: list[dict]) -> str:
    """把搜尋結果格式化成給 LLM 的素材文字（純函式，可測）。"""
    lines = []
    for r in results:
        title = r.get("title", "").strip()
        body = r.get("body", "").strip()
        href = r.get("href", "").strip()
        if not (title or body):
            continue
        lines.append(f"- 標題：{title}\n  摘要：{body}\n  來源：{href}")
    return "\n".join(lines)


def gather_material(queries: list[str], max_results: int = 5) -> str:
    """對每個 query 搜尋，彙整成素材文字。任何錯誤都吞掉回傳已得結果（或空字串）。"""
    all_results: list[dict] = []
    try:
        from ddgs import DDGS
    except Exception:
        return ""
    for q in queries:
        try:
            with DDGS() as ddgs:
                for r in ddgs.text(q, max_results=max_results):
                    all_results.append(r)
        except Exception:
            continue
    return format_results(all_results)
