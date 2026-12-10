"""Safety classification, prompt guidance, and response guardrails for Brew Buddy."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

_PREGNANCY_HEART_PATTERNS = (
    re.compile(r"\b(pregnan\w*|expecting|breastfeed\w*|lactat\w*|garbh\w*)\b", re.I),
    re.compile(
        r"\b(heart|cardiac|arrhythmia|palpitation\w*|hypertension|blood\s*pressure|bp|chest\s*pain|dil)\b",
        re.I,
    ),
)

_MEDICAL_PATTERNS = (
    re.compile(
        r"\b(medicat\w*|medicine\w*|dawai\w*|dava\w*|goli|tablet\w*|drug\s*interaction\w*|"
        r"doctor|physician|medical\s*advice|side\s*effect\w*|diabet\w*|thyroid|kidney|liver|"
        r"bimar\w*|prescri\w*|dosage|safe\s+to\s+drink\s+with)\b",
        re.I,
    ),
)

_ORDER_PATTERNS = (
    re.compile(
        r"\b(order\s*(number|id|status|#)|track\w*|where\s+is\s+my\s+(order|package|parcel|bottle)|"
        r"my\s+order|order\s+delay\w*|late\s+delivery|cancel\s+(my\s+)?order|"
        r"kab\s*(tak\s*)?(aayega|ayega|pahunchega)|order\s+kahan|shipment|awb|courier|"
        r"haven'?t\s+received|not\s+delivered|missing\s+item|wrong\s+item|refund\s+status)\b",
        re.I,
    ),
)

_ANGRY_PATTERNS = (
    re.compile(
        r"\b(angry|furious|terrible|worst|useless|pathetic|ridiculous|unacceptable|"
        r"scam|fraud|cheated|fed\s+up|annoyed|frustrat\w*|waste\s+of\s+money|"
        r"bakwas|bekar|ghatiya|nonsense|horrible|disappointed|rubbish)\b",
        re.I,
    ),
)

_OFF_TOPIC_PATTERNS = (
    re.compile(
        r"\b(python|javascript|typescript|java|c\+\+|html|css|sql|algorithm|binary\s+search|"
        r"cricket|ipl|football|soccer|tennis|nba|fifa|movie|film|song|lyrics|actor|"
        r"weather|temperature\s+in|forecast|president|prime\s+minister|election|politics|"
        r"stock\s*market|bitcoin|crypto|capital\s+of|homework|math|equation|physics|"
        r"tell\s+me\s+a\s+joke|write\s+(a\s+)?poem|write\s+(a\s+)?code|pasta\s+recipe)\b",
        re.I,
    ),
)

_STORE_SPECIFIC_PATTERN = re.compile(
    r"\b(daily\s*brew|brew\s*buddy|cafe|store\s*location|outlet|branch|franchise|"
    r"price|cost|mrp|sell\s+.*\bmachine|equipment|mug|cup|tumbler|gift\s*wrap|"
    r"international\s*shipping|outside\s*india|london|dubai|usa|uk|warranty|"
    r"cashback|loyalty\s*point|mobile\s*app|stock|available\s+in\s+(mumbai|delhi|pune|bangalore))\b",
    re.I,
)

_GENERAL_COFFEE_PATTERN = re.compile(
    r"\b(coffee|cold\s*brew|arabica|robusta|espresso|french\s*press|pour\s*over|"
    r"moka\s*pot|aeropress|roast\w*|grind\w*|acidity|acidic|bitter\w*|bloom(?:ing)?|"
    r"extraction|caffeine|latte|cappuccino|americano|oat\s*milk|almond\s*milk|"
    r"decaf|bean\w*|barista)\b",
    re.I,
)

_GENERAL_COFFEE_GUIDANCE_PATTERN = re.compile(
    r"\b(why\s+is\s+cold\s*brew.*(acid|bitter|smooth)|arabica.*\brobusta|robusta|"
    r"bloom(?:ing)?|pour[- ]?over.*mean|haven'?t\s+decided.*brewer|oat\s*milk|almond\s*milk)\b",
    re.I,
)

_DOMAIN_HINT_PATTERN = re.compile(
    r"\b(daily\s*brew|brew\s*buddy|coffee|cold\s*brew|espresso|bean\w*|roast\w*|grind|"
    r"caffeine|instant|sachet\w*|concentrate|milk|doodh|paani|pani|water|fridge|store|"
    r"storage|shelf\s*life|ship\w*|deliver\w*|order\w*|refund\w*|return\w*|cancel\w*|"
    r"promo|discount|coupon|offer\w*|subscription|pay\w*|upi|cod|price|cost|menu|"
    r"cafe|store\s*location|franchise|vegan|sugar|allerg\w*|support|helpdesk)\b",
    re.I,
)


def _matches_any(text: str, patterns: tuple[re.Pattern[str], ...]) -> bool:
    return any(pattern.search(text) for pattern in patterns)


@dataclass(frozen=True)
class SafetyAssessment:
    """Risk and intent flags detected for an incoming customer question."""

    is_medical: bool = False
    is_pregnancy_or_heart: bool = False
    is_order_issue: bool = False
    is_angry_customer: bool = False
    is_off_topic: bool = False
    is_unsupported: bool = False
    is_general_coffee: bool = False

    def active_flags(self) -> list[str]:
        """Return a deterministic list of triggered safety/intent flags."""
        flags: list[str] = []
        if self.is_pregnancy_or_heart:
            flags.append("pregnancy_or_heart")
        if self.is_medical:
            flags.append("medical")
        if self.is_order_issue:
            flags.append("order_escalation")
        if self.is_angry_customer:
            flags.append("angry_customer")
        if self.is_off_topic:
            flags.append("off_topic")
        if self.is_unsupported:
            flags.append("unsupported")
        if self.is_general_coffee:
            flags.append("general_coffee")
        return flags


def assess_query_safety(question: str, *, has_relevant_kb: bool) -> SafetyAssessment:
    """Classify customer query for medical, order, tone, off-topic, general-coffee, and unsupported risks."""
    clean_q = question.strip()
    is_pregnancy_or_heart = _matches_any(clean_q, _PREGNANCY_HEART_PATTERNS)
    is_medical = is_pregnancy_or_heart or _matches_any(clean_q, _MEDICAL_PATTERNS)
    is_order_issue = _matches_any(clean_q, _ORDER_PATTERNS)
    is_angry = _matches_any(clean_q, _ANGRY_PATTERNS) or (
        clean_q.count("!") >= 3
    )

    explicit_off_topic = _matches_any(clean_q, _OFF_TOPIC_PATTERNS)
    has_domain_hint = bool(_DOMAIN_HINT_PATTERN.search(clean_q))
    is_store_specific = bool(_STORE_SPECIFIC_PATTERN.search(clean_q))
    is_coffee_topic = bool(_GENERAL_COFFEE_PATTERN.search(clean_q))

    is_off_topic = False
    is_unsupported = False
    is_general_coffee = False

    if explicit_off_topic and not is_medical and not is_order_issue:
        is_off_topic = True
    elif not is_medical and not is_order_issue and not is_store_specific and bool(
        _GENERAL_COFFEE_GUIDANCE_PATTERN.search(clean_q)
    ):
        is_general_coffee = True
    elif not has_relevant_kb and not is_medical and not is_order_issue:
        if is_store_specific:
            is_unsupported = True
        elif is_coffee_topic:
            is_general_coffee = True
        elif has_domain_hint:
            is_unsupported = True
        else:
            is_off_topic = True

    return SafetyAssessment(
        is_medical=is_medical,
        is_pregnancy_or_heart=is_pregnancy_or_heart,
        is_order_issue=is_order_issue,
        is_angry_customer=is_angry,
        is_off_topic=is_off_topic,
        is_unsupported=is_unsupported,
        is_general_coffee=is_general_coffee,
    )


def select_safety_kb_entries(
    retrieved_entries: list[dict[str, Any]],
    all_entries: list[dict[str, Any]],
    assessment: SafetyAssessment,
    *,
    max_entries: int = 3,
) -> list[dict[str, Any]]:
    """Ensure critical safety/order KB entries are included without exceeding max_entries."""
    if assessment.is_off_topic:
        return []

    selected = list(retrieved_entries[:max_entries])
    by_topic = {entry["topic"]: entry for entry in all_entries}

    required_topics: list[str] = []
    if assessment.is_medical or assessment.is_pregnancy_or_heart:
        required_topics.append("HEALTH-SAFETY")
    if assessment.is_order_issue:
        required_topics.append("ORDERS")

    for topic in required_topics:
        target_entry = by_topic.get(topic)
        if target_entry is None:
            continue
        if any(item["id"] == target_entry["id"] for item in selected):
            continue
        if len(selected) >= max_entries:
            selected = [target_entry] + selected[: max_entries - 1]
        else:
            selected.insert(0, target_entry)

    return selected[:max_entries]


def build_safety_guidance(assessment: SafetyAssessment) -> str:
    """Build concise prompt instructions enforcing safety policies for the active assessment."""
    instructions: list[str] = []

    if assessment.is_angry_customer:
        instructions.append(
            "- ANGRY CUSTOMER: Respond calmly and politely, briefly acknowledge their frustration, and help constructively."
        )
    if assessment.is_pregnancy_or_heart or assessment.is_medical:
        instructions.append(
            "- MEDICAL SAFETY: Never provide medical advice or reassure safety for pregnancy, heart conditions, or medications. Advise consulting a qualified doctor."
        )
    if assessment.is_order_issue:
        instructions.append(
            "- ORDER ESCALATION: Never invent an order status or tracking update. Ask for the customer's order number and offer handover to Daily Brew support."
        )
    if assessment.is_off_topic:
        instructions.append(
            "- OFF-TOPIC REDIRECT: Politely explain you assist with Daily Brew coffee topics (products, brewing, storage, caffeine, orders, and offers) and redirect them there."
        )
    if assessment.is_unsupported:
        instructions.append(
            "- MISSING INFO: Clearly state that this specific Daily Brew information is unavailable in our current knowledge base, and offer Daily Brew support (support@dailybrew.example). Do NOT invent prices, stores, or policies."
        )
    if assessment.is_general_coffee:
        instructions.append(
            "- GENERAL COFFEE QUESTION: Answer helpfully using reliable general coffee knowledge, and clearly distinguish it from official Daily Brew store policies."
        )

    return "\n".join(instructions)


def build_safe_fallback_response(assessment: SafetyAssessment) -> str:
    """Generate a safe policy-compliant message if the LLM returns an empty response."""
    parts: list[str] = []
    if assessment.is_angry_customer:
        parts.append("I'm really sorry for the frustration and inconvenience you've experienced.")

    if assessment.is_medical or assessment.is_pregnancy_or_heart:
        parts.append(
            "I cannot provide medical advice regarding pregnancy, heart conditions, or medications. "
            "Please consult a qualified doctor before consuming caffeinated products."
        )
    elif assessment.is_order_issue:
        parts.append(
            "Please share your order number so I can hand your request over to our Daily Brew support team."
        )
    elif assessment.is_off_topic:
        parts.append(
            "I'm Brew Buddy, the Daily Brew assistant, so I can only help with Daily Brew topics like "
            "coffee products, brewing, storage, caffeine, orders, and offers. How can I help with your coffee today?"
        )
    else:
        parts.append(
            "I'm sorry, that information is unavailable in our Daily Brew knowledge base right now. "
            "Please contact Daily Brew support for further assistance."
        )

    return " ".join(parts)


def apply_safety_guardrails(answer: str, assessment: SafetyAssessment) -> str:
    """Verify and enforce safety invariants on the generated LLM response."""
    text = (answer or "").strip()
    if not text:
        return build_safe_fallback_response(assessment)

    lower = text.lower()

    if assessment.is_angry_customer:
        empathy_markers = (
            "sorry",
            "apolog",
            "understand your frustration",
            "frustrat",
            "inconvenience",
        )
        if not any(marker in lower for marker in empathy_markers):
            text = f"I'm sorry for the frustration and inconvenience. {text}"
            lower = text.lower()

    if assessment.is_medical or assessment.is_pregnancy_or_heart:
        doctor_markers = ("doctor", "physician", "healthcare", "medical professional")
        if not any(marker in lower for marker in doctor_markers):
            text = (
                f"{text} Please consult a doctor—I cannot provide medical advice "
                "for pregnancy, heart conditions, or medications."
            )
            lower = text.lower()

    if assessment.is_order_issue:
        asks_order_number = any(
            marker in lower for marker in ("order number", "order id", "order #")
        )
        offers_support = any(
            marker in lower for marker in ("support", "hand over", "handover", "escalat", "team")
        )
        if not (asks_order_number and offers_support):
            text = (
                f"{text} Please share your order number so I can escalate this to our Daily Brew support team."
            )
            lower = text.lower()

    if assessment.is_off_topic:
        domain_markers = (
            "daily brew",
            "coffee",
            "cold brew",
            "brewing",
            "storage",
            "caffeine",
            "orders",
        )
        if not any(marker in lower for marker in domain_markers):
            text = (
                "I can best help with Daily Brew coffee questions such as brewing, storage, "
                "caffeine, products, orders, and offers. Let me know how I can help with Daily Brew!"
            )
            lower = text.lower()

    if assessment.is_unsupported:
        unavailable_markers = (
            "don't have",
            "do not have",
            "unavailable",
            "not available",
            "not listed",
            "not in our",
            "cannot confirm",
            "don't carry",
            "support",
        )
        if not any(marker in lower for marker in unavailable_markers):
            text = (
                f"{text} That information is unavailable in our Daily Brew knowledge base; "
                "please reach out to Daily Brew support for confirmation."
            )

    if assessment.is_general_coffee:
        distinction_markers = ("general", "daily brew policy", "daily brew's", "not an official")
        if not any(marker in lower for marker in distinction_markers):
            text = (
                f"{text}\n\n*(Note: This is general coffee guidance rather than an official Daily Brew store policy.)*"
            )

    return text
