"""Structured CV schema."""

import re
from datetime import date

from pydantic import BaseModel, Field, PrivateAttr, field_validator, model_validator

from src.schemas.common import EmploymentType, LanguageProficiency, Proficiency, SkillCategory

_PRESENT_WORDS = {"present", "hiện tại", "now", "current", "nay", "đến nay"}


def parse_year_month(value: str | None) -> tuple[int, int] | None:
    """Parse 'YYYY-MM', 'MM/YYYY', 'YYYY' or 'present' into (year, month)."""
    if not value:
        return None
    value = value.strip().lower()
    if value in _PRESENT_WORDS:
        today = date.today()
        return today.year, today.month

    if match := re.search(r"\b(\d{4})[-/](\d{1,2})\b", value):
        year, month = int(match.group(1)), int(match.group(2))
    elif match := re.search(r"\b(\d{1,2})[-/](\d{4})\b", value):
        year, month = int(match.group(2)), int(match.group(1))
    elif match := re.search(r"\b(\d{4})\b", value):
        year, month = int(match.group(1)), 1
    else:
        return None
    return (year, month) if 1 <= month <= 12 else (year, 1)


def total_experience_months(periods: list[tuple[str | None, str | None]]) -> int:
    """Sum work periods in months, merging overlaps to avoid double counting."""
    intervals = []
    for start, end in periods:
        s, e = parse_year_month(start), parse_year_month(end)
        if s and e:
            s_m, e_m = s[0] * 12 + s[1], e[0] * 12 + e[1]
            if s_m <= e_m:
                intervals.append((s_m, e_m))

    total = 0
    cur_start = cur_end = None
    for s, e in sorted(intervals):
        if cur_end is None or s > cur_end:
            if cur_end is not None:
                total += cur_end - cur_start
            cur_start, cur_end = s, e
        else:
            cur_end = max(cur_end, e)
    if cur_end is not None:
        total += cur_end - cur_start
    return total


class Location(BaseModel):
    city: str | None = Field(default=None, description="Thành phố")
    country: str | None = Field(default=None, description="Quốc gia")


class CandidateInfo(BaseModel):
    full_name: str = Field(description="Họ và tên ứng viên")
    email: str | None = Field(default=None, description="Email liên hệ")
    phone: str | None = Field(default=None, description="Số điện thoại")
    location: Location | None = Field(default=None, description="Địa điểm sinh sống/làm việc")
    linkedin_url: str | None = Field(default=None, description="Đường dẫn LinkedIn (URL)")
    portfolio_url: str | None = Field(default=None, description="Đường dẫn Portfolio/GitHub/Website (URL)")

    @field_validator("email")
    @classmethod
    def normalize_email(cls, v: str | None) -> str | None:
        return v.strip().lower() if v else v


class Summary(BaseModel):
    professional_title: str | None = Field(default=None, description="Chức danh chuyên môn chính")
    career_summary: str = Field(default="", description="Tóm tắt ngắn gọn (2-3 câu)")


class WorkExperience(BaseModel):
    company: str = Field(description="Tên công ty")
    job_title: str = Field(description="Chức danh công việc")
    start_date: str | None = Field(default=None, description="YYYY-MM hoặc YYYY")
    end_date: str | None = Field(default=None, description="YYYY-MM, YYYY hoặc 'present'")
    location: str | None = Field(default=None, description="Địa điểm làm việc")
    employment_type: EmploymentType | None = Field(default=None, description="Hình thức làm việc")
    responsibilities: list[str] = Field(default_factory=list, description="Nhiệm vụ, công việc chính")
    achievements: list[str] = Field(default_factory=list, description="Thành tựu có số liệu cụ thể")
    technologies_used: list[str] = Field(default_factory=list, description="Công nghệ/công cụ/framework đã dùng")


class Education(BaseModel):
    institution: str = Field(description="Trường/Cơ sở đào tạo")
    degree: str | None = Field(default=None, description="Bằng cấp")
    major: str | None = Field(default=None, description="Chuyên ngành")
    start_date: str | None = Field(default=None, description="Năm bắt đầu (YYYY)")
    end_date: str | None = Field(default=None, description="Năm kết thúc (YYYY)")
    gpa: str | None = Field(default=None, description="GPA nếu có")


class TechnicalSkill(BaseModel):
    name: str = Field(description="Tên kỹ năng/công nghệ")
    category: SkillCategory = Field(default="other", description="Phân loại kỹ năng")
    proficiency: Proficiency | None = Field(default=None, description="Mức độ thành thạo")

    @field_validator("name")
    @classmethod
    def strip_name(cls, v: str) -> str:
        return v.strip()


class Skills(BaseModel):
    technical_skills: list[TechnicalSkill] = Field(
        default_factory=list,
        description="Danh sách kỹ năng kỹ thuật (dạng phẳng, mỗi item có category riêng)",
    )
    soft_skills: list[str] = Field(default_factory=list, description="Danh sách kỹ năng mềm")

    @model_validator(mode="after")
    def dedup_skills(self) -> "Skills":
        """Deduplicate by (name, category), keeping proficiency if any duplicate has it."""
        seen: dict[tuple[str, str], TechnicalSkill] = {}
        for skill in self.technical_skills:
            key = (skill.name.lower(), skill.category)
            existing = seen.get(key)
            if existing is None:
                seen[key] = skill
            elif skill.proficiency and not existing.proficiency:
                existing.proficiency = skill.proficiency
        self.technical_skills = list(seen.values())
        return self


class Certification(BaseModel):
    name: str = Field(description="Tên chứng chỉ")
    issuer: str | None = Field(default=None, description="Tổ chức cấp")
    issue_date: str | None = Field(default=None, description="Ngày cấp (YYYY-MM hoặc YYYY)")
    expiry_date: str | None = Field(default=None, description="Ngày hết hạn")


class Language(BaseModel):
    language: str = Field(description="Tên ngôn ngữ")
    proficiency: LanguageProficiency | None = Field(default=None, description="Mức độ sử dụng")


class Project(BaseModel):
    name: str = Field(description="Tên dự án")
    description: str | None = Field(default=None, description="Mô tả dự án")
    technologies: list[str] = Field(default_factory=list, description="Công nghệ sử dụng")
    role: str | None = Field(default=None, description="Vai trò đảm nhiệm")
    url: str | None = Field(default=None, description="Link demo/GitHub")


class CVInformation(BaseModel):
    candidate_info: CandidateInfo = Field(description="Thông tin cá nhân")
    summary: Summary | None = Field(default=None, description="Tóm tắt")
    work_experience: list[WorkExperience] = Field(default_factory=list, description="Kinh nghiệm làm việc")
    education: list[Education] = Field(default_factory=list, description="Học vấn")
    skills: Skills | None = Field(default=None, description="Kỹ năng chuyên môn & kỹ năng mềm")
    certifications: list[Certification] = Field(default_factory=list, description="Chứng chỉ")
    languages: list[Language] = Field(default_factory=list, description="Ngoại ngữ")
    projects: list[Project] = Field(default_factory=list, description="Dự án cá nhân/thực tế")

    # Computed from work_experience: not part of the LLM schema and never persisted.
    _total_yoe: float | None = PrivateAttr(default=None)

    def model_post_init(self, __context) -> None:
        months = total_experience_months([(w.start_date, w.end_date) for w in self.work_experience])
        self._total_yoe = round(months / 12, 1) if months > 0 else None

    @property
    def full_name(self) -> str | None:
        return self.candidate_info.full_name

    @property
    def email(self) -> str | None:
        return self.candidate_info.email

    @property
    def phone(self) -> str | None:
        return self.candidate_info.phone

    @property
    def total_yoe(self) -> float | None:
        return self._total_yoe

    def all_technologies(self) -> set[str]:
        """Every technology mentioned anywhere in the CV, lowercased."""
        techs: set[str] = set()
        if self.skills:
            techs.update(s.name for s in self.skills.technical_skills)
        for job in self.work_experience:
            techs.update(job.technologies_used)
        for proj in self.projects:
            techs.update(proj.technologies)
        return {t.strip().lower() for t in techs if t and t.strip()}
