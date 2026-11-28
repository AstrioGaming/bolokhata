"""Generate a clean, text-readable Pitch Deck PDF for BoloKhata."""

from pathlib import Path
from fpdf import FPDF


class DeckPDF(FPDF):
    def header(self):
        self.set_font("Helvetica", "B", 10)
        self.set_text_color(120, 120, 120)
        self.cell(0, 8, "BoloKhata | Voice-First Kirana Ledger for India", align="R", new_x="LMARGIN", new_y="NEXT")
        self.ln(2)

    def footer(self):
        self.set_y(-14)
        self.set_font("Helvetica", "I", 9)
        self.set_text_color(140, 140, 140)
        self.cell(0, 8, f"Page {self.page_no()}", align="C")


def add_slide(pdf: DeckPDF, title: str, subtitle: str, bullets: list[str]) -> None:
    pdf.add_page()
    pdf.set_x(pdf.l_margin)
    pdf.set_font("Helvetica", "B", 22)
    pdf.set_text_color(230, 106, 23)
    pdf.multi_cell(pdf.epw, 10, title, new_x="LMARGIN", new_y="NEXT")

    pdf.set_x(pdf.l_margin)
    pdf.set_font("Helvetica", "I", 12)
    pdf.set_text_color(90, 90, 90)
    pdf.multi_cell(pdf.epw, 7, subtitle, new_x="LMARGIN", new_y="NEXT")
    pdf.ln(6)

    pdf.set_font("Helvetica", "", 12)
    pdf.set_text_color(30, 30, 30)
    for item in bullets:
        pdf.set_x(pdf.l_margin)
        pdf.multi_cell(pdf.epw, 7, f"- {item}", new_x="LMARGIN", new_y="NEXT")
        pdf.ln(3)


def main() -> None:
    pdf = DeckPDF()
    pdf.set_auto_page_break(auto=True, margin=18)

    add_slide(
        pdf,
        "1. BoloKhata: Voice-First Ledger for India's Kiranas",
        "Theme: Livelihoods and Small Business",
        [
            "One-line pitch: Speak a transaction in Hindi, Hinglish, or English and BoloKhata updates your customer udhar khata, logs cash/UPI sales, speaks confirmation, and prepares a WhatsApp UPI reminder.",
            "Core flow: Tap Mic -> Speak ('Ramesh ko 250 rupaye udhar likho') -> Deterministic Hinglish NLP + SQLite update -> Voice readback -> One-tap WhatsApp payment reminder.",
            "Built for zero-friction adoption: runs via a single 'docker compose up' with zero required API keys.",
        ],
    )

    add_slide(
        pdf,
        "2. Problem & Solution",
        "Replacing paper scraps and slow form-filling with natural speech",
        [
            "Who has the problem: Neighborhood kirana stores, vegetable/fruit vendors, tea stalls, and small service shops handling 100-300 rapid counter transactions daily.",
            "Why current tools fail: Existing digital khata apps require typing customer names, tapping multiple screens, and navigating English-heavy menus while customers wait in line.",
            "Consequence: Shopkeepers fall back to paper notebooks, forget udhar entries, and lose 5-10% of credit receivables.",
            "How BoloKhata solves it: Hands-free, sub-second voice logging in Hinglish/Hindi/English with instant voice confirmation and one-tap WhatsApp + UPI collection.",
        ],
    )

    add_slide(
        pdf,
        "3. Who It Is For & Addressable Market",
        "Serving India's massive unorganized retail and micro-business backbone",
        [
            "Primary users: 12M+ kirana stores and 63M+ MSMEs/micro-merchants across Tier 1, Tier 2, and Tier 3 India.",
            "Initial beachhead (SAM): ~8M smartphone-enabled urban & semi-urban kirana and convenience merchants already using WhatsApp and UPI QR codes.",
            "Target Year-1 capture (SOM): 50,000 active weekly merchants across 5 high-density retail clusters (e.g., Delhi NCR, Jaipur, Indore, Pune, Lucknow).",
            "User persona: 'Rajesh ji', 38, runs a neighborhood kirana store, speaks Hinglish/Hindi, uses WhatsApp and PhonePe daily, but dislikes typing.",
        ],
    )

    add_slide(
        pdf,
        "4. Technical Architecture & Third-Party Dependencies",
        "Designed for resilience, low cost, and offline-first reliability",
        [
            "Speech-to-Text & TTS: Browser Web Speech API (hi-IN / en-IN) for zero-cost real-time voice in the prototype; production roadmap adds Bhashini / Sarvam / Whisper-small.",
            "NLP Engine: Built-in deterministic Hinglish/Hindi/English parser (0 API cost, <5ms latency) with optional OpenAI/Gemini LLM fallback when keys are provided.",
            "Cost & Availability Risk #1 (LLM API cost/outage): Mitigated because 90%+ of routine kirana commands ('X ko Y udhar') resolve locally without any paid LLM call.",
            "Cost & Availability Risk #2 (Cloud STT limits/latency): Mitigated by on-device Web Speech API + fallback text/tap input + local SQLite persistence.",
            "Payment/Messaging Dependencies: Uses standard deep links (wa.me and upi://pay) with zero per-message BSP fees in v1.",
        ],
    )

    add_slide(
        pdf,
        "5. Launch & Go-To-Market Plan",
        "Reaching our first 1,000 kiranas and scaling sustainably",
        [
            "Phase 1 (Weeks 1-4): Field pilot with 50 kirana stores in 2 local markets; onboard in 2 minutes by importing top 10 udhar customers via voice.",
            "Phase 2 (Months 2-4): Viral WhatsApp loop -- every payment reminder sent by a shopkeeper includes a subtle 'Sent via BoloKhata' footer reaching local customers and neighboring merchants.",
            "Phase 3 (Months 5-12): Partner with FMCG distributors, UPI soundbox resellers, and ONDC seller apps to bundle BoloKhata as a free voice assistant.",
            "Monetization: Core voice khata stays free forever; revenue from BoloKhata Pro (multi-staff sync, GST/inventory voice billing, automated WhatsApp Business reminders at Rs 99/month).",
        ],
    )

    out_path = Path(__file__).parent / "BoloKhata_Pitch_Deck.pdf"
    pdf.output(str(out_path))
    print(f"Generated {out_path} ({out_path.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
