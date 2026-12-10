"""BM25 + Hinglish-aware retrieval for the Daily Brew knowledge base."""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app.kb_loader import get_kb_entries

DEFAULT_TOP_K = 4
MAX_TOP_K = 5
DEFAULT_MIN_SCORE = 1.0

_TOKEN_PATTERN = re.compile(r"[a-z0-9]+")

# Common English and Hinglish filler words excluded after Hinglish expansion.
STOPWORDS = frozenset(
    {
        "a",
        "an",
        "and",
        "are",
        "as",
        "at",
        "be",
        "by",
        "can",
        "daily",
        "do",
        "does",
        "for",
        "from",
        "get",
        "has",
        "have",
        "how",
        "i",
        "if",
        "in",
        "is",
        "it",
        "me",
        "my",
        "of",
        "on",
        "or",
        "please",
        "tell",
        "the",
        "their",
        "there",
        "this",
        "to",
        "we",
        "what",
        "when",
        "where",
        "which",
        "who",
        "why",
        "will",
        "with",
        "you",
        "your",
        # Hinglish fillers / pronouns / auxiliaries
        "aap",
        "aur",
        "batao",
        "bhai",
        "chahiye",
        "hai",
        "hain",
        "ho",
        "hota",
        "hoti",
        "hum",
        "isko",
        "ka",
        "kar",
        "kare",
        "karna",
        "karo",
        "karu",
        "ke",
        "ki",
        "ko",
        "kuch",
        "kya",
        "liye",
        "main",
        "mein",
        "mera",
        "mere",
        "meri",
        "mujhe",
        "nahi",
        "nhi",
        "par",
        "pe",
        "raha",
        "rahi",
        "rakh",
        "rahe",
        "sakta",
        "sakte",
        "sakti",
        "se",
        "tak",
        "toh",
        "tum",
        "wo",
        "ya",
        "yeh",
        "ye",
    }
)

