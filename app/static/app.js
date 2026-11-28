const micBtn = document.getElementById("micBtn");
const micLabel = document.getElementById("micLabel");
const langSelect = document.getElementById("langSelect");
const ttsToggle = document.getElementById("ttsToggle");
const nlpBadge = document.getElementById("nlpBadge");
const transcriptText = document.getElementById("transcriptText");
const replyText = document.getElementById("replyText");
const parsedMeta = document.getElementById("parsedMeta");
const commandInput = document.getElementById("commandInput");
const sendCommandBtn = document.getElementById("sendCommandBtn");
const customerList = document.getElementById("customerList");
const txList = document.getElementById("txList");

const metricUdhar = document.getElementById("metricUdhar");
const metricSales = document.getElementById("metricSales");
const metricJama = document.getElementById("metricJama");
const metricCount = document.getElementById("metricCount");

const reminderModal = document.getElementById("reminderModal");
const closeModalBtn = document.getElementById("closeModalBtn");
const modalCustomerInfo = document.getElementById("modalCustomerInfo");
const whatsappPreview = document.getElementById("whatsappPreview");
const copyReminderBtn = document.getElementById("copyReminderBtn");
const openWhatsappLink = document.getElementById("openWhatsappLink");

let ttsEnabled = true;
let recognition = null;
let isListening = false;

const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;

function formatINR(amount) {
  const num = Number(amount || 0);
  return "₹" + num.toLocaleString("en-IN", { maximumFractionDigits: 2 });
}

function speakReply(text) {
  if (!ttsEnabled || !("speechSynthesis" in window) || !text) return;
  window.speechSynthesis.cancel();
  const utter = new SpeechSynthesisUtterance(text);
  utter.lang = langSelect.value;
  utter.rate = 1.0;
  window.speechSynthesis.speak(utter);
}

async function fetchHealth() {
  try {
    const res = await fetch("/api/health");
    const data = await res.json();
    if (data.ai_key_configured) {
      nlpBadge.textContent = "LLM Enhanced Mode Active";
    } else {
      nlpBadge.textContent = "Offline Hinglish NLP Ready (No Key Needed)";
    }
  } catch {
    nlpBadge.textContent = "Server Offline";
  }
}

async function fetchLedger() {
  const res = await fetch("/api/ledger");
  const data = await res.json();
  renderLedger(data);
}

function renderLedger(data) {
  const { summary, customers, transactions } = data;
  metricUdhar.textContent = formatINR(summary.outstanding_udhar);
  metricSales.textContent = formatINR(summary.total_sales);
  metricJama.textContent = formatINR(summary.total_jama);
  metricCount.textContent = String(summary.tx_count);

  if (!customers.length) {
    customerList.innerHTML = `<p class="customer-meta">No customer accounts yet. Speak an udhar entry to create one!</p>`;
  } else {
    customerList.innerHTML = customers
      .map((c) => {
        const due = Number(c.balance || 0);
        const badgeClass = due > 0 ? "balance-due" : "balance-clear";
        const badgeText = due > 0 ? `${formatINR(due)} Baaki` : "Settled";
        return `
          <div class="customer-item">
            <div>
              <div class="customer-name">${escapeHtml(c.name)}</div>
              <div class="customer-meta">${c.tx_count} entries · Udhar ${formatINR(c.total_udhar)} · Jama ${formatINR(c.total_jama)}</div>
            </div>
            <div class="customer-actions">
              <span class="balance-badge ${badgeClass}">${badgeText}</span>
              ${
                due > 0
                  ? `<button class="btn-secondary" type="button" onclick="openReminder('${escapeAttr(c.name)}', ${due}, '${escapeAttr(c.phone || "")}')">WhatsApp</button>`
                  : ""
              }
            </div>
          </div>
        `;
      })
      .join("");
  }

  if (!transactions.length) {
    txList.innerHTML = `<p class="customer-meta">No transactions logged yet.</p>`;
  } else {
    const labels = {
      udhar: "Udhar",
      jama: "Jama",
      upi_sale: "UPI Sale",
      cash_sale: "Cash Sale",
    };
    txList.innerHTML = transactions
      .map((tx) => {
        return `
          <div class="tx-item">
            <div>
              <div>
                <span class="tx-badge tx-${tx.tx_type}">${labels[tx.tx_type] || tx.tx_type}</span>
                <strong>${escapeHtml(tx.customer_name)}</strong>
                ${tx.items ? `<span class="customer-meta">· ${escapeHtml(tx.items)}</span>` : ""}
              </div>
              <div class="tx-transcript">"${escapeHtml(tx.raw_transcript || "")}"</div>
            </div>
            <div class="tx-right">
              <span class="tx-amount">${formatINR(tx.amount)}</span>
              <button class="btn-undo" type="button" onclick="undoTransaction(${tx.id})">Undo</button>
            </div>
          </div>
        `;
      })
      .join("");
  }
}

