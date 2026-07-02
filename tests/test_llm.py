import pytest
from pydantic import BaseModel

from autopodcast.llm.base import extract_json, parse_json, json_instruction, LLMError
from autopodcast.llm.stub import StubLLMClient


class Topic(BaseModel):
    title: str
    score: int


def test_extract_json_plain():
    assert extract_json('{"a": 1}') == '{"a": 1}'


def test_extract_json_with_fence():
    assert extract_json('```json\n{"a": 1}\n```') == '{"a": 1}'


def test_extract_json_with_surrounding_prose():
    out = extract_json('這是結果：\n{"title": "x", "score": 5}\n希望有幫助')
    assert out == '{"title": "x", "score": 5}'


def test_extract_json_missing_raises():
    with pytest.raises(LLMError):
        extract_json("完全沒有 JSON")


def test_parse_json_validates():
    t = parse_json('{"title": "GPU", "score": 9}', Topic)
    assert isinstance(t, Topic) and t.title == "GPU" and t.score == 9


def test_parse_json_bad_type_raises():
    with pytest.raises(LLMError):
        parse_json('{"title": "x", "score": "not-int"}', Topic)


def test_json_instruction_contains_schema():
    ins = json_instruction(Topic)
    assert "title" in ins and "score" in ins and "JSON" in ins


def test_stub_json_by_schema():
    stub = StubLLMClient(json_by_schema={Topic: [Topic(title="a", score=1)]})
    got = stub.complete_json("sys", "usr", Topic, model="m")
    assert got.title == "a"
    assert stub.calls == [("json", "m")]


def test_stub_text_queue():
    stub = StubLLMClient(text_queue=["hello"])
    assert stub.complete_text("s", "u") == "hello"
