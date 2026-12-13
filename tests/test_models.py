from research_agent.models import ResearchQuery, ResearchResult


def test_research_query_requires_minimum_topic_length():
    try:
        ResearchQuery(topic="AI")
    except Exception:
        assert True
    else:
        raise AssertionError("Expected short topics to be rejected")


def test_research_result_accepts_rich_metadata():
    result = ResearchResult(
        topic="Artificial intelligence",
        title="AI systems",
        source="JSONPlaceholder",
        summary="A useful summary",
        author="Ada",
        record_id=42,
    )
    assert result.topic == "Artificial intelligence"
    assert result.summary == "A useful summary"
    assert result.record_id == 42