"""Deterministic Hinglish/Hindi/English voice command parser with optional LLM fallback."""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
from typing import Any

import httpx

DEVANAGARI_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")

STOPWORDS = {
    "ko", "ne", "ke", "ka", "ki", "se", "mein", "me", "par", "pe",
    "for", "from", "to", "of", "the", "a", "an", "and", "aur",
    "rupaye", "rupees", "rupee", "rs", "inr", "₹", "rp",
    "udhar", "udhaar", "credit", "baaki", "baki", "likho", "likh", "do",
    "jama", "paid", "diya", "diye", "received", "mila", "mile", "wapas",
    "khata", "khate", "account", "hisab", "hisaab", "balance", "batao", "bata",
    "kitna", "kitne", "how", "much", "owe", "owes", "add", "record", "karo", "kar",
    "cash", "nagad", "upi", "gpay", "phonepe", "paytm", "sale", "bill", "sold",
    "aaj", "today", "total", "kamai", "report", "summary", "hai", "hua", "hui",
    "please", "bhai", "ji", "sahab", "dedo", "de", "lo",
    "उधार", "जमा", "हिसाब", "रुपये", "रुपए", "नकद", "लिखो", "बताओ", "खाते", "में", "को", "ने", "का", "के", "की", "से",
}

HINDI_NUMBER_WORDS = {
    "ek": 1, "do": 2, "teen": 3, "char": 4, "paanch": 5, "panch": 5,
    "chhe": 6, "saat": 7, "aath": 8, "nau": 9, "das": 10,
    "bees": 20, "tees": 30, "chalis": 40, "pachas": 50,
    "saath": 60, "sattar": 70, "assi": 80, "nabbe": 90,
    "sau": 100, "hazaar": 1000, "hazar": 1000,
    "dedh": 150, "dhai": 250,
}

UDHAR_KEYWORDS = {
    "udhar", "udhaar", "उधार", "credit", "baaki", "baki", "likho", "likh",
    "khate mein", "khate me", "dena hai", "owe", "owes",
}
JAMA_KEYWORDS = {
    "jama", "जमा", "paid", "diya", "diye", "received", "mila", "mile",
    "wapas", "chukaya", "settled", "payment",
}
UPI_KEYWORDS = {"upi", "gpay", "google pay", "phonepe", "paytm", "qr", "online"}
CASH_KEYWORDS = {"cash", "nagad", "नकद", "sale", "bill", "sold", "becha", "bikri"}
BALANCE_KEYWORDS = {"hisab", "hisaab", "हिसाब", "balance", "kitna", "how much", "batao", "bata", "owe", "owes"}
SUMMARY_KEYWORDS = {"aaj ki kamai", "today", "summary", "total", "kamai", "report", "kitna hua"}


@dataclass
class ParsedCommand:
    intent: str  # udhar | jama | cash_sale | upi_sale | check_balance | summary | unknown
    customer_name: str
    amount: float | None
    items: str
    confidence: float
    parser_mode: str
    raw_transcript: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "intent": self.intent,
            "customer_name": self.customer_name,
            "amount": self.amount,
            "items": self.items,
            "confidence": self.confidence,
            "parser_mode": self.parser_mode,
            "raw_transcript": self.raw_transcript,
        }


