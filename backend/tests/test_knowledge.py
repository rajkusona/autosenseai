from app.services import knowledge as kb


def test_retrieval_finds_relevant_article():
    assert kb.search_kb("grinding noise when I brake")[0][0]["id"] == "kb-brake-grinding"
    assert kb.search_kb("engine temperature gauge in red and steam")[0][0]["id"] == "kb-overheating"


def test_irrelevant_query_returns_nothing():
    assert kb.search_kb("what is the best pizza topping") == []


def test_extract_codes():
    assert kb.extract_codes("I got p0300 and P0420, also p0300 again") == ["P0300", "P0420"]
