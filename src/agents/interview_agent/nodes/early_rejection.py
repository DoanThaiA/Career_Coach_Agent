from langchain_core.messages import AIMessage

from src.agents.interview_agent.state import InterviewState
from src.core.logger import get_logger

logger = get_logger(__name__)

CANCELLED = "Cancelled"


async def early_rejection(state: InterviewState) -> dict:
    """Terminate the session when the planner could not start the interview."""
    errors = state.get("errors") or []
    reason = errors[0] if errors else "Lỗi không xác định từ hệ thống."
    logger.warning("Interview cancelled: %s", reason)

    message = (
        "Rất tiếc, hệ thống không thể bắt đầu buổi phỏng vấn. "
        f"Lý do: {reason}. Vui lòng kiểm tra lại tài liệu (CV/JD) và bắt đầu một phiên mới."
    )
    report = f"## BUỔI PHỎNG VẤN BỊ HỦY\n\n**Quyết định:** {CANCELLED} (Hủy bỏ)\n**Lý do:** {reason}\n"
    return {"messages": [AIMessage(content=message)], "final_decision": CANCELLED, "report": report}