def _normalize_text(text: str) -> str:
    text = text.translate(DEVANAGARI_DIGITS)
    text = re.sub(r"[,₹]", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def _extract_amount(text_lower: str) -> float | None:
    """Extract numeric rupee amount from digits or common Hindi number phrases."""
    # Prefer numbers explicitly near currency/action words, else first standalone number > 0
    currency_match = re.search(
        r"(\d+(?:\.\d{1,2})?)\s*(?:rupaye|rupees|rupee|rs|inr|rp|रुपये|रुपए)\b",
        text_lower,
    )
    if currency_match:
        return float(currency_match.group(1))

    # Check patterns like "rs 250" or "250 udhar"
    prefix_match = re.search(r"\b(?:rs|inr|rp)\.?\s*(\d+(?:\.\d{1,2})?)", text_lower)
    if prefix_match:
        return float(prefix_match.group(1))

    # Check Hindi word numbers like "do sau", "paanch sau", "ek hazaar"
    word_match = re.search(
        r"\b(ek|do|teen|char|paanch|panch|chhe|saat|aath|nau|das)?\s*(sau|hazaar|hazar)\b",
        text_lower,
    )
    if word_match:
        mult = HINDI_NUMBER_WORDS.get(word_match.group(1) or "ek", 1)
        base = HINDI_NUMBER_WORDS[word_match.group(2)]
        return float(mult * base)

    # Fallback: largest number in the utterance (avoids picking "2 kilo" over "120")
    all_nums = [float(n) for n in re.findall(r"\b(\d+(?:\.\d{1,2})?)\b", text_lower)]
    if all_nums:
        return max(all_nums)

    return None


def _contains_any(text_lower: str, keywords: set[str]) -> bool:
    for kw in keywords:
        if " " in kw:
            if kw in text_lower:
                return True
        else:
            if re.search(rf"(?<!\w){re.escape(kw)}(?!\w)", text_lower):
                return True
    return False


def _detect_intent(text_lower: str, amount: float | None) -> str:
    if _contains_any(text_lower, SUMMARY_KEYWORDS) and amount is None:
        return "summary"
    if _contains_any(text_lower, BALANCE_KEYWORDS) and amount is None:
        return "check_balance"
    if _contains_any(text_lower, JAMA_KEYWORDS):
        return "jama"
    if _contains_any(text_lower, UDHAR_KEYWORDS):
        return "udhar"
    if _contains_any(text_lower, UPI_KEYWORDS):
        return "upi_sale"
    if _contains_any(text_lower, CASH_KEYWORDS):
        return "cash_sale"
    # If there is a clear amount and a person's name but no sale keyword, default to udhar
    if amount is not None:
        return "cash_sale"
    return "unknown"


def _extract_customer_name(text: str, intent: str) -> str:
    """Extract customer name from Hinglish/Hindi/English phrasing."""
    if intent in ("cash_sale", "upi_sale", "summary"):
        return "Walk-in Customer"

    # Pattern 1: "<Name> ko/ne/ka/ke/se ..."
    m = re.match(
        r"^\s*([A-Za-z][A-Za-z.\-]{1,25}(?:\s+[A-Za-z][A-Za-z.\-]{1,20})?)\s+(?:ko|ne|ka|ke|ki|se|paid|owes)\b",
        text,
        flags=re.IGNORECASE,
    )
    if m:
        candidate = _clean_candidate(m.group(1))
        if candidate:
            return candidate

    # Pattern 2: "... for/from/to <Name>"
    m2 = re.search(
        r"\b(?:for|from|to|of)\s+([A-Za-z][A-Za-z.\-]{1,25})\b",
        text,
        flags=re.IGNORECASE,
    )
    if m2:
        candidate = _clean_candidate(m2.group(1))
        if candidate:
            return candidate

    # Pattern 3: First non-stopword alphabetic token
    tokens = re.findall(r"[A-Za-z]{2,25}", text)
    for tok in tokens:
        if tok.lower() not in STOPWORDS:
            return tok.title()

    return "Walk-in Customer"


def _clean_candidate(raw: str) -> str:
    parts = [p for p in raw.strip().split() if p.lower() not in STOPWORDS]
    return " ".join(parts).title()


def _extract_items(text: str) -> str:
    """Extract item/quantity mentions if present (e.g., '2 kilo chawal, 1 litre tel')."""
    item_matches = re.findall(
        r"\b\d+\s*(?:kg|kilo|g|gm|gram|l|litre|liter|packet|packets|piece|pieces|pcs)\s+[A-Za-z]+",
        text,
        flags=re.IGNORECASE,
    )
    if item_matches:
        return ", ".join(m.strip() for m in item_matches)
    return ""


def parse_voice_command_deterministic(transcript: str) -> ParsedCommand:
    """Parse a voice transcript using zero-dependency Hinglish/Hindi/English rules."""
    cleaned = _normalize_text(transcript)
    text_lower = cleaned.lower()
    amount = _extract_amount(text_lower)
    intent = _detect_intent(text_lower, amount)
    customer = _extract_customer_name(cleaned, intent)

    # If a named customer was found and intent fell back to cash_sale without sale keywords, treat as udhar
    if (
        intent == "cash_sale"
        and customer != "Walk-in Customer"
        and not _contains_any(text_lower, CASH_KEYWORDS)
    ):
        intent = "udhar"

    items = _extract_items(cleaned)
    confidence = 0.9 if (intent != "unknown" and (amount is not None or intent in ("check_balance", "summary"))) else 0.45

    return ParsedCommand(
        intent=intent,
        customer_name=customer,
        amount=amount,
        items=items,
        confidence=confidence,
        parser_mode="offline-hinglish-nlp",
        raw_transcript=transcript,
    )


def parse_voice_command(transcript: str) -> ParsedCommand:
    """Parse voice command, optionally using OpenAI or Gemini if an API key is configured."""
    base = parse_voice_command_deterministic(transcript)

    # If deterministic parser is already high-confidence, return immediately for low latency
    if base.confidence >= 0.85:
        return base

    openai_key = os.getenv("OPENAI_API_KEY", "").strip()
    gemini_key = os.getenv("GEMINI_API_KEY", "").strip()

    if openai_key:
        enhanced = _try_openai_parse(transcript, openai_key)
        if enhanced:
            return enhanced
    elif gemini_key:
        enhanced = _try_gemini_parse(transcript, gemini_key)
        if enhanced:
            return enhanced

    return base


def _try_openai_parse(transcript: str, api_key: str) -> ParsedCommand | None:
    prompt = (
        "Extract Indian kirana voice ledger command as JSON with keys: "
        "intent (udhar|jama|cash_sale|upi_sale|check_balance|summary|unknown), "
        "customer_name (string), amount (number or null), items (string). "
        f"Transcript: {transcript}"
    )
    try:
        with httpx.Client(timeout=8.0) as client:
            resp = client.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {api_key}"},
                json={
                    "model": "gpt-4o-mini",
                    "messages": [{"role": "user", "content": prompt}],
                    "response_format": {"type": "json_object"},
                },
            )
            resp.raise_for_status()
            content = resp.json()["choices"][0]["message"]["content"]
            data = json.loads(content)
            return ParsedCommand(
                intent=data.get("intent", "unknown"),
                customer_name=data.get("customer_name") or "Walk-in Customer",
                amount=float(data["amount"]) if data.get("amount") is not None else None,
                items=data.get("items") or "",
                confidence=0.92,
                parser_mode="openai-enhanced",
                raw_transcript=transcript,
            )
    except Exception:
        return None


def _try_gemini_parse(transcript: str, api_key: str) -> ParsedCommand | None:
    prompt = (
        "Return ONLY valid JSON with keys: intent (udhar|jama|cash_sale|upi_sale|check_balance|summary|unknown), "
        "customer_name (string), amount (number or null), items (string). "
        f"Transcript: {transcript}"
    )
    try:
        with httpx.Client(timeout=8.0) as client:
            resp = client.post(
                f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent?key={api_key}",
                json={"contents": [{"parts": [{"text": prompt}]}]},
            )
            resp.raise_for_status()
            text = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
            text = re.sub(r"^```json\s*|\s*```$", "", text.strip())
            data = json.loads(text)
            return ParsedCommand(
                intent=data.get("intent", "unknown"),
                customer_name=data.get("customer_name") or "Walk-in Customer",
                amount=float(data["amount"]) if data.get("amount") is not None else None,
                items=data.get("items") or "",
                confidence=0.92,
                parser_mode="gemini-enhanced",
                raw_transcript=transcript,
            )
    except Exception:
        return None
