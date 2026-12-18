"""Structured Job Description schema."""

from pydantic import BaseModel, Field, field_validator, model_validator

from src.schemas.common import DegreeLevel, LanguageProficiency, Proficiency, RemoteOption, SkillCategory, SkillWeight

_SENIORITY_ALIASES = {
    "engineer": "mid",
    "developer": "mid",
    "software engineer": "mid",
    "senior engineer": "senior",
    "senior developer": "senior",
    "lead engineer": "lead",
    "tech lead": "lead",
    "staff engineer": "senior",
    "principal": "senior",
}
_EMPLOYMENT_ALIASES = {
    "fulltime": "full-time",
    "full time": "full-time",
    "parttime": "part-time",
    "part time": "part-time",
    "freelancer": "freelance",
}


class Location(BaseModel):
    city: str | None = Field(default=None, description="Thành phố")
    country: str | None = Field(default=None, description="Quốc gia")
    remote_option: RemoteOption | None = Field(default=None, description="Tùy chọn làm việc")


class JobInfo(BaseModel):
    job_title: str = Field(description="Tên vị trí tuyển dụng")
    department: str | None = Field(default=None, description="Phòng ban")
    company_name: str | None = Field(default=None, description="Tên công ty")
    location: Location | None = Field(default=None, description="Địa điểm làm việc")
    employment_type: str | None = Field(
        default=None, description="Hình thức làm việc (full-time, part-time, contract, internship, freelance)"
    )
    seniority_level: str | None = Field(
        default=None, description="Cấp bậc: intern/junior/mid/senior/lead/manager/director"
    )

    @field_validator("seniority_level", mode="before")
    @classmethod
    def normalize_seniority(cls, v):
        if not v:
            return None
        v = str(v).lower().strip()
        return _SENIORITY_ALIASES.get(v, v)

    @field_validator("employment_type", mode="before")
    @classmethod
    def normalize_employment(cls, v):
        if not v:
            return None
        v = str(v).lower().strip()
        return _EMPLOYMENT_ALIASES.get(v, v)


class Summary(BaseModel):
    role_summary: str = Field(default="", description="Tóm tắt mô tả công việc 2-3 câu")


class ExperienceRequirements(BaseModel):
    min_years_experience_total: float | None = Field(default=None, description="Tổng số năm kinh nghiệm tối thiểu")
    min_years_experience_relevant: float | None = Field(
        default=None, description="Số năm kinh nghiệm liên quan trực tiếp tối thiểu"
    )
    required_industry_background: list[str] = Field(
        default_factory=list, description="Lĩnh vực/ngành nghề yêu cầu (vd: fintech, e-commerce)"
    )
    management_experience_required: bool = Field(default=False, description="Yêu cầu kinh nghiệm quản lý?")


class EducationRequirements(BaseModel):
    min_degree_level: DegreeLevel | None = Field(default=None, description="Bằng cấp tối thiểu")
    preferred_majors: list[str] = Field(default_factory=list, description="Các chuyên ngành ưu tiên")
    required: bool = Field(default=False, description="Bằng cấp có bắt buộc hay chỉ ưu tiên")


class RequiredSkill(BaseModel):
    name: str = Field(description="Tên kỹ năng/công nghệ")
    category: SkillCategory = Field(default="other", description="Phân loại kỹ năng")
    min_proficiency: Proficiency | None = Field(default=None, description="Mức độ thành thạo tối thiểu yêu cầu")
    min_years: float | None = Field(default=None, description="Số năm kinh nghiệm tối thiểu cho kỹ năng này")
    weight: SkillWeight = Field(
        default="important",
        description="must_have = bắt buộc (loại nếu thiếu) | important = rất quan trọng | nice_to_have = điểm cộng",
    )

    @field_validator("name")
    @classmethod
    def strip_name(cls, v: str) -> str:
        return v.strip()


class SkillsRequirement(BaseModel):
    required_technical_skills: list[RequiredSkill] = Field(
        default_factory=list, description="Kỹ năng kỹ thuật bắt buộc/quan trọng (weight = must_have | important)"
    )
    preferred_technical_skills: list[RequiredSkill] = Field(
        default_factory=list, description="Kỹ năng kỹ thuật ưu tiên, không bắt buộc (weight luôn = nice_to_have)"
    )
    required_soft_skills: list[str] = Field(default_factory=list, description="Kỹ năng mềm bắt buộc")

    @model_validator(mode="after")
    def dedup_and_normalize(self) -> "SkillsRequirement":
        for skill in self.preferred_technical_skills:
            skill.weight = "nice_to_have"

        def dedup(skills: list[RequiredSkill]) -> list[RequiredSkill]:
            seen: dict[tuple[str, str], RequiredSkill] = {}
            for s in skills:
                seen.setdefault((s.name.lower(), s.category), s)
            return list(seen.values())

        self.required_technical_skills = dedup(self.required_technical_skills)
        self.preferred_technical_skills = dedup(self.preferred_technical_skills)
        return self

    def all_skills(self) -> list[RequiredSkill]:
        return [*self.required_technical_skills, *self.preferred_technical_skills]

    def must_have_names(self) -> set[str]:
        return {s.name.lower() for s in self.required_technical_skills if s.weight == "must_have"}


class CertificationRequired(BaseModel):
    name: str = Field(description="Tên chứng chỉ")
    required: bool = Field(default=False, description="Bắt buộc phải có hay không")


class LanguageRequired(BaseModel):
    language: str = Field(description="Ngôn ngữ yêu cầu")
    min_proficiency: LanguageProficiency | None = Field(default=None, description="Mức độ tối thiểu")
    required: bool = Field(default=False, description="Bắt buộc phải có hay không")


class Qualifications(BaseModel):
    must_have: list[str] = Field(default_factory=list, description="Điều kiện bắt buộc khác (thiếu sẽ bị loại)")
    nice_to_have: list[str] = Field(default_factory=list, description="Điều kiện ưu tiên (điểm cộng)")


class SalaryRange(BaseModel):
    min: float | None = Field(default=None, description="Mức lương tối thiểu")
    max: float | None = Field(default=None, description="Mức lương tối đa")
    currency: str | None = Field(default=None, description="Đơn vị tiền tệ (VD: USD, VND)")


class Compensation(BaseModel):
    salary_range: SalaryRange | None = Field(default=None, description="Khoảng lương")
    benefits: list[str] = Field(default_factory=list, description="Danh sách phúc lợi, đãi ngộ")


class JDRequirements(BaseModel):
    job_info: JobInfo = Field(description="Thông tin chung về công việc")
    summary: Summary | None = Field(default=None, description="Tóm tắt công việc")
    experience_requirements: ExperienceRequirements | None = Field(default=None, description="Yêu cầu kinh nghiệm")
    education_requirements: EducationRequirements | None = Field(default=None, description="Yêu cầu bằng cấp")
    skills: SkillsRequirement = Field(default_factory=SkillsRequirement, description="Yêu cầu kỹ năng")
    certifications_required: list[CertificationRequired] = Field(default_factory=list, description="Yêu cầu chứng chỉ")
    languages_required: list[LanguageRequired] = Field(default_factory=list, description="Yêu cầu ngoại ngữ")
    responsibilities: list[str] = Field(default_factory=list, description="Trách nhiệm, công việc chính")
    qualifications: Qualifications | None = Field(default=None, description="Điều kiện cần/đủ khác")
    compensation: Compensation | None = Field(default=None, description="Thông tin lương thưởng, phúc lợi")

    @property
    def job_title(self) -> str:
        return self.job_info.job_title

    @property
    def level(self) -> str | None:
        return self.job_info.seniority_level

    @property
    def min_years_experience(self) -> float | None:
        return self.experience_requirements.min_years_experience_total if self.experience_requirements else None

    @property
    def requires_degree(self) -> bool:
        edu = self.education_requirements
        return bool(edu and edu.min_degree_level and edu.min_degree_level != "none")

    def all_required_skill_names(self) -> set[str]:
        return {s.name.lower() for s in self.skills.all_skills()}

    def must_have_skill_names(self) -> set[str]:
        return self.skills.must_have_names()
