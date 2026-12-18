from src.agents.evaluation_agent.state import EvaluationState
from src.core.logger import get_logger

logger = get_logger(__name__)


def validate_input(state: EvaluationState) -> dict:
    """Ensure both parsed CV and JD are present. `errors` uses an add-reducer, so only new errors are returned."""
    errors = []
    if not state.get("cv_parsed"):
        errors.append("Thiếu cv_parsed (schema CV)")
    if not state.get("jd_parsed"):
        errors.append("Thiếu jd_parsed (schema JD)")
    for err in errors:
        logger.warning(err)
    return {"errors": errors} if errors else {}
