"""Interview session orchestration, shared by the REST API and the MCP server."""

import asyncio
import uuid
from collections import defaultdict
from collections.abc import AsyncIterator
from typing import Any, Literal

from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.runnables import RunnableConfig
from pydantic import BaseModel, Field

from src.agents.interview_agent.graph import get_interview_graph
from src.agents.interview_agent.nodes.early_rejection import CANCELLED
from src.agents.interview_agent.state import InterviewState, initial_state
from src.core.exceptions import ConflictError, NotFoundError, public_message
from src.core.logger import get_logger
from src.core.monitoring import build_run_config
from src.schemas.cv import CVInformation
from src.schemas.jd import JDRequirements

logger = get_logger(__name__)

# Human-friendly labels for streamed progress events.
NODE_LABELS = {
    "interview_plan_node": "📋 Đang lập kế hoạch phỏng vấn…",
    "early_rejection_node": "❌ Dữ liệu không hợp lệ, kết thúc sớm.",
    "question_generator_node": "💬 Đang soạn câu hỏi…",
    "evidence_extractor_node": "🔍 Đang phân tích câu trả lời…",
    "scoring_engine_node": "📊 Đang chấm điểm…",
    "followup_decision_node": "🤔 Đang quyết định hỏi thêm…",
    "followup_generator_node": "💬 Đang soạn câu hỏi phụ…",
    "topic_completion_node": "✅ Đang chốt chủ đề…",
    "report_generator_node": "📝 Đang tổng hợp báo cáo…",
}

# Only stream tokens from nodes whose LLM output is meant for the candidate
# (JSON-producing nodes would otherwise leak raw JSON into the UI).
_TOKEN_STREAM_NODES = {"question_generator_node", "followup_generator_node"}


class InterviewSession(BaseModel):
    """Public view of an interview session."""

    thread_id: str
    status: Literal["interviewing", "completed", "error"] = Field(description="interviewing | completed | error")
    question: str | None = Field(default=None, description="Câu hỏi hiện tại (nếu đang phỏng vấn)")
    current_topic: str | None = Field(default=None, description="Chủ đề đang khai thác")
    topic_index: int | None = Field(default=None, description="Index chủ đề hiện tại (0-based)")
    total_topics: int | None = Field(default=None, description="Tổng số chủ đề")
    overall_score: float | None = Field(default=None, description="Điểm trung bình (thang 10) khi hoàn tất")
    final_decision: str | None = Field(default=None, description="Kết quả (Pass/Fail/Consider)")
    report: str | None = Field(default=None, description="Báo cáo phỏng vấn (Markdown)")
    error: str | None = Field(default=None, description="Thông báo lỗi nếu có")


def to_session(state: InterviewState, thread_id: str) -> InterviewSession:
    topics = state.get("topics", [])
    decision = state.get("final_decision")

    if decision == CANCELLED:
        return InterviewSession(
            thread_id=thread_id,
            status="error",
            error=state.get("report") or "Phỏng vấn bị hủy do lỗi dữ liệu đầu vào.",
        )
    if decision:
        return InterviewSession(
            thread_id=thread_id,
            status="completed",
            final_decision=decision,
            overall_score=state.get("overall_score"),
            report=state.get("report"),
            total_topics=len(topics),
        )

    idx = state.get("current_topic_index", 0)
    question = next((m.content for m in reversed(state.get("messages", [])) if isinstance(m, AIMessage)), None)
    return InterviewSession(
        thread_id=thread_id,
        status="interviewing",
        question=question,
        current_topic=topics[idx].get("topic_name") if idx < len(topics) else None,
        topic_index=idx,
        total_topics=len(topics),
    )


