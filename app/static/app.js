"use strict";

const inrFormatter = new Intl.NumberFormat("en-IN", {
  style: "currency",
  currency: "INR",
  maximumFractionDigits: 2,
});

function formatINR(value) {
  const num = Number(value || 0);
  return inrFormatter.format(Number.isFinite(num) ? num : 0);
}

function formatDateTime(isoString) {
  if (!isoString) return "—";
  const parsed = new Date(isoString);
  if (Number.isNaN(parsed.getTime())) return isoString;
  return parsed.toLocaleString("en-IN", {
    day: "2-digit",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function createRequestId() {
  if (window.crypto && typeof window.crypto.randomUUID === "function") {
    return window.crypto.randomUUID();
  }
  return `req-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
}

// Navigation & Views
const pageTitle = document.getElementById("page-title");
const navButtons = document.querySelectorAll("[data-view]");
const jumpButtons = document.querySelectorAll("[data-jump]");
const viewSections = {
  overview: document.getElementById("view-overview"),
  voice: document.getElementById("view-voice"),
  customers: document.getElementById("view-customers"),
  transactions: document.getElementById("view-transactions"),
};
const viewTitles = {
  overview: "Overview",
  voice: "Voice Khata",
  customers: "Customers",
  transactions: "Transactions",
};

// Header & Notifications
const healthPill = document.getElementById("health-pill");
const notificationBanner = document.getElementById("notification-banner");
const notificationText = document.getElementById("notification-text");
const notificationClose = document.getElementById("notification-close");

// Overview Elements
const kpiOutstanding = document.getElementById("kpi-outstanding");
const kpiPayments = document.getElementById("kpi-payments");
const kpiCustomers = document.getElementById("kpi-customers");
const kpiTransactions = document.getElementById("kpi-transactions");
const overviewCustomersList = document.getElementById("overview-customers-list");
const overviewRecentList = document.getElementById("overview-recent-list");
const overviewGoVoice = document.getElementById("overview-go-voice");

// Voice Khata Elements
const speechLangSelect = document.getElementById("speech-lang");
const micBtn = document.getElementById("mic-btn");
const micBtnLabel = document.getElementById("mic-btn-label");
const voiceStatePill = document.getElementById("voice-state-pill");
const voiceStatusText = document.getElementById("voice-status-text");
const transcriptInput = document.getElementById("transcript-input");
const parseBtn = document.getElementById("parse-btn");
const clearBtn = document.getElementById("clear-btn");
const sampleChips = document.querySelectorAll(".chip[data-phrase]");

// Confirmation Card
const confirmCard = document.getElementById("confirm-card");
const confirmBadge = document.getElementById("confirm-badge");
const parseWarning = document.getElementById("parse-warning");
const newCustomerHint = document.getElementById("new-customer-hint");
const confirmForm = document.getElementById("confirm-form");
const confirmCustomer = document.getElementById("confirm-customer");
const confirmAmount = document.getElementById("confirm-amount");
const confirmType = document.getElementById("confirm-type");
const confirmDescription = document.getElementById("confirm-description");
const confirmSaveBtn = document.getElementById("confirm-save-btn");
const cancelConfirmBtn = document.getElementById("cancel-confirm-btn");

// Balance Query Card
const balanceQueryCard = document.getElementById("balance-query-card");
const balanceQueryText = document.getElementById("balance-query-text");
const balanceStatsGrid = document.getElementById("balance-stats-grid");
const bqOutstanding = document.getElementById("bq-outstanding");
const bqCredit = document.getElementById("bq-credit");
const bqPayments = document.getElementById("bq-payments");
const bqCount = document.getElementById("bq-count");
const bqRecentWrap = document.getElementById("bq-recent-wrap");
const bqRecentList = document.getElementById("bq-recent-list");
const speakBalanceBtn = document.getElementById("speak-balance-btn");

// Customers View Elements
const customerSearchInput = document.getElementById("customer-search-input");
const customersTableBody = document.getElementById("customers-table-body");
const customersMobileCards = document.getElementById("customers-mobile-cards");
const customerDetailCard = document.getElementById("customer-detail-card");
const detailHeading = document.getElementById("detail-heading");
const detailMeta = document.getElementById("detail-meta");
const detailOutstanding = document.getElementById("detail-outstanding");
const detailCredit = document.getElementById("detail-credit");
const detailPayments = document.getElementById("detail-payments");
const detailCount = document.getElementById("detail-count");
const detailTransactions = document.getElementById("detail-transactions");
const closeDetailBtn = document.getElementById("close-detail-btn");

// Transactions View Elements
const txTypeFilter = document.getElementById("tx-type-filter");
const txSearchInput = document.getElementById("tx-search-input");
const transactionsTableBody = document.getElementById("transactions-table-body");
const transactionsMobileCards = document.getElementById("transactions-mobile-cards");

let activeRequestId = null;
let lastSpokenMessage = "";
let recognition = null;
let isListening = false;

function switchView(viewName) {
  if (!viewSections[viewName]) return;
  for (const [key, section] of Object.entries(viewSections)) {
    section.classList.toggle("hidden", key !== viewName);
  }
  for (const btn of navButtons) {
    btn.classList.toggle("active", btn.dataset.view === viewName);
  }
  pageTitle.textContent = viewTitles[viewName] || "Overview";
}

function showBanner(message, type = "ok") {
  notificationBanner.className = `banner ${type === "err" ? "banner-err" : "banner-ok"}`;
  notificationText.textContent = message;
}

function hideBanner() {
  notificationBanner.classList.add("hidden");
}

function setVoiceState(state, message) {
  const map = {
    idle: { label: "Ready", cls: "pill-idle" },
    listening: { label: "Listening", cls: "pill-pending" },
    processing: { label: "Processing", cls: "pill-pending" },
    success: { label: "Recognized", cls: "pill-ok" },
    error: { label: "Error", cls: "pill-err" },
  };
  const cfg = map[state] || map.idle;
  voiceStatePill.className = `pill ${cfg.cls}`;
  voiceStatePill.textContent = cfg.label;
  voiceStatusText.textContent = message;
}

function speakText(text) {
  lastSpokenMessage = text;
  if (!("speechSynthesis" in window)) {
    return;
  }
  try {
    window.speechSynthesis.cancel();
    const utterance = new SpeechSynthesisUtterance(text);
    const voices = window.speechSynthesis.getVoices();
    const teVoice = voices.find((v) => v.lang && v.lang.toLowerCase().startsWith("te"));
    const enInVoice = voices.find((v) => v.lang && v.lang.toLowerCase() === "en-in");
    if (teVoice && speechLangSelect.value === "te-IN") {
      utterance.voice = teVoice;
      utterance.lang = teVoice.lang;
    } else if (enInVoice) {
      utterance.voice = enInVoice;
      utterance.lang = enInVoice.lang;
    } else {
      utterance.lang = "en-IN";
    }
    window.speechSynthesis.speak(utterance);
  } catch {
    // Spoken output is best-effort; text response is always displayed.
  }
}

async function checkHealth() {
  try {
    const res = await fetch("/health");
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();
    if (data.status === "ok") {
      healthPill.className = "pill pill-ok";
      healthPill.textContent = "System Online";
      return;
    }
    throw new Error("Unexpected response");
  } catch {
    healthPill.className = "pill pill-err";
    healthPill.textContent = "Backend Offline";
  }
}

async function refreshAllData() {
  await Promise.all([refreshOverview(), refreshCustomersView(), refreshTransactionsView()]);
}

async function refreshOverview() {
  try {
    const [sumRes, custRes, txRes] = await Promise.all([
      fetch("/api/summary"),
      fetch("/api/customers"),
      fetch("/api/transactions?limit=8"),
    ]);
    if (!sumRes.ok || !custRes.ok || !txRes.ok) {
      throw new Error("Failed to load overview data.");
    }
    const summary = await sumRes.json();
    const customersData = await custRes.json();
    const txData = await txRes.json();

    kpiOutstanding.textContent = formatINR(summary.total_outstanding);
    kpiPayments.textContent = formatINR(summary.total_payments);
    kpiCustomers.textContent = String(summary.customer_count);
    kpiTransactions.textContent = String(summary.transaction_count);

    const outstandingCustomers = (customersData.customers || []).filter((c) => c.balance > 0);
    renderOverviewCustomers(outstandingCustomers);
    renderStackTransactions(overviewRecentList, txData.transactions || [], "No transactions recorded yet.");
  } catch (err) {
    showBanner(`Could not load overview: ${err.message}`, "err");
  }
}

function renderOverviewCustomers(customers) {
  overviewCustomersList.replaceChildren();
  if (!customers.length) {
    const p = document.createElement("p");
    p.className = "empty-state";
    p.textContent = "No customers with outstanding balances.";
    overviewCustomersList.appendChild(p);
    return;
  }

  for (const cust of customers.slice(0, 6)) {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "list-item list-item-btn";
    btn.addEventListener("click", () => {
      switchView("customers");
      openCustomerDetail(cust.id);
    });

    const left = document.createElement("div");
    const title = document.createElement("span");
    title.className = "item-title";
    title.textContent = cust.name;
    const sub = document.createElement("span");
    sub.className = "item-sub";
    sub.textContent = `${cust.transaction_count} transaction${cust.transaction_count === 1 ? "" : "s"}`;
    left.append(title, sub);

    const right = document.createElement("strong");
    right.className = "amount-credit";
    right.textContent = formatINR(cust.balance);

    btn.append(left, right);
    overviewCustomersList.appendChild(btn);
  }
}

function renderStackTransactions(container, transactions, emptyMessage) {
  container.replaceChildren();
  if (!transactions.length) {
    const p = document.createElement("p");
    p.className = "empty-state";
    p.textContent = emptyMessage;
    container.appendChild(p);
    return;
  }

  for (const tx of transactions) {
    const row = document.createElement("div");
    row.className = "list-item";

    const left = document.createElement("div");
    const title = document.createElement("span");
    title.className = "item-title";
    const who = tx.customer_name ? `${tx.customer_name} • ` : "";
    title.textContent = `${who}${tx.transaction_type === "credit" ? "Credit" : "Payment"}`;
    const sub = document.createElement("span");
    sub.className = "item-sub";
    sub.textContent = `${tx.description || "No note"} • ${formatDateTime(tx.created_at)}`;
    left.append(title, sub);

    const right = document.createElement("strong");
    right.className = tx.transaction_type === "credit" ? "amount-credit" : "amount-payment";
    right.textContent = `${tx.transaction_type === "credit" ? "+" : "-"}${formatINR(tx.amount)}`;

    row.append(left, right);
    container.appendChild(row);
  }
}

async function refreshCustomersView() {
  const query = customerSearchInput.value.trim();
  const url = query ? `/api/customers?search=${encodeURIComponent(query)}` : "/api/customers";
  try {
    const res = await fetch(url);
    if (!res.ok) throw new Error("Failed to load customers.");
    const data = await res.json();
    renderCustomersTable(data.customers || []);
  } catch (err) {
    showBanner(err.message, "err");
  }
}

function renderCustomersTable(customers) {
  customersTableBody.replaceChildren();
  customersMobileCards.replaceChildren();

  if (!customers.length) {
    const tr = document.createElement("tr");
    const td = document.createElement("td");
    td.colSpan = 5;
    td.className = "empty-cell";
    td.textContent = "No customers match your search.";
    tr.appendChild(td);
    customersTableBody.appendChild(tr);

    const p = document.createElement("p");
    p.className = "empty-state";
    p.textContent = "No customers match your search.";
    customersMobileCards.appendChild(p);
    return;
  }

  for (const cust of customers) {
    // Desktop row
    const tr = document.createElement("tr");

    const tdName = document.createElement("td");
    const nameStrong = document.createElement("strong");
    nameStrong.textContent = cust.name;
    tdName.appendChild(nameStrong);

    const tdBal = document.createElement("td");
    tdBal.className = cust.balance > 0 ? "amount-credit" : "amount-payment";
    tdBal.textContent = formatINR(cust.balance);

    const tdLast = document.createElement("td");
    tdLast.textContent = formatDateTime(cust.last_transaction_at);

    const tdCount = document.createElement("td");
    tdCount.textContent = String(cust.transaction_count);

    const tdAction = document.createElement("td");
    const viewBtn = document.createElement("button");
    viewBtn.type = "button";
    viewBtn.className = "btn btn-secondary";
    viewBtn.textContent = "View Ledger";
    viewBtn.addEventListener("click", () => openCustomerDetail(cust.id));
    tdAction.appendChild(viewBtn);

    tr.append(tdName, tdBal, tdLast, tdCount, tdAction);
    customersTableBody.appendChild(tr);

    // Mobile card
    const card = document.createElement("button");
    card.type = "button";
    card.className = "list-item list-item-btn";
    card.addEventListener("click", () => openCustomerDetail(cust.id));

    const left = document.createElement("div");
    const title = document.createElement("span");
    title.className = "item-title";
    title.textContent = cust.name;
    const sub = document.createElement("span");
    sub.className = "item-sub";
    sub.textContent = `${cust.transaction_count} entries • Last: ${formatDateTime(cust.last_transaction_at)}`;
    left.append(title, sub);

    const right = document.createElement("strong");
    right.className = cust.balance > 0 ? "amount-credit" : "amount-payment";
    right.textContent = formatINR(cust.balance);

    card.append(left, right);
    customersMobileCards.appendChild(card);
  }
}

async function openCustomerDetail(customerId) {
  try {
    const res = await fetch(`/api/customers/${customerId}/ledger`);
    if (!res.ok) throw new Error("Customer ledger not found.");
    const data = await res.json();
    const c = data.customer;

    detailHeading.textContent = `${c.name} — Ledger`;
    detailMeta.textContent = `Created ${formatDateTime(c.created_at)}`;
    detailOutstanding.textContent = formatINR(c.balance);
    detailCredit.textContent = formatINR(c.total_credit);
    detailPayments.textContent = formatINR(c.total_payments);
    detailCount.textContent = String(c.transaction_count);

    renderStackTransactions(detailTransactions, data.transactions || [], "No transactions for this customer.");
    customerDetailCard.classList.remove("hidden");
    customerDetailCard.scrollIntoView({ behavior: "smooth", block: "nearest" });
  } catch (err) {
    showBanner(err.message, "err");
  }
}

async function refreshTransactionsView() {
  const params = new URLSearchParams({ limit: "100" });
  if (txTypeFilter.value) params.set("transaction_type", txTypeFilter.value);
  if (txSearchInput.value.trim()) params.set("search", txSearchInput.value.trim());

  try {
    const res = await fetch(`/api/transactions?${params.toString()}`);
    if (!res.ok) throw new Error("Failed to load transactions.");
    const data = await res.json();
    renderTransactionsTable(data.transactions || []);
  } catch (err) {
    showBanner(err.message, "err");
  }
}

function renderTransactionsTable(transactions) {
  transactionsTableBody.replaceChildren();
  transactionsMobileCards.replaceChildren();

  if (!transactions.length) {
    const tr = document.createElement("tr");
    const td = document.createElement("td");
    td.colSpan = 5;
    td.className = "empty-cell";
    td.textContent = "No matching transactions found.";
    tr.appendChild(td);
    transactionsTableBody.appendChild(tr);

    const p = document.createElement("p");
    p.className = "empty-state";
    p.textContent = "No matching transactions found.";
    transactionsMobileCards.appendChild(p);
    return;
  }

  for (const tx of transactions) {
    const isCredit = tx.transaction_type === "credit";

    // Desktop row
    const tr = document.createElement("tr");
    const tdCust = document.createElement("td");
    tdCust.textContent = tx.customer_name;

    const tdType = document.createElement("td");
    const badge = document.createElement("span");
    badge.className = `pill ${isCredit ? "badge-credit" : "badge-payment"}`;
    badge.textContent = isCredit ? "Credit" : "Payment";
    tdType.appendChild(badge);

    const tdAmt = document.createElement("td");
    tdAmt.className = isCredit ? "amount-credit" : "amount-payment";
    tdAmt.textContent = `${isCredit ? "+" : "-"}${formatINR(tx.amount)}`;

    const tdDate = document.createElement("td");
    tdDate.textContent = formatDateTime(tx.created_at);

    const tdDesc = document.createElement("td");
    tdDesc.textContent = tx.description || "—";

    tr.append(tdCust, tdType, tdAmt, tdDate, tdDesc);
    transactionsTableBody.appendChild(tr);

    // Mobile card
    const card = document.createElement("div");
    card.className = "list-item";
    const left = document.createElement("div");
    const title = document.createElement("span");
    title.className = "item-title";
    title.textContent = `${tx.customer_name} • ${isCredit ? "Credit" : "Payment"}`;
    const sub = document.createElement("span");
    sub.className = "item-sub";
    sub.textContent = `${tx.description || "No note"} • ${formatDateTime(tx.created_at)}`;
    left.append(title, sub);

    const right = document.createElement("strong");
    right.className = isCredit ? "amount-credit" : "amount-payment";
    right.textContent = `${isCredit ? "+" : "-"}${formatINR(tx.amount)}`;

    card.append(left, right);
    transactionsMobileCards.appendChild(card);
  }
}

function renderBalanceQueryResult(parsed) {
  // Never open transaction confirmation for a balance enquiry
  confirmCard.classList.add("hidden");
  activeRequestId = null;

  const customerName = parsed.customer_name;
  const cust = parsed.balance_result;

  if (!customerName) {
    balanceQueryText.textContent = parsed.clarification || "Which customer's balance would you like to check?";
    balanceStatsGrid.classList.add("hidden");
    bqRecentWrap.classList.add("hidden");
    balanceQueryCard.classList.remove("hidden");
    setVoiceState("error", "Customer name missing in balance query.");
    return;
  }

  let spokenAnswer;
  if (cust) {
    spokenAnswer = `${cust.name} owes ${formatINR(cust.balance)}.`;
    bqOutstanding.textContent = formatINR(cust.balance);
    bqCredit.textContent = formatINR(cust.total_credit);
    bqPayments.textContent = formatINR(cust.total_payments);
    bqCount.textContent = String(cust.transaction_count);
    balanceStatsGrid.classList.remove("hidden");

    const recent = cust.recent_transactions || [];
    if (recent.length) {
      renderStackTransactions(bqRecentList, recent, "");
      bqRecentWrap.classList.remove("hidden");
    } else {
      bqRecentWrap.classList.add("hidden");
    }
  } else {
    spokenAnswer = `No ledger record found for ${customerName}. No customer was created.`;
    balanceStatsGrid.classList.add("hidden");
    bqRecentWrap.classList.add("hidden");
  }

  balanceQueryText.textContent = spokenAnswer;
  balanceQueryCard.classList.remove("hidden");
  setVoiceState("success", "Balance lookup complete (read-only).");
  speakText(spokenAnswer);
}

async function parseTranscript() {
  const transcript = transcriptInput.value.trim();
  if (!transcript) {
    setVoiceState("error", "Please speak or type a transcript first.");
    return;
  }

  setVoiceState("processing", "Classifying intent and parsing...");
  confirmCard.classList.add("hidden");
  balanceQueryCard.classList.add("hidden");

  try {
    const res = await fetch("/api/parse", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ transcript }),
    });
    const data = await res.json();
    if (!res.ok) {
      throw new Error(data.detail || "Could not parse transcript.");
    }

    if (data.intent === "BALANCE_QUERY") {
      renderBalanceQueryResult(data);
      return;
    }

    // Transaction confirmation card (ADD_CREDIT / RECORD_PAYMENT / UNKNOWN_OR_AMBIGUOUS)
    activeRequestId = createRequestId();
    confirmCustomer.value = data.customer_name || "";
    confirmAmount.value = data.amount !== null && data.amount !== undefined ? String(data.amount) : "";
    confirmType.value = data.transaction_type || "";
    confirmDescription.value = data.description || transcript;

    // Highlight only missing or ambiguous fields
    confirmCustomer.classList.toggle("field-needs-fix", !data.customer_name);
    confirmAmount.classList.toggle("field-needs-fix", data.amount === null || data.amount === undefined);
    confirmType.classList.toggle("field-needs-fix", !data.transaction_type);

    if (data.customer_name && data.customer_exists === false) {
      newCustomerHint.textContent = `New customer "${data.customer_name}" will be created in your khata when you confirm.`;
      newCustomerHint.classList.remove("hidden");
    } else {
      newCustomerHint.classList.add("hidden");
    }

    const needsClarification = Boolean(data.needs_clarification ?? data.needs_review);
    if (needsClarification && data.clarification) {
      parseWarning.textContent = data.clarification;
      parseWarning.classList.remove("hidden");
      confirmBadge.className = "pill pill-pending";
      confirmBadge.textContent = "Needs Review";
    } else {
      parseWarning.classList.add("hidden");
      confirmBadge.className = "pill pill-ok";
      confirmBadge.textContent = data.intent === "RECORD_PAYMENT" ? "Payment Ready" : "Credit Ready";
    }

    confirmCard.classList.remove("hidden");
    setVoiceState(
      "success",
      needsClarification
        ? "Some details need clarification. Review highlighted fields below."
        : "Parsed successfully. Review details and tap Confirm & Save."
    );
  } catch (err) {
    setVoiceState("error", err.message);
    showBanner(err.message, "err");
  }
}

async function handleConfirmSubmit(event) {
  event.preventDefault();
  const customerName = confirmCustomer.value.trim();
  const amount = Number(confirmAmount.value);
  const transactionType = confirmType.value;
  const description = confirmDescription.value.trim();

  if (customerName.length < 2) {
    confirmCustomer.classList.add("field-needs-fix");
    showBanner("Please enter a valid customer name (at least 2 characters).", "err");
    return;
  }
  if (!Number.isFinite(amount) || amount <= 0) {
    confirmAmount.classList.add("field-needs-fix");
    showBanner("Please enter a positive amount greater than ₹0.", "err");
    return;
  }
  if (transactionType !== "credit" && transactionType !== "payment") {
    confirmType.classList.add("field-needs-fix");
    showBanner("Please select Credit or Payment.", "err");
    return;
  }

  confirmSaveBtn.disabled = true;
  confirmSaveBtn.textContent = "Saving...";

  try {
    const res = await fetch("/api/transactions", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        customer_name: customerName,
        transaction_type: transactionType,
        amount,
        description,
        request_id: activeRequestId || createRequestId(),
      }),
    });
    const data = await res.json();
    if (!res.ok) {
      throw new Error(data.detail || "Failed to save transaction.");
    }

    const cust = data.customer;
    const savedTx = data.transaction;
    const typeLabel = savedTx.transaction_type === "credit" ? "credit" : "payment";
    const message = `Saved ${formatINR(savedTx.amount)} ${typeLabel} for ${cust.name}. Updated balance is ${formatINR(cust.balance)}.`;

    confirmCard.classList.add("hidden");
    activeRequestId = null;
    showBanner(message, "ok");
    setVoiceState("idle", "Transaction saved. Ready for next entry.");
    speakText(message);
    await refreshAllData();
  } catch (err) {
    showBanner(err.message, "err");
  } finally {
    confirmSaveBtn.disabled = false;
    confirmSaveBtn.textContent = "Confirm & Save";
  }
}

function setupSpeechRecognition() {
  const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SpeechRecognition) {
    micBtn.disabled = true;
    micBtnLabel.textContent = "Speech Not Supported in This Browser";
    setVoiceState(
      "error",
      "Browser speech recognition is unavailable here. Use Chrome/Edge or type the transcript manually below."
    );
    return;
  }

  micBtn.addEventListener("click", () => {
    if (isListening && recognition) {
      recognition.stop();
      return;
    }

    recognition = new SpeechRecognition();
    recognition.lang = speechLangSelect.value || "te-IN";
    recognition.interimResults = false;
    recognition.continuous = false;
    recognition.maxAlternatives = 1;

    recognition.onstart = () => {
      isListening = true;
      micBtn.classList.add("listening");
      micBtnLabel.textContent = "Listening... Tap to Stop";
      setVoiceState("listening", `Listening in ${recognition.lang}... Speak now.`);
    };

    recognition.onresult = (event) => {
      let finalText = "";
      for (let i = event.resultIndex; i < event.results.length; i += 1) {
        if (event.results[i].isFinal) {
          finalText += `${event.results[i][0].transcript} `;
        }
      }
      const cleaned = finalText.trim();
      if (cleaned) {
        transcriptInput.value = cleaned;
        setVoiceState("processing", "Speech captured. Classifying intent...");
        parseTranscript();
      } else {
        setVoiceState("error", "No final speech was captured. Please try again or type manually.");
      }
    };

    recognition.onerror = (event) => {
      const errorMessages = {
        "not-allowed": "Microphone permission was denied. Allow mic access or type manually below.",
        "service-not-allowed": "Speech service is blocked. Check browser permissions or type manually.",
        "no-speech": "No speech detected. Please speak clearly and try again.",
        "audio-capture": "No microphone was found on this device.",
        network: "Speech recognition requires internet in this browser. You can still type manually below.",
      };
      const msg = errorMessages[event.error] || `Speech recognition error (${event.error}). Use manual text entry below.`;
      setVoiceState("error", msg);
    };

    recognition.onend = () => {
      isListening = false;
      micBtn.classList.remove("listening");
      micBtnLabel.textContent = "Tap to Speak";
    };

    try {
      recognition.start();
    } catch (err) {
      isListening = false;
      setVoiceState("error", `Could not start microphone: ${err.message}`);
    }
  });
}

// Event Bindings
for (const btn of navButtons) {
  btn.addEventListener("click", () => switchView(btn.dataset.view));
}
for (const btn of jumpButtons) {
  btn.addEventListener("click", () => switchView(btn.dataset.jump));
}
overviewGoVoice.addEventListener("click", () => switchView("voice"));

notificationClose.addEventListener("click", hideBanner);
parseBtn.addEventListener("click", parseTranscript);
clearBtn.addEventListener("click", () => {
  transcriptInput.value = "";
  confirmCard.classList.add("hidden");
  balanceQueryCard.classList.add("hidden");
  activeRequestId = null;
  setVoiceState("idle", "Ready");
});
cancelConfirmBtn.addEventListener("click", () => {
  confirmCard.classList.add("hidden");
  activeRequestId = null;
  setVoiceState("idle", "Cancelled. Edit transcript or speak again.");
});

confirmForm.addEventListener("submit", handleConfirmSubmit);
confirmCustomer.addEventListener("input", () => confirmCustomer.classList.remove("field-needs-fix"));
confirmAmount.addEventListener("input", () => confirmAmount.classList.remove("field-needs-fix"));
confirmType.addEventListener("change", () => confirmType.classList.remove("field-needs-fix"));

speakBalanceBtn.addEventListener("click", () => {
  if (lastSpokenMessage) speakText(lastSpokenMessage);
});
closeDetailBtn.addEventListener("click", () => {
  customerDetailCard.classList.add("hidden");
});

customerSearchInput.addEventListener("input", refreshCustomersView);
txTypeFilter.addEventListener("change", refreshTransactionsView);
txSearchInput.addEventListener("input", refreshTransactionsView);

for (const chip of sampleChips) {
  chip.addEventListener("click", () => {
    transcriptInput.value = chip.dataset.phrase || "";
    parseTranscript();
  });
}

if ("speechSynthesis" in window) {
  window.speechSynthesis.getVoices();
}

setupSpeechRecognition();
checkHealth();
refreshAllData();
