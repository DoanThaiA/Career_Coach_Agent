"""LLM factories and robust structured-output generation."""

import asyncio
import json
import re
from functools import lru_cache

from langchain_cohere import ChatCohere
from langchain_core.runnables import RunnableConfig
from pydantic import BaseModel, ValidationError

from src.core.config import settings
from src.core.exceptions import LLMOutputError
from src.core.logger import get_logger

logger = get_logger(__name__)


_THINK_TAG_RE = re.compile(r"<think>.*?</think>", re.DOTALL)
_CODE_BLOCK_RE = re.compile(r"```(?:json)?\s*(.*?)\s*```", re.DOTALL)
_TRAILING_COMMA_RE = re.compile(r",\s*([}\]])")
_MAX_FEEDBACK_CHARS = 1500


# ══════════════════════════════════════════════
#  LLM factories
# ══════════════════════════════════════════════


def _build_llm(temperature: float, max_tokens: int) -> ChatCohere:
    if not settings.COHERE_API_KEY:
        raise RuntimeError("COHERE_API_KEY is not configured")
    return ChatCohere(
        cohere_api_key=settings.COHERE_API_KEY,
        model=settings.LLM_MODEL,
        temperature=temperature,
        max_tokens=max_tokens,
        timeout_seconds=settings.LLM_TIMEOUT_SECONDS,
    )


@lru_cache(maxsize=1)
def get_chat_llm() -> ChatCohere:
    """Conversational LLM (interview questions)."""
    return _build_llm(temperature=0.7, max_tokens=1024)


@lru_cache(maxsize=1)
def get_extraction_llm() -> ChatCohere:
    """Deterministic LLM for JSON extraction / scoring."""
    return _build_llm(temperature=0.1, max_tokens=settings.LLM_MAX_TOKENS)


@lru_cache(maxsize=1)
def get_evaluation_llm() -> ChatCohere:
    """Balanced LLM for qualitative feedback."""
    return _build_llm(temperature=0.3, max_tokens=2048)


# ══════════════════════════════════════════════
#  JSON parsing
# ══════════════════════════════════════════════


def schema_instruction(schema: type[BaseModel]) -> str:
    """Prompt suffix describing the expected JSON schema."""
    return (
        "\n\nTrả kết quả dưới dạng JSON hợp lệ theo schema sau. "
        "CHỈ trả pure JSON object, KHÔNG bọc trong ```json``` hay thêm text nào khác.\n"
        f"{json.dumps(schema.model_json_schema(), ensure_ascii=False)}"
    )


def _extract_json_object(text: str) -> str | None:
    """Return the first balanced `{...}` block (auto-closing a truncated one)."""
    start = text.find("{")
    if start == -1:
        return None

    depth = 0
    in_string = False
    escape = False
    for i in range(start, len(text)):
        char = text[i]
        if escape:
            escape = False
            continue
        if char == "\\":
            escape = True
            continue
        if char == '"':
            in_string = not in_string
            continue
        if in_string:
            continue
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return text[start : i + 1]

    if depth > 0:
        logger.warning("LLM JSON appears truncated, auto-closing %d brace(s)", depth)
        return text[start:] + "}" * depth
    return None


def _candidates(text: str) -> list[str]:
    candidates = [text]
    candidates.extend(m.group(1) for m in _CODE_BLOCK_RE.finditer(text))
    obj = _extract_json_object(text)
    if obj:
        candidates.append(obj)
    return candidates


def parse_llm_json[T: BaseModel](text: str, schema: type[T]) -> T:
    """Parse LLM output into `schema`, tolerating common formatting mistakes.

    Handles: <think> tags, ```json fences, surrounding prose, trailing commas and
    truncated objects. Raises `LLMOutputError` with the most informative error
    (schema validation errors are preferred over JSON syntax errors) so the
    message can be fed back to the LLM for self-correction.
    """
    if not text or not text.strip():
        raise LLMOutputError("LLM trả về response rỗng")

    text = _THINK_TAG_RE.sub("", text).strip()
    last_error: Exception | None = None

    for candidate in _candidates(text):
        for variant in (candidate, _TRAILING_COMMA_RE.sub(r"\1", candidate)):
            try:
                data = json.loads(variant, strict=False)
            except json.JSONDecodeError as exc:
                if not isinstance(last_error, ValidationError):
                    last_error = exc
                continue
            try:
                return schema.model_validate(data)
            except ValidationError as exc:
                last_error = exc

    raise LLMOutputError(f"Không thể parse output thành {schema.__name__}: {last_error}")


# ══════════════════════════════════════════════
#  Structured generation with self-correction
# ══════════════════════════════════════════════


async def generate_structured[T: BaseModel](
    llm: ChatCohere,
    prompt: str,
    schema: type[T],
    *,
    config: RunnableConfig | None = None,
    max_retries: int | None = None,
) -> T:
    """Call the LLM and parse its output into `schema`.

    - Transport errors are retried with exponential backoff.
    - Parse/validation errors are fed back to the LLM so it can fix its output.
    """
    attempts = max_retries or settings.LLM_MAX_RETRIES
    base_prompt = prompt + schema_instruction(schema)
    current_prompt = base_prompt
    last_error: Exception | None = None

    for attempt in range(1, attempts + 1):
        try:
            response = await llm.ainvoke(current_prompt, config=config)
        except Exception as exc:
            last_error = exc
            logger.warning("LLM call failed (attempt %d/%d): %s", attempt, attempts, exc)
            if attempt < attempts:
                await asyncio.sleep(2 ** (attempt - 1))
            continue

        raw = response.content if isinstance(response.content, str) else str(response.content)
        try:
            return parse_llm_json(raw, schema)
        except LLMOutputError as exc:
            last_error = exc
            logger.warning("Invalid %s output (attempt %d/%d): %s", schema.__name__, attempt, attempts, exc)
            current_prompt = (
                f"{base_prompt}\n\n[OUTPUT BỊ LỖI CỦA BẠN TRƯỚC ĐÓ]:\n{raw[:_MAX_FEEDBACK_CHARS]}"
                f"\n\n[HỆ THỐNG]: Output trước bị lỗi schema/format. Lỗi chi tiết: {exc.message}\n"
                "Hãy SỬA LẠI cho đúng. CHỈ trả về JSON hợp lệ, không kèm text giải thích."
            )

    logger.error("Giving up on %s after %d attempts", schema.__name__, attempts)
    if isinstance(last_error, LLMOutputError):
        raise last_error
    raise LLMOutputError(f"LLM không phản hồi sau {attempts} lần thử: {last_error}") from last_error


async def generate_text(llm: ChatCohere, prompt: str, *, config: RunnableConfig | None = None) -> str:
    """Plain text generation (used for interview questions)."""
    response = await llm.ainvoke(prompt, config=config)
    content = response.content if isinstance(response.content, str) else str(response.content)
    return content.strip()