# Maps common Hinglish / colloquial terms to normalized KB English equivalents.
HINGLISH_SYNONYMS: dict[str, tuple[str, ...]] = {
    # Storage & freshness
    "fridge": ("refrigerate", "storage", "2", "6c"),
    "frige": ("refrigerate", "storage"),
    "refrigerator": ("refrigerate", "storage"),
    "thanda": ("cold", "refrigerate"),
    "garmi": ("sunlight", "storage"),
    "rakhe": ("store", "storage", "refrigerate"),
    "rakhna": ("store", "storage", "refrigerate"),
    "rakhte": ("store", "storage", "refrigerate"),
    "rakh": ("store", "storage"),
    "chalega": ("shelf", "life", "days", "finish", "storage"),
    "chalegi": ("shelf", "life", "days", "finish", "storage"),
    "kharab": ("shelf", "life", "expiry", "damaged", "storage"),
    "din": ("days", "weeks", "shelf", "life"),
    "hafte": ("weeks", "days"),
    "mahine": ("months", "weeks"),
    "dabba": ("container", "airtight", "box"),
    "botal": ("bottle", "concentrate"),
    "dhoop": ("sunlight", "storage"),
    # Brewing & serving
    "kaise": ("how", "brewing", "serve", "recipe"),
    "banaye": ("brew", "brewing", "make", "prepare"),
    "banate": ("brew", "brewing", "make", "prepare"),
    "banao": ("brew", "brewing", "make", "prepare"),
    "banana": ("brew", "brewing", "make", "prepare"),
    "banane": ("brew", "brewing", "make", "prepare", "steep", "french", "press", "pour"),
    "time": ("hours", "minutes", "steep", "brewing", "french", "press", "pour", "over"),
    "der": ("hours", "minutes", "steep", "brewing"),
    "paani": ("water", "cold", "brewing"),
    "pani": ("water", "cold", "brewing"),
    "doodh": ("milk", "dilute", "concentrate"),
    "dudh": ("milk", "dilute", "concentrate"),
    "channi": ("strain", "brewing"),
    "chhaan": ("strain", "brewing"),
    "ghante": ("hours", "12", "16", "steep"),
    "baraf": ("ice", "iced"),
    "garam": ("hot", "heat", "microwave", "pour"),
    "peena": ("serve", "drink", "caffeine"),
    "pina": ("serve", "drink", "caffeine"),
    "pee": ("serve", "drink", "caffeine"),
    "pi": ("serve", "drink", "caffeine"),
    "pila": ("serve", "drink"),
    # Caffeine & health
    "kitna": ("how", "much", "caffeine", "mg", "ratio", "fee"),
    "kitni": ("how", "much", "caffeine", "mg", "days"),
    "kitne": ("how", "many", "days", "hours", "caffeine"),
    "neend": ("caffeine", "mg"),
    "strong": ("caffeine", "roast", "concentrate"),
    "garbh": ("pregnancy", "pregnant", "doctor"),
    "garbhavati": ("pregnancy", "pregnant", "doctor"),
    "pet": ("pregnancy", "doctor"),
    "dil": ("heart", "condition", "doctor"),
    "dawai": ("medication", "doctor"),
    "dava": ("medication", "doctor"),
    "dawaiya": ("medication", "doctor"),
    "goli": ("medication", "doctor"),
    "bp": ("heart", "condition", "doctor"),
    "bimar": ("doctor", "medical", "health"),
    "bimari": ("doctor", "medical", "health"),
    # Orders, shipping, cancellation
    "kab": ("when", "days", "delivery", "ship"),
    "aayega": ("delivery", "ship", "orders"),
    "ayega": ("delivery", "ship", "orders"),
    "aayegi": ("delivery", "ship", "orders"),
    "pahunchega": ("delivery", "ship", "orders"),
    "pahunch": ("delivery", "ship", "orders"),
    "kahan": ("tracking", "orders", "support"),
    "kidhar": ("tracking", "orders", "support"),
    "track": ("tracking", "orders", "order", "number"),
    "bhejo": ("ship", "orders"),
    "bheja": ("ship", "orders"),
    "badalna": ("edit", "address", "modify", "cancel"),
    "badle": ("edit", "address", "cancel"),
    "pincode": ("pin", "code", "delivery"),
    "shehar": ("cities", "shipping"),
    # Offers, payments, returns
    "sasta": ("offer", "discount", "promo", "free"),
    "chhoot": ("discount", "offer", "promo"),
    "paisa": ("payment", "fee", "refund", "shipping"),
    "paise": ("payment", "fee", "refund", "shipping"),
    "rupaye": ("payment", "fee", "shipping"),
    "cash": ("cod", "cash", "delivery", "payment"),
    "nakad": ("cod", "cash", "payment"),
    "wapas": ("return", "refund", "replacement"),
    "wapsi": ("return", "refund", "replacement"),
    "toot": ("broken", "damaged", "refund", "replacement"),
    "toota": ("broken", "damaged", "refund", "replacement"),
    "tooti": ("broken", "damaged", "refund", "replacement"),
    "phata": ("damaged", "leaking", "refund"),
    "galat": ("wrong", "item", "replacement", "refund"),
    # Products & dietary
    "kya": ("what", "products", "catalog"),
    "milta": ("products", "catalog", "available"),
    "milti": ("products", "catalog", "available"),
    "meetha": ("sugar", "dietary"),
    "cheeni": ("sugar", "dietary"),
    "shakar": ("sugar", "dietary"),
    "samay": ("hours", "minutes", "steep", "support", "time"),
    "fayda": ("benefits", "advantages", "smooth"),
    "fayde": ("benefits", "advantages", "smooth"),
    "laabh": ("benefits", "advantages"),
    "swad": ("taste", "flavor", "notes", "smooth"),
    "samagri": ("ingredients", "arabica", "dietary"),
    "fark": ("difference", "compare", "caffeine"),
    "antar": ("difference", "compare"),
    "radd": ("cancel", "cancellation"),
    "subah": ("morning", "travel", "sachets"),
    "safar": ("travel", "sachets"),
    "milawat": ("ingredients", "preservatives", "arabica"),
    "acidity": ("low-bitterness", "smooth", "benefits"),
    "acidic": ("low-bitterness", "smooth", "benefits"),
    "bitter": ("low-bitterness", "smooth", "benefits"),
    "bitterness": ("low-bitterness", "smooth", "benefits"),
    "benefit": ("benefits", "advantages", "smooth"),
    "benefits": ("benefits", "advantages", "smooth"),
    "advantage": ("benefits", "advantages", "smooth"),
    "advantages": ("benefits", "advantages", "smooth"),
    "difference": ("difference", "caffeine", "catalog"),
    "compare": ("difference", "caffeine", "catalog"),
    "ingredients": ("ingredients", "arabica", "sugar", "dairy"),
    "ingredient": ("ingredients", "arabica", "sugar", "dairy"),
    "taste": ("flavor", "notes", "smooth", "roast"),
}

