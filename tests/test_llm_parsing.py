import pytest
from pydantic import BaseModel, Field

from src.core.exceptions import LLMOutputError
from src.core.llm import generate_structured, parse_llm_json
from tests.conftest import FakeLLM


class Item(BaseModel):
    name: str
    score: int = Field(ge=0, le=10)


@pytest.mark.parametrize(
    "raw",
    [
        '{"name": "a", "score": 3}',
        'Here you go:\n```json\n{"name": "a", "score": 3}\n```',
        '```\n{"name": "a", "score": 3,}\n```',
        '<think>reasoning {not json}</think>{"name": "a", "score": 3}',
        'Sure! {"name": "a", "score": 3} Hope this helps.',
        '{"name": "a", "score": 3',  # truncated
    ],
)
def test_parse_llm_json_tolerates_common_mistakes(raw):
    assert parse_llm_json(raw, Item) == Item(name="a", score=3)


def test_parse_llm_json_reports_validation_error():
    with pytest.raises(LLMOutputError) as exc_info:
        parse_llm_json('{"name": "a", "score": 42}', Item)
    assert "score" in exc_info.value.message


def test_parse_llm_json_rejects_empty():
    with pytest.raises(LLMOutputError):
        parse_llm_json("   ", Item)


async def test_generate_structured_self_corrects():
    outputs = iter(['{"name": "a", "score": 99}', '{"name": "a", "score": 9}'])
    fake = FakeLLM(lambda _: next(outputs))

    result = await generate_structured(fake, "prompt", Item, max_retries=3)

    assert result.score == 9
    assert len(fake.prompts) == 2
    # The second prompt contains the failed output and the error for self-correction.
    assert "99" in fake.prompts[1] and "score" in fake.prompts[1]


async def test_generate_structured_gives_up():
    fake = FakeLLM(lambda _: "not json at all")
    with pytest.raises(LLMOutputError):
        await generate_structured(fake, "prompt", Item, max_retries=2)
    assert len(fake.prompts) == 2