class InterviewService:
    def __init__(self) -> None:
        # Serialises answers per session within this process.
        self._locks: defaultdict[str, asyncio.Lock] = defaultdict(asyncio.Lock)

    @property
    def _graph(self):
        return get_interview_graph()

    @staticmethod
    def _config(thread_id: str) -> RunnableConfig:
        return build_run_config(session_id=thread_id, thread_id=thread_id)

    async def _get_state(self, thread_id: str) -> InterviewState:
        snapshot = await self._graph.aget_state(self._config(thread_id))
        if not snapshot or not snapshot.values:
            raise NotFoundError(f"Không tìm thấy phiên phỏng vấn: {thread_id}")
        return snapshot.values

    async def _record_answer(self, thread_id: str, answer: str) -> None:
        state = await self._get_state(thread_id)
        if state.get("final_decision"):
            raise ConflictError("Phiên phỏng vấn đã kết thúc")

        messages = state.get("messages", [])
        if messages and isinstance(messages[-1], HumanMessage):
            # A previous answer was recorded but processing failed (e.g. LLM outage).
            # Resume from the checkpoint instead of appending a duplicate answer.
            logger.warning("Session %s: resuming unprocessed answer", thread_id)
            return
        await self._graph.aupdate_state(self._config(thread_id), {"messages": [HumanMessage(content=answer)]})

    def _ensure_not_busy(self, thread_id: str) -> None:
        if self._locks[thread_id].locked():
            raise ConflictError("Câu trả lời trước đang được xử lý, vui lòng đợi")

    # ── Request / response ──

    async def start(self, cv: CVInformation, jd: JDRequirements) -> InterviewSession:
        thread_id = uuid.uuid4().hex
        result = await self._graph.ainvoke(initial_state(cv, jd), self._config(thread_id))
        logger.info("Interview session %s started", thread_id)
        return to_session(result, thread_id)

    async def answer(self, thread_id: str, answer: str) -> InterviewSession:
        self._ensure_not_busy(thread_id)
        async with self._locks[thread_id]:
            await self._record_answer(thread_id, answer)
            result = await self._graph.ainvoke(None, self._config(thread_id))
        return to_session(result, thread_id)

    async def status(self, thread_id: str) -> InterviewSession:
        return to_session(await self._get_state(thread_id), thread_id)

    # ── Streaming ──

    def start_stream(self, cv: CVInformation, jd: JDRequirements) -> AsyncIterator[dict[str, Any]]:
        thread_id = uuid.uuid4().hex
        return self._stream(thread_id, initial_state(cv, jd))

    async def answer_stream(self, thread_id: str, answer: str) -> AsyncIterator[dict[str, Any]]:
        """Validate eagerly (so the API can return 404/409), then stream."""
        self._ensure_not_busy(thread_id)
        state = await self._get_state(thread_id)
        if state.get("final_decision"):
            raise ConflictError("Phiên phỏng vấn đã kết thúc")
        return self._stream(thread_id, None, answer=answer)

    async def _stream(
        self, thread_id: str, graph_input: InterviewState | None, *, answer: str | None = None
    ) -> AsyncIterator[dict[str, Any]]:
        """Yield `{type, data}` events: node_start, llm_token, done, error."""
        config = self._config(thread_id)
        async with self._locks[thread_id]:
            try:
                if answer is not None:
                    await self._record_answer(thread_id, answer)

                async for event in self._graph.astream_events(graph_input, config, version="v2"):
                    kind, name = event["event"], event.get("name", "")
                    node = event.get("metadata", {}).get("langgraph_node")
                    if kind == "on_chain_start" and name in NODE_LABELS:
                        yield {"type": "node_start", "data": {"node": name, "label": NODE_LABELS[name]}}
                    elif kind == "on_chat_model_stream" and node in _TOKEN_STREAM_NODES:
                        chunk = event.get("data", {}).get("chunk")
                        if chunk is not None and chunk.content:
                            yield {"type": "llm_token", "data": {"token": chunk.content}}

                final_state = await self._get_state(thread_id)
                yield {"type": "done", "data": to_session(final_state, thread_id).model_dump()}
            except Exception as exc:
                logger.exception("Interview stream failed for session %s", thread_id)
                yield {"type": "error", "data": {"message": public_message(exc), "thread_id": thread_id}}


interview_service = InterviewService()
