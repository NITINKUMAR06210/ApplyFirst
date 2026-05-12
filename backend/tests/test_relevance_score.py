from app.services.relevance_score import score_against_profile


def test_relevance_positive_overlap():
    profile = {"skills": ["Python", "AWS", "React"], "summary": "Backend engineer"}
    s = score_against_profile("Senior Python Engineer", "We need Python, AWS, and REST APIs.", profile)
    assert s > 0.1


def test_relevance_empty_profile():
    s = score_against_profile("Any title", "Any description", None)
    assert s == 0.0
