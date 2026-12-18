from pydantic import ValidationError

from src.core.exceptions import InvalidInputError, NotFoundError
from src.database.mongodb import cv_repository, jd_repository
from src.schemas.cv import CVInformation
from src.schemas.jd import JDRequirements


async def load_cv(cv_id: str) -> CVInformation:
    doc = await cv_repository.get(cv_id)
    if not doc:
        raise NotFoundError(f"Không tìm thấy CV với ID: {cv_id}")
    try:
        return CVInformation.model_validate(doc)
    except ValidationError as exc:
        raise InvalidInputError(f"Dữ liệu CV trong DB không hợp lệ: {exc}") from exc


async def load_jd(jd_id: str) -> JDRequirements:
    doc = await jd_repository.get(jd_id)
    if not doc:
        raise NotFoundError(f"Không tìm thấy JD với ID: {jd_id}")
    try:
        return JDRequirements.model_validate(doc)
    except ValidationError as exc:
        raise InvalidInputError(f"Dữ liệu JD trong DB không hợp lệ: {exc}") from exc


async def load_cv_jd(cv_id: str, jd_id: str) -> tuple[CVInformation, JDRequirements]:
    return await load_cv(cv_id), await load_jd(jd_id)
