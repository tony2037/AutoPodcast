"""各 agent 的 artifact schema（Pydantic）。schema 即檔案格式即型別。"""
from __future__ import annotations
from typing import Literal

from pydantic import BaseModel, Field


# --- research ---
class ResearchPoint(BaseModel):
    claim: str = Field(description="一個具體論點/事實")
    detail: str = Field(description="說明與數字")
    source_url: str = Field(default="", description="來源連結（若有）")


class ResearchOutput(BaseModel):
    topic_title: str = Field(description="今日選題（一句）")
    hook: str = Field(description="一句反直覺或帶數字的開場鉤子")
    summary: str = Field(description="這個主題的兩三句摘要")
    points: list[ResearchPoint] = Field(description="3–5 個支撐論點")
    sources: list[str] = Field(default_factory=list, description="參考來源 URL 清單")


# --- factcheck ---
class FactNote(BaseModel):
    claim: str
    status: Literal["ok", "uncertain", "wrong"]
    comment: str = ""


class FactCheckReport(BaseModel):
    safe_to_use: bool = Field(description="整體是否可安全使用")
    disclaimer_needed: bool = True
    notes: list[FactNote] = Field(default_factory=list)


# --- outline ---
class OutlineSegment(BaseModel):
    type: str                      # cold_open / chit_chat / main / investment / opinion / qa / ad_slot / outro
    label: str
    beat: str = Field(description="這段要講的重點（1–3 句指引，給 script agent）")


class Outline(BaseModel):
    segments: list[OutlineSegment]


# --- script（LLM 產出 draft，pipeline 再包成完整 Transcript）---
class Segment(BaseModel):
    id: int
    role: str                       # 對應 outline 的 type
    type: str = "content"           # content | ad
    speaker: str = "tony"
    text: str


class ScriptDraft(BaseModel):
    title_working: str
    segments: list[Segment]


class Transcript(BaseModel):
    show_id: str
    episode_id: str
    title_working: str
    segments: list[Segment]
    ai_disclosure: str = ""
    approved: bool = False


# --- metadata ---
class EpisodeMetadata(BaseModel):
    title: str = Field(description="集數標題，<60 字，關鍵字前置")
    description: str = Field(description="描述，前120字最關鍵")
    shownotes_html: str = Field(description="HTML shownotes")
    tags: list[str] = Field(default_factory=list)
