from app.services.matching import compute_match


def _profile():
    return {
        "summary": "Backend engineer with Python and PostgreSQL experience.",
        "skills": ["Python", "FastAPI", "PostgreSQL", "Docker"],
        "experience": [{"title": "Backend Engineer", "bullets": ["Built REST APIs in Python"]}],
        "education": [{"degree": "B.Tech", "institution": "X"}],
        "projects": [{"name": "API Platform", "description": "Scaled APIs", "tech_stack": ["Python", "AWS"]}],
    }


def test_compute_match_includes_explainability_lists():
    result = compute_match(
        _profile(),
        "Backend Engineer",
        "Need Python, FastAPI, PostgreSQL, Docker, and REST APIs with 3 years experience.",
    )
    assert result.strengths
    assert result.improvement_suggestions
    assert 0.0 <= result.overall <= 1.0
