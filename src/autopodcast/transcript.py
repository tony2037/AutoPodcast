"""由「口說單元(每句)+時長」產生 SRT / VTT 字幕與 JSON 章節。
時間軸需考慮 crossfade 拼接造成的重疊。"""
from __future__ import annotations
from dataclasses import dataclass


@dataclass
class SpokenUnit:
    role: str
    text: str
    start: float   # 秒
    end: float


def layout_units(items: list[tuple[str, str, float]], crossfade_s: float = 0.15) -> list[SpokenUnit]:
    """items = [(role, text, duration_s), ...]（依播放順序）。
    考慮每個接點的 crossfade 重疊：第 i(>0) 段起點往前挪 i*crossfade。"""
    units: list[SpokenUnit] = []
    cursor = 0.0
    for i, (role, text, dur) in enumerate(items):
        start = cursor if i == 0 else cursor - crossfade_s
        end = start + dur
        units.append(SpokenUnit(role=role, text=text, start=max(0.0, start), end=max(0.0, end)))
        cursor = end
    return units


def _ts(sec: float, sep: str) -> str:
    if sec < 0:
        sec = 0.0
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = int(sec % 60)
    ms = int(round((sec - int(sec)) * 1000))
    if ms == 1000:
        s += 1
        ms = 0
    return f"{h:02d}:{m:02d}:{s:02d}{sep}{ms:03d}"


def build_srt(units: list[SpokenUnit]) -> str:
    lines = []
    for i, u in enumerate(units, 1):
        lines.append(str(i))
        lines.append(f"{_ts(u.start, ',')} --> {_ts(u.end, ',')}")
        lines.append(u.text)
        lines.append("")
    return "\n".join(lines).strip() + "\n"


def build_vtt(units: list[SpokenUnit]) -> str:
    lines = ["WEBVTT", ""]
    for u in units:
        lines.append(f"{_ts(u.start, '.')} --> {_ts(u.end, '.')}")
        lines.append(u.text)
        lines.append("")
    return "\n".join(lines).strip() + "\n"


def build_chapters(units: list[SpokenUnit], role_labels: dict[str, str] | None = None) -> dict:
    """每個 role 變化處開一個章節，起點為該 role 第一個 unit 的 start。"""
    role_labels = role_labels or {}
    chapters = []
    last_role = None
    for u in units:
        if u.role != last_role:
            chapters.append({"startTime": round(u.start, 2),
                             "title": role_labels.get(u.role, u.role)})
            last_role = u.role
    return {"version": "1.2.0", "chapters": chapters}