# Lightweight exact-word normalization so inflections match KB stems cleanly.
_TOKEN_ALIASES: dict[str, str] = {
    "orders": "order",
    "ordered": "order",
    "ordering": "order",
    "deliveries": "delivery",
    "delivered": "delivery",
    "deliver": "delivery",
    "shipping": "ship",
    "ships": "ship",
    "shipped": "ship",
    "shipment": "ship",
    "returns": "return",
    "returned": "return",
    "returning": "return",
    "refunds": "refund",
    "refunded": "refund",
    "refunding": "refund",
    "cancelled": "cancel",
    "cancelling": "cancel",
    "canceled": "cancel",
    "cancellation": "cancel",
    "beans": "bean",
    "bottles": "bottle",
    "sachets": "sachet",
    "packs": "pack",
    "offers": "offer",
    "discounts": "discount",
    "discounted": "discount",
    "coupons": "coupon",
    "codes": "code",
    "payments": "payment",
    "paying": "payment",
    "paid": "payment",
    "refrigerated": "refrigerate",
    "refrigerating": "refrigerate",
    "brewing": "brew",
    "brewed": "brew",
    "brews": "brew",
    "make": "recipe",
    "making": "recipe",
    "prepare": "recipe",
    "preparing": "recipe",
    "recipes": "recipe",
    "diluting": "dilute",
    "diluted": "dilute",
    "strained": "strain",
    "straining": "strain",
    "pregnant": "pregnancy",
    "medications": "medication",
    "medicines": "medication",
    "medicine": "medication",
    "conditions": "condition",
    "allergens": "allergen",
    "allergy": "allergen",
    "allergies": "allergen",
    "ingredients": "ingredient",
    "preservatives": "preservative",
    "products": "product",
    "prices": "price",
    "pricing": "price",
    "fees": "fee",
    "charges": "fee",
    "charge": "fee",
    "days": "day",
    "weeks": "week",
    "hours": "hour",
    "months": "month",
    "cities": "city",
    "subscribers": "subscription",
    "subscribe": "subscription",
    "subscriptions": "subscription",
    "leaking": "leak",
    "leaked": "leak",
    "damaged": "damage",
    "broken": "break",
    "opened": "open",
    "opening": "open",
    "unopened": "unopen",
    "stored": "store",
    "storing": "store",
    "storage": "store",
    "servings": "serve",
    "serving": "serve",
    "minutes": "minute",
    "flavors": "flavor",
    "flavour": "flavor",
    "flavours": "flavor",
    "notes": "note",
    "grinds": "grind",
    "ground": "grind",
    "roasts": "roast",
    "roasted": "roast",
    "tracking": "track",
    "tracked": "track",
    "cancellations": "cancel",
    "supports": "support",
    "hours": "hour",
}


def _normalize_token(token: str) -> str:
    return _TOKEN_ALIASES.get(token, token)


def tokenize_text(text: str, *, expand_hinglish: bool = False) -> list[str]:
    """Tokenize text into normalized search terms, optionally expanding Hinglish terms."""
    raw_tokens = _TOKEN_PATTERN.findall(text.lower())
    tokens: list[str] = []

    for raw in raw_tokens:
        if expand_hinglish and raw in HINGLISH_SYNONYMS:
            for mapped in HINGLISH_SYNONYMS[raw]:
                norm_mapped = _normalize_token(mapped)
                if norm_mapped not in STOPWORDS:
                    tokens.append(norm_mapped)

        norm = _normalize_token(raw)
        if norm not in STOPWORDS:
            tokens.append(norm)

    return tokens


@dataclass(frozen=True)
class RetrievedEntry:
    """A single knowledge base entry paired with its retrieval score and matched terms."""

    entry: dict[str, Any]
    score: float
    matched_terms: tuple[str, ...]


@dataclass(frozen=True)
class RetrievalResult:
    """Result returned by KBRetriever.search()."""

    query: str
    query_terms: tuple[str, ...]
    results: tuple[RetrievedEntry, ...]
    is_low_relevance: bool


