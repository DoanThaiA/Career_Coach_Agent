"""MCP server exposing the interview agent as tools.

Run with: `python -m src.mcp_server`
"""

import json
from typing import Any

from mcp.server.fastmcp import FastMCP
from pydantic import ValidationError

from src.agents.interview_agent.service import InterviewSession, interview_service
from src.core.exceptions import public_message
from src.core.logger import get_logger
from src.schemas.cv import CVInformation
from src.schemas.jd import JDRequirements

logger = get_logger(__name__)

mcp = FastMCP("Interview Agent MCP")


def _ok(session: InterviewSession) -> str:
    return session.model_dump_json()


def _error(exc: Exception) -> str:
    logger.warning("MCP tool error: %s", exc)
    return json.dumps({"error": public_message(exc)}, ensure_ascii=False)


@mcp.tool()
async def start_interview_tool(cv_parsed: dict[str, Any], jd_parsed: dict[str, Any]) -> str:
    """Bắt đầu một phiên phỏng vấn mới với dữ liệu CV và JD đã phân tích.

    Returns: JSON gồm thread_id và câu hỏi đầu tiên.
    """
    try:
        cv = CVInformation.model_validate(cv_parsed)
        jd = JDRequirements.model_validate(jd_parsed)
    except ValidationError as exc:
        return json.dumps({"error": f"Dữ liệu CV/JD không hợp lệ: {exc}"}, ensure_ascii=False)
    try:
        return _ok(await interview_service.start(cv, jd))
    except Exception as exc:
        return _error(exc)


@mcp.tool()
async def answer_question_tool(thread_id: str, answer: str) -> str:
    """Gửi câu trả lời của ứng viên cho câu hỏi hiện tại.

    Returns: JSON chứa câu hỏi tiếp theo hoặc kết quả buổi phỏng vấn.
    """
    try:
        return _ok(await interview_service.answer(thread_id, answer))
    except Exception as exc:
        return _error(exc)


@mcp.tool()
async def get_interview_status_tool(thread_id: str) -> str:
    """Lấy trạng thái hiện tại của phiên phỏng vấn."""
    try:
        return _ok(await interview_service.status(thread_id))
    except Exception as exc:
        return _error(exc)


if __name__ == "__main__":
    mcp.run()
