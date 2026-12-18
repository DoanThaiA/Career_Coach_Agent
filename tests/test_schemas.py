from src.schemas.cv import CVInformation, parse_year_month, total_experience_months


def test_parse_year_month_formats():
    assert parse_year_month("2021-03") == (2021, 3)
    assert parse_year_month("03/2021") == (2021, 3)
    assert parse_year_month("2021") == (2021, 1)
    assert parse_year_month("garbage") is None
    assert parse_year_month(None) is None


def test_overlapping_jobs_are_not_double_counted():
    months = total_experience_months([("2020-01", "2022-01"), ("2021-06", "2023-01"), ("2024-01", "2024-07")])
    assert months == 36 + 6


def test_cv_yoe_and_normalisation(sample_cv):
    assert sample_cv.total_yoe == 3.0
    assert sample_cv.email == "a@example.com"
    assert "postgresql" in sample_cv.all_technologies()


def test_cv_minimal_payload_is_valid():
    cv = CVInformation.model_validate({"candidate_info": {"full_name": "B"}})
    assert cv.work_experience == [] and cv.total_yoe is None


def test_computed_yoe_not_in_llm_schema_or_dump(sample_cv):
    assert "total_yoe" not in str(CVInformation.model_json_schema())
    assert "total_yoe" not in sample_cv.model_dump()


def test_jd_normalisation(sample_jd):
    assert sample_jd.level == "senior"
    assert sample_jd.skills.preferred_technical_skills[0].weight == "nice_to_have"
    assert sample_jd.must_have_skill_names() == {"python", "kubernetes"}
    assert sample_jd.requires_degree
