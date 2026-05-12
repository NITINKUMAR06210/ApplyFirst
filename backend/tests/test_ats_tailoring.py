from app.services.ats_tailoring import analyze_tailored_resume


def test_ats_analysis_reports_missing_keywords():
    jd = "Looking for React TypeScript engineer with testing, CI/CD, and accessibility experience."
    draft = "Built React dashboards and shipped TypeScript UI features."
    result = analyze_tailored_resume(jd, draft)
    assert 0.0 <= result.ats_score <= 1.0
    assert result.missing_keywords
    assert result.recommendations


def test_ats_analysis_detects_keyword_hits():
    jd = "Need Python FastAPI PostgreSQL Docker REST APIs."
    draft = "Python FastAPI REST APIs with PostgreSQL and Docker in production."
    result = analyze_tailored_resume(jd, draft)
    assert any(h.keyword in {"python", "fastapi", "postgresql"} for h in result.matched_keywords)
