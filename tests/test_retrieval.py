"""Tests for BM25 and Hinglish-aware KB retrieval (app/retrieval.py)."""

from __future__ import annotations

import pytest

from app.retrieval import KBRetriever, retrieve_relevant_entries


@pytest.mark.parametrize(
    ("question", "expected_top_id"),
    [
        ("How should I store opened cold brew?", "DB-001"),
        ("What is the cold brew coffee to water ratio?", "DB-002"),
        ("How much caffeine is in 200 ml cold brew?", "DB-005"),
        ("Can I use code BREW10 for a discount?", "DB-012"),
        ("My bottle arrived broken and leaking, can I get a refund?", "DB-015"),
        ("Is your coffee vegan and sugar free?", "DB-017"),
    ],
)
def test_english_retrieval_relevance(question: str, expected_top_id: str) -> None:
    result = retrieve_relevant_entries(question, top_k=3)
    assert not result.is_low_relevance
    assert 1 <= len(result.results) <= 3
    assert result.results[0].entry["id"] == expected_top_id


@pytest.mark.parametrize(
    ("hinglish_question", "expected_ids"),
    [
        ("Cold brew fridge mein kitne din tak rakh sakte hain?", {"DB-001", "DB-008"}),
        ("Cold brew kaise banate hain paani ke saath?", {"DB-002", "DB-009"}),
        ("Mera order kab tak aayega?", {"DB-004"}),
        ("Pregnancy mein coffee pee sakte hain kya?", {"DB-003"}),
        ("Bottle toot gayi hai, paisa wapas milega?", {"DB-015"}),
        ("Kya COD aur UPI se payment kar sakte hain?", {"DB-014"}),
    ],
)
def test_hinglish_retrieval_support(
    hinglish_question: str, expected_ids: set[str]
) -> None:
    result = retrieve_relevant_entries(hinglish_question, top_k=3)
    assert not result.is_low_relevance
    retrieved_ids = {item.entry["id"] for item in result.results}
    assert retrieved_ids & expected_ids


def test_top_k_limit_is_enforced() -> None:
    retriever = KBRetriever()
    res_5 = retriever.search("cold brew storage brewing caffeine bottle", top_k=5)
    res_3 = retriever.search("cold brew storage brewing caffeine bottle", top_k=3)
    res_2 = retriever.search("cold brew storage brewing caffeine bottle", top_k=2)

    assert len(res_5.results) <= 5
    assert len(res_3.results) <= 3
    assert len(res_2.results) <= 2

    with pytest.raises(ValueError, match="top_k must be between 1 and 5"):
        retriever.search("cold brew", top_k=6)


def test_fuzzy_typo_and_benefit_retrieval() -> None:
    typo_res = retrieve_relevant_entries("How should I refridgerate cold brew?")
    assert not typo_res.is_low_relevance
    assert any(item.entry["id"] == "DB-001" for item in typo_res.results)

    benefit_res = retrieve_relevant_entries("What are the benefits of Daily Brew cold brew?")
    assert not benefit_res.is_low_relevance
    assert benefit_res.results[0].entry["id"] == "DB-019"


def test_low_relevance_question_returns_empty_results() -> None:
    result = retrieve_relevant_entries("Who won the IPL cricket final in 2024?")
    assert result.is_low_relevance is True
    assert result.results == ()