async function runVoiceCommand(transcript) {
  const clean = transcript.trim();
  if (!clean) return;

  transcriptText.textContent = clean;
  transcriptText.classList.remove("muted");
  replyText.textContent = "Processing...";

  try {
    const res = await fetch("/api/voice-command", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        transcript: clean,
        language: langSelect.value,
      }),
    });
    const data = await res.json();
    replyText.textContent = data.reply_text;
    speakReply(data.reply_text);

    if (data.parsed) {
      parsedMeta.classList.remove("hidden");
      parsedMeta.innerHTML = `
        <span class="meta-tag">Intent: <strong>${escapeHtml(data.parsed.intent)}</strong></span>
        <span class="meta-tag">Customer: <strong>${escapeHtml(data.parsed.customer_name)}</strong></span>
        ${data.parsed.amount ? `<span class="meta-tag">Amount: <strong>${formatINR(data.parsed.amount)}</strong></span>` : ""}
        <span class="meta-tag">Engine: ${escapeHtml(data.parsed.parser_mode)}</span>
      `;
    }

    if (data.ledger) {
      renderLedger(data.ledger);
    }
  } catch {
    replyText.textContent = "Could not reach BoloKhata server.";
  }
}

async function undoTransaction(txId) {
  const res = await fetch(`/api/transactions/${txId}`, { method: "DELETE" });
  if (res.ok) {
    const data = await res.json();
    renderLedger(data.ledger);
  }
}

window.undoTransaction = undoTransaction;

window.openReminder = function openReminder(name, amount, phone) {
  const cleanPhone = (phone || "").replace(/[^0-9]/g, "");
  const msg = `Namaste ${name} ji,\nAapka BoloKhata kirana baaki ${formatINR(amount)} hai.\nKripya UPI se payment karein: upi://pay?pa=kirana@upi&pn=BoloKhataStore&am=${amount}\nDhanyavaad!`;
  modalCustomerInfo.textContent = `Customer: ${name} · Pending Balance: ${formatINR(amount)}`;
  whatsappPreview.value = msg;
  const waBase = cleanPhone ? `https://wa.me/${cleanPhone}` : "https://wa.me/";
  openWhatsappLink.href = `${waBase}?text=${encodeURIComponent(msg)}`;
  reminderModal.classList.remove("hidden");
};

closeModalBtn.addEventListener("click", () => reminderModal.classList.add("hidden"));
copyReminderBtn.addEventListener("click", async () => {
  await navigator.clipboard.writeText(whatsappPreview.value);
  copyReminderBtn.textContent = "Copied!";
  setTimeout(() => (copyReminderBtn.textContent = "Copy Message"), 1500);
});

ttsToggle.addEventListener("click", () => {
  ttsEnabled = !ttsEnabled;
  ttsToggle.textContent = ttsEnabled ? "🔊 Voice Reply: ON" : "🔇 Voice Reply: OFF";
  if (!ttsEnabled && "speechSynthesis" in window) {
    window.speechSynthesis.cancel();
  }
});

sendCommandBtn.addEventListener("click", () => {
  const val = commandInput.value;
  if (val.trim()) {
    runVoiceCommand(val);
    commandInput.value = "";
  }
});

commandInput.addEventListener("keydown", (e) => {
  if (e.key === "Enter") {
    sendCommandBtn.click();
  }
});

document.querySelectorAll(".chip").forEach((chip) => {
  chip.addEventListener("click", () => {
    const cmd = chip.getAttribute("data-cmd");
    runVoiceCommand(cmd);
  });
});

micBtn.addEventListener("click", () => {
  if (!SpeechRecognition) {
    replyText.textContent = "Browser speech recognition is unavailable here. Use the text box or sample voice buttons below!";
    return;
  }

  if (isListening && recognition) {
    recognition.stop();
    return;
  }

  recognition = new SpeechRecognition();
  recognition.lang = langSelect.value;
  recognition.interimResults = true;
  recognition.maxAlternatives = 1;

  recognition.onstart = () => {
    isListening = true;
    micBtn.classList.add("listening");
    micLabel.textContent = "Listening... Speak now";
  };

  recognition.onresult = (event) => {
    const result = event.results[event.results.length - 1];
    const spoken = result[0].transcript;
    transcriptText.textContent = spoken;
    transcriptText.classList.remove("muted");
    if (result.isFinal) {
      runVoiceCommand(spoken);
    }
  };

  recognition.onerror = (event) => {
    replyText.textContent = `Mic error (${event.error}). You can still type or click a sample command below.`;
  };

  recognition.onend = () => {
    isListening = false;
    micBtn.classList.remove("listening");
    micLabel.textContent = "Tap & Speak";
  };

  recognition.start();
});

function escapeHtml(str) {
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function escapeAttr(str) {
  return String(str).replace(/'/g, "\\'");
}

fetchHealth();
fetchLedger();
