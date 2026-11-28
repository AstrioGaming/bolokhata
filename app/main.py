"""FastAPI application for BoloKhata — Voice-First Kirana Ledger & Quick Biller."""

from __future__ import annotations

import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app.database import (
    delete_transaction,
    get_customer_balance_by_name,
    get_dashboard_summary,
    init_db,
    list_customers_with_balances,
    list_recent_transactions,
    record_transaction,
)
from app.nlp_parser import parse_voice_command

STATIC_DIR = Path(__file__).parent / "static"


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db(seed=True)
    yield


app = FastAPI(
    title="BoloKhata",
    description="Voice-first kirana & small-business ledger for India",
    version="1.0.0",
    lifespan=lifespan,
)

app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


class VoiceCommandRequest(BaseModel):
    transcript: str = Field(..., min_length=1, max_length=500)
    language: Literal["hi-IN", "en-IN"] = "hi-IN"


class ManualTransactionRequest(BaseModel):
    tx_type: Literal["udhar", "jama", "cash_sale", "upi_sale"]
    amount: float = Field(..., gt=0)
    customer_name: str = "Walk-in Customer"
    items: str = ""


def _format_reply(
    intent: str,
    language: str,
    customer_name: str = "",
    amount: float | None = None,
    balance: float | None = None,
    summary: dict | None = None,
) -> str:
    """Generate natural voice confirmation text in Hinglish/Hindi or Indian English."""
    hi = language == "hi-IN"
    amt_str = f"{int(amount)}" if amount is not None and amount.is_integer() else f"{amount:.2f}" if amount is not None else "0"
    bal_str = f"{int(balance)}" if balance is not None and balance.is_integer() else f"{balance:.2f}" if balance is not None else "0"

    if intent == "udhar":
        if hi:
            return f"{customer_name} ke khate mein {amt_str} rupaye udhar likh diya gaya hai. Naya baaki {bal_str} rupaye hai."
        return f"Recorded {amt_str} rupees credit for {customer_name}. New balance is {bal_str} rupees."

    if intent == "jama":
        if hi:
            return f"{customer_name} se {amt_str} rupaye jama ho gaye. Ab baaki {bal_str} rupaye hai."
        return f"Received {amt_str} rupees from {customer_name}. Remaining balance is {bal_str} rupees."

    if intent == "upi_sale":
        if hi:
            return f"{amt_str} rupaye ki UPI bikri darj ho gayi hai."
        return f"Recorded {amt_str} rupees UPI sale."

    if intent == "cash_sale":
        if hi:
            return f"{amt_str} rupaye ka nagad bill darj ho gaya hai."
        return f"Recorded {amt_str} rupees cash sale."

    if intent == "check_balance":
        if balance is None:
            if hi:
                return f"{customer_name} ka koi khata nahi mila."
            return f"No ledger account found for {customer_name}."
        if hi:
            return f"{customer_name} ka kul baaki {bal_str} rupaye hai."
        return f"{customer_name} has a pending balance of {bal_str} rupees."

    if intent == "summary" and summary is not None:
        sales = int(summary["total_sales"])
        udhar = int(summary["outstanding_udhar"])
        if hi:
            return f"Aaj ki kul bikri {sales} rupaye hai, aur kul baaki udhar {udhar} rupaye hai."
        return f"Total sales are {sales} rupees, and total pending credit is {udhar} rupees."

    if hi:
        return "Maaf kijiye, main samajh nahi paaya. Kripya dobara bolein, jaise: Ramesh ko 250 rupaye udhar likho."
    return "Sorry, I could not understand that. Try saying: Add 250 rupees credit for Ramesh."


@app.get("/")
def serve_index():
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/health")
def health():
    openai_set = bool(os.getenv("OPENAI_API_KEY", "").strip())
    gemini_set = bool(os.getenv("GEMINI_API_KEY", "").strip())
    return {
        "status": "ok",
        "app": "BoloKhata",
        "ai_key_configured": openai_set or gemini_set,
        "mode": "llm-enhanced" if (openai_set or gemini_set) else "offline-hinglish-nlp",
    }


@app.get("/api/ledger")
def get_ledger():
    return {
        "summary": get_dashboard_summary(),
        "customers": list_customers_with_balances(),
        "transactions": list_recent_transactions(limit=30),
    }


@app.post("/api/voice-command")
def process_voice_command(payload: VoiceCommandRequest):
    parsed = parse_voice_command(payload.transcript)

    if parsed.intent in ("udhar", "jama", "cash_sale", "upi_sale"):
        if parsed.amount is None or parsed.amount <= 0:
            reply = (
                "Kripya rakam batayein, jaise 250 rupaye."
                if payload.language == "hi-IN"
                else "Please include an amount, for example 250 rupees."
            )
            return {
                "status": "needs_clarification",
                "parsed": parsed.to_dict(),
                "reply_text": reply,
                "ledger": get_ledger(),
            }

        tx = record_transaction(
            tx_type=parsed.intent,
            amount=parsed.amount,
            customer_name=parsed.customer_name,
            items=parsed.items,
            raw_transcript=payload.transcript,
            source="voice",
        )
        reply = _format_reply(
            intent=parsed.intent,
            language=payload.language,
            customer_name=tx["customer_name"],
            amount=tx["amount"],
            balance=tx["customer_balance"],
        )
        return {
            "status": "recorded",
            "parsed": parsed.to_dict(),
            "transaction": tx,
            "reply_text": reply,
            "ledger": get_ledger(),
        }

    if parsed.intent == "check_balance":
        cust = get_customer_balance_by_name(parsed.customer_name)
        reply = _format_reply(
            intent="check_balance",
            language=payload.language,
            customer_name=cust["name"] if cust else parsed.customer_name,
            balance=cust["balance"] if cust else None,
        )
        return {
            "status": "answered",
            "parsed": parsed.to_dict(),
            "customer": cust,
            "reply_text": reply,
            "ledger": get_ledger(),
        }

    if parsed.intent == "summary":
        summary = get_dashboard_summary()
        reply = _format_reply(
            intent="summary",
            language=payload.language,
            summary=summary,
        )
        return {
            "status": "answered",
            "parsed": parsed.to_dict(),
            "reply_text": reply,
            "ledger": get_ledger(),
        }

    reply = _format_reply(intent="unknown", language=payload.language)
    return {
        "status": "unrecognized",
        "parsed": parsed.to_dict(),
        "reply_text": reply,
        "ledger": get_ledger(),
    }


@app.post("/api/transactions")
def create_manual_transaction(payload: ManualTransactionRequest):
    tx = record_transaction(
        tx_type=payload.tx_type,
        amount=payload.amount,
        customer_name=payload.customer_name,
        items=payload.items,
        raw_transcript="Manual entry",
        source="manual",
    )
    return {"status": "recorded", "transaction": tx, "ledger": get_ledger()}


@app.delete("/api/transactions/{tx_id}")
def remove_transaction(tx_id: int):
    deleted = delete_transaction(tx_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Transaction not found")
    return {"status": "deleted", "ledger": get_ledger()}
