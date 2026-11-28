"""Automated tests for BoloKhata NLP parser and FastAPI endpoints."""

from __future__ import annotations

from pathlib import Path

import pytest

from app.database import init_db
from app.main import (
    VoiceCommandRequest,
    get_ledger,
    health,
    process_voice_command,
    remove_transaction,
    serve_index,
)
from app.nlp_parser import parse_voice_command_deterministic


@pytest.fixture(autouse=True)
def isolated_db(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "test_bolokhata.db"
    monkeypatch.setenv("BOLOKHATA_DB_PATH", str(db_file))
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    init_db(seed=True)
    yield


def test_parse_hinglish_udhar():
    res = parse_voice_command_deterministic("Ramesh ko 250 rupaye udhar likho")
    assert res.intent == "udhar"
    assert res.customer_name == "Ramesh"
    assert res.amount == 250.0


def test_parse_hindi_devanagari_and_jama():
    res = parse_voice_command_deterministic("रमेश ने १५० रुपये जमा किए")
    assert res.intent == "jama"
    assert res.amount == 150.0


def test_parse_hindi_number_words():
    res = parse_voice_command_deterministic("Suresh ko do sau rupaye udhar likho")
    assert res.intent == "udhar"
    assert res.customer_name == "Suresh"
    assert res.amount == 200.0


def test_parse_upi_sale_with_items():
    res = parse_voice_command_deterministic("2 kilo chawal 120 rupaye UPI sale")
    assert res.intent == "upi_sale"
    assert res.amount == 120.0
    assert "chawal" in res.items.lower()


def test_parse_balance_inquiry():
    res = parse_voice_command_deterministic("Ramesh ka hisab batao")
    assert res.intent == "check_balance"
    assert res.customer_name == "Ramesh"


def test_api_end_to_end_voice_flow():
    # Health endpoint works without any API keys
    health_data = health()
    assert health_data["status"] == "ok"
    assert health_data["ai_key_configured"] is False

    # Main screen file exists and contains BoloKhata
    index_resp = serve_index()
    assert Path(index_resp.path).exists()
    assert "BoloKhata" in Path(index_resp.path).read_text(encoding="utf-8")

    # Initial seeded ledger loads
    initial = get_ledger()
    assert initial["summary"]["tx_count"] >= 6

    # Speak an udhar command for Ramesh (seeded with 400 -> becomes 650)
    body = process_voice_command(
        VoiceCommandRequest(transcript="Ramesh ko 250 rupaye udhar likho", language="hi-IN")
    )
    assert body["status"] == "recorded"
    assert body["transaction"]["customer_balance"] == 650.0
    assert "650" in body["reply_text"]

    # Speak a jama command for Ramesh (650 - 150 -> 500)
    body2 = process_voice_command(
        VoiceCommandRequest(transcript="Ramesh ne 150 rupaye diye", language="en-IN")
    )
    assert body2["status"] == "recorded"
    assert body2["transaction"]["customer_balance"] == 500.0

    # Check balance via voice
    bal = process_voice_command(
        VoiceCommandRequest(transcript="Ramesh ka hisab batao", language="en-IN")
    )
    assert bal["status"] == "answered"
    assert bal["customer"]["balance"] == 500.0

    # Undo last transaction
    tx_id = body2["transaction"]["id"]
    undo = remove_transaction(tx_id)
    assert undo["status"] == "deleted"
