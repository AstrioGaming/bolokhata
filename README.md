# BoloKhata (बोलोखाता) — Voice-First Kirana Ledger for India

> **Theme:** Livelihoods and Small Business  
> **Core Flow:** Speak a shop transaction in Hindi, Hinglish, or English → BoloKhata parses the intent, customer, amount, and items → updates the SQLite ledger → speaks back confirmation → lets the shopkeeper send a one-tap WhatsApp + UPI payment reminder.

## Why BoloKhata?
India's 12M+ kirana stores and street vendors handle hundreds of fast, noisy counter transactions daily. Typing customer names and amounts into ledger apps slows down checkout and leads to forgotten *udhar* (credit) entries. **BoloKhata** replaces typing and form-filling with a single voice-first loop.

## Quick Start (Docker Compose — Zero API Keys Required)

```bash
docker compose up --build
```

Open **http://localhost:3000** in your browser.

- **No `.env` file or secret keys needed**: BoloKhata runs 100% out of the box using browser Web Speech API (`hi-IN` / `en-IN`), Web Speech Synthesis readback, and a built-in deterministic Hinglish/Hindi/English NLP parser.
- **Optional AI Enhancement**: Copy `.env.example` to `.env` and add `OPENAI_API_KEY` or `GEMINI_API_KEY` if you want LLM fallback for complex multi-item utterances.

## Local Development (Without Docker)

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate | Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 3000 --reload
```

Run tests:
```bash
pytest -v
```

## Example Voice Commands
- **Udhar (Credit):** `"Ramesh ko 250 rupaye udhar likho"` / `"Add 450 credit for Priya"`
- **Jama (Payment Received):** `"Ramesh ne 100 rupaye diye"` / `"Suresh paid 200"`
- **Quick Sale (Cash / UPI):** `"2 kilo chawal 120 rupaye UPI sale"` / `"190 cash sale"`
- **Balance Check:** `"Ramesh ka hisab batao"` / `"How much does Suresh owe?"`
- **Daily Summary:** `"Aaj ki kamai kitni hui?"`

## Project Structure
- `app/main.py` — FastAPI server, API routes, and static UI serving
- `app/nlp_parser.py` — Deterministic Hinglish/Hindi/English parser + optional OpenAI/Gemini hook
- `app/database.py` — SQLite persistence with automatic initial demo seed
- `app/static/` — Voice-first web UI (`index.html`, `styles.css`, `app.js`)
- `docs/BoloKhata_Pitch_Deck.pdf` — Hackathon pitch deck PDF
- `docs/DEMO_SCRIPT.md` — 3-minute YouTube demo guide