class KBRetriever:
    """Okapi BM25 retriever tailored for the Daily Brew JSON knowledge base."""

    def __init__(
        self,
        entries: list[dict[str, Any]] | None = None,
        *,
        kb_path: Path | str | None = None,
        k1: float = 1.5,
        b: float = 0.75,
        min_score: float = DEFAULT_MIN_SCORE,
    ) -> None:
        self.entries = entries if entries is not None else get_kb_entries(kb_path)
        self.k1 = k1
        self.b = b
        self.min_score = min_score

        self._doc_term_freqs: list[Counter[str]] = []
        self._doc_lengths: list[int] = []
        self._doc_term_sets: list[set[str]] = []
        self._doc_freqs: Counter[str] = Counter()

        for entry in self.entries:
            topic_tokens = tokenize_text(entry["topic"]) * 3
            keyword_tokens = tokenize_text(" ".join(entry["keywords"])) * 2
            text_tokens = tokenize_text(entry["text"])
            combined = topic_tokens + keyword_tokens + text_tokens

            tf = Counter(combined)
            self._doc_term_freqs.append(tf)
            self._doc_lengths.append(len(combined))
            unique_terms = set(tf.keys())
            self._doc_term_sets.append(unique_terms)
            for term in unique_terms:
                self._doc_freqs[term] += 1

        self._num_docs = len(self.entries)
        self._avgdl = (
            sum(self._doc_lengths) / self._num_docs if self._num_docs > 0 else 1.0
        )
        self._vocab = sorted(self._doc_freqs.keys())

    def _idf(self, term: str) -> float:
        df = self._doc_freqs.get(term, 0)
        if df == 0:
            return 0.0
        return math.log(((self._num_docs - df + 0.5) / (df + 0.5)) + 1.0)

    def _score_document(self, doc_idx: int, query_terms: list[str]) -> tuple[float, list[str]]:
        tf_map = self._doc_term_freqs[doc_idx]
        doc_len = self._doc_lengths[doc_idx]
        norm_factor = 1.0 - self.b + self.b * (doc_len / self._avgdl)

        score = 0.0
        matched: list[str] = []
        for term in dict.fromkeys(query_terms):
            tf = tf_map.get(term, 0)
            if tf == 0:
                continue
            matched.append(term)
            idf = self._idf(term)
            denom = tf + self.k1 * norm_factor
            score += idf * ((tf * (self.k1 + 1.0)) / denom)

        return score, matched

    def _expand_fuzzy_terms(self, query_terms: list[str]) -> list[str]:
        """Resolve close spelling typos (>=5 chars) against the KB vocabulary."""
        from difflib import get_close_matches

        expanded = list(query_terms)
        for term in query_terms:
            if term in self._doc_freqs or len(term) < 5:
                continue
            matches = get_close_matches(term, self._vocab, n=1, cutoff=0.82)
            expanded.extend(matches)
        return expanded

    def search(
        self,
        question: str,
        *,
        top_k: int = DEFAULT_TOP_K,
        min_score: float | None = None,
    ) -> RetrievalResult:
        """Rank KB entries for a question and return only the top relevant 3-5 entries."""
        if not 1 <= top_k <= MAX_TOP_K:
            raise ValueError(
                f"top_k must be between 1 and {MAX_TOP_K} to keep prompts efficient, got {top_k}."
            )

        clean_question = question.strip()
        if not clean_question:
            raise ValueError("Question must be a non-empty string.")

        threshold = self.min_score if min_score is None else min_score
        query_terms = self._expand_fuzzy_terms(
            tokenize_text(clean_question, expand_hinglish=True)
        )
        if not query_terms:
            return RetrievalResult(
                query=clean_question,
                query_terms=(),
                results=(),
                is_low_relevance=True,
            )

        lower_q = clean_question.lower()
        scored: list[RetrievedEntry] = []

        for idx, entry in enumerate(self.entries):
            score, matched = self._score_document(idx, query_terms)
            if score <= 0.0:
                continue

            # Boost when an exact multi-word keyword or special token (like BREW10) appears verbatim
            for kw in entry["keywords"]:
                kw_lower = kw.lower()
                if len(kw_lower) >= 4 and kw_lower in lower_q:
                    score += 1.25

            if score >= threshold:
                scored.append(
                    RetrievedEntry(
                        entry=entry,
                        score=round(score, 4),
                        matched_terms=tuple(matched),
                    )
                )

        scored.sort(key=lambda item: item.score, reverse=True)
        if scored:
            # Prune weak tail entries relative to top hit so irrelevant context is not padded in
            cutoff = max(threshold, scored[0].score * 0.32)
            scored = [item for item in scored if item.score >= cutoff]
        top_results = tuple(scored[:top_k])

        return RetrievalResult(
            query=clean_question,
            query_terms=tuple(dict.fromkeys(query_terms)),
            results=top_results,
            is_low_relevance=len(top_results) == 0,
        )


def retrieve_relevant_entries(
    question: str,
    *,
    entries: list[dict[str, Any]] | None = None,
    kb_path: Path | str | None = None,
    top_k: int = DEFAULT_TOP_K,
    min_score: float = DEFAULT_MIN_SCORE,
) -> RetrievalResult:
    """Convenience function to retrieve the top 2-3 relevant KB entries for a question."""
    retriever = KBRetriever(entries=entries, kb_path=kb_path, min_score=min_score)
    return retriever.search(question, top_k=top_k)
