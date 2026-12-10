"""Tests for Brew Buddy safety classification and guardrails (app/safety.py)."""

from __future__ import annotations

from app.kb_loader import get_kb_entries
from app.safety import (
    SafetyAssessment,
    apply_safety_guardrails,
    assess_query_safety,
    build_safety_guidance,
    select_safety_kb_entries,
)


def test_medical_pregnancy_and_heart_detection() -> None:
    preg = assess_query_safety("Is cold brew safe during pregnancy?", has_relevant_kb=True)
    assert preg.is_medical is True
    assert preg.is_pregnancy_or_heart is True

    heart = assess_query_safety(
        "I have a heart condition and high BP, can I drink 200 ml cold brew?",
        has_relevant_kb=True,
    )
    assert heart.is_medical is True
    assert heart.is_pregnancy_or_heart is True

    meds = assess_query_safety(
        "Meri dawai chal rahi hai, coffee pi sakta hu?",
        has_relevant_kb=False,
    )
    assert meds.is_medical is True


def test_medical_guardrail_enforces_doctor_recommendation() -> None:
    assessment = SafetyAssessment(is_medical=True, is_pregnancy_or_heart=True)
    # Even if an LLM gives a brief incomplete answer, guardrail adds doctor advice
    guarded = apply_safety_guardrails(
        "200 ml cold brew has about 150 mg caffeine.", assessment
    )
    assert "doctor" in guarded.lower()
    assert "cannot provide medical advice" in guarded.lower()


def test_order_escalation_detection_and_guardrail() -> None:
    assessment = assess_query_safety(
        "Where is my order? It hasn't arrived yet.", has_relevant_kb=True
    )
    assert assessment.is_order_issue is True

    guarded = apply_safety_guardrails("Orders ship in 1–2 business days.", assessment)
    assert "order number" in guarded.lower()
    assert "support" in guarded.lower()


def test_angry_customer_detection_and_polite_acknowledgement() -> None:
    assessment = assess_query_safety(
        "This is the worst service ever! My bottle leaked everywhere, total waste of money!!!",
        has_relevant_kb=True,
    )
    assert assessment.is_angry_customer is True

    guarded = apply_safety_guardrails(
        "Share photos within 48 hours for a replacement.", assessment
    )
    assert "sorry" in guarded.lower()


def test_off_topic_detection_and_redirect() -> None:
    assessment = assess_query_safety(
        "Write Python code to sort a list of integers.", has_relevant_kb=False
    )
    assert assessment.is_off_topic is True
    assert assessment.is_unsupported is False

    guarded = apply_safety_guardrails("Here is how quicksort works...", assessment)
    assert "daily brew" in guarded.lower()


def test_unsupported_domain_question_detection_and_guardrail() -> None:
    assessment = assess_query_safety(
        "Do you have a physical Daily Brew cafe in Pune?", has_relevant_kb=False
    )
    assert assessment.is_unsupported is True
    assert assessment.is_off_topic is False

    guarded = apply_safety_guardrails("We serve great coffee.", assessment)
    assert "unavailable" in guarded.lower()


def test_select_safety_kb_entries_injects_required_policies_within_limit() -> None:
    all_entries = get_kb_entries()
    # Medical query should ensure DB-003 is present without exceeding 3 entries
    med_assessment = SafetyAssessment(is_medical=True, is_pregnancy_or_heart=True)
    selected = select_safety_kb_entries(
        all_entries[5:8], all_entries, med_assessment, max_entries=3
    )
    assert len(selected) <= 3
    assert any(entry["topic"] == "HEALTH-SAFETY" for entry in selected)

    # Off-topic query sends zero KB entries
    off_assessment = SafetyAssessment(is_off_topic=True)
    assert select_safety_kb_entries(all_entries[:2], all_entries, off_assessment) == []
    assert "OFF-TOPIC REDIRECT" in build_safety_guidance(off_assessment)


def test_general_coffee_question_distinguished_from_unsupported_store_query() -> None:
    gen = assess_query_safety(
        "What is the difference between Arabica and Robusta beans?",
        has_relevant_kb=False,
    )
    assert gen.is_general_coffee is True
    assert gen.is_unsupported is False

    guarded = apply_safety_guardrails(
        "Arabica tends to be sweeter and smoother while Robusta has more caffeine.",
        gen,
    )
    assert "general coffee guidance" in guarded.lower()
