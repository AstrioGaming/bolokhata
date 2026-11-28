# BoloKhata — 3-Minute YouTube Demo Script

**Target Length:** 2 min 30 sec (under the 3-minute limit)  
**Setup:** Open `http://localhost:3000` in Chrome/Edge (with mic allowed), and have a terminal ready showing `docker compose up`.

---

## 0:00 – 0:30 | The Problem & Hook
- **Visual:** Show `http://localhost:3000` (BoloKhata main screen).
- **Say:** "In India, over 12 million kirana stores and street vendors manage daily *udhar* (credit) and cash sales. During rush hour, typing names and numbers into a ledger app is slow, so shopkeepers either write on paper scraps or forget entries. Meet **BoloKhata** — a voice-first ledger where the entire workflow happens by speaking."

## 0:30 – 1:15 | Live Voice Flow #1: Recording Udhar (Hinglish)
- **Visual:** Click **Tap & Speak** (with `Hinglish / हिंदी (hi-IN)` selected).
- **Speak:** *"Ramesh ko 250 rupaye udhar likho"*
- **Show:**
  1. Live transcript appears.
  2. BoloKhata parses `intent: udhar`, `customer: Ramesh`, `amount: ₹250`.
  3. Ramesh's balance updates immediately from ₹400 to ₹650.
  4. BoloKhata speaks back confirmation in Hinglish.

## 1:15 – 1:55 | Live Voice Flow #2: Payment, UPI Sale & Balance Check
- **Speak:** *"2 kilo chawal 120 rupaye UPI sale"* → Show Cash + UPI Sales metric jump.
- **Speak:** *"Ramesh ne 150 rupaye diye"* → Show Ramesh's balance drop from ₹650 to ₹500.
- **Speak:** *"Ramesh ka hisab batao"* → Show BoloKhata speaking back Ramesh's exact ₹500 balance.

## 1:55 – 2:20 | End-to-End Action: WhatsApp + UPI Reminder
- **Visual:** Click the **WhatsApp** button next to Ramesh's card.
- **Show:** Pre-filled Hindi payment reminder with a `upi://pay` link ready to send to the customer.
- **Show:** Click **Undo** on a test transaction to demonstrate safe error recovery.

## 2:20 – 2:45 | Zero-Key Architecture & Docker Compose
- **Visual:** Briefly show `docker-compose.yml` and the `Offline Hinglish NLP Ready (No Key Needed)` badge.
- **Say:** "BoloKhata starts with a single `docker compose up` command and requires zero API keys—powered by browser speech APIs and a deterministic Hinglish parser, with optional LLM enhancement. Thank you!"
