/* Complaint Shield — Core Application Controller (Preserves All IDs, Functions & Endpoints) */

let priorityChartInstance = null;
let categoryChartInstance = null;

function escapeHtml(value) {
  return String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function showToast(msg) {
  const box = document.getElementById("toastBox");
  const msgEl = document.getElementById("toastMsg");
  const bar = document.getElementById("toastProgress");
  if (!box || !msgEl) return;

  msgEl.textContent = msg;
  box.classList.remove("show");
  if (bar) {
    bar.style.animation = "none";
    void bar.offsetWidth;
    bar.style.animation = "";
  }
  box.classList.add("show");

  clearTimeout(box._timer);
  box._timer = setTimeout(() => {
    box.classList.remove("show");
  }, 3400);
}

async function safeJsonFetch(url, options = {}) {
  try {
    const res = await fetch(url, { credentials: "same-origin", ...options });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      return { ok: false, status: res.status, error: data.error || `Request failed (${res.status})` };
    }
    return { ok: true, status: res.status, data };
  } catch (err) {
    return { ok: false, status: 0, error: "Network error while contacting server." };
  }
}

function setButtonLoading(btn, loading) {
  if (!btn) return;
  btn.classList.toggle("is-loading", loading);
  btn.disabled = loading;
}

function setAuthenticatedUI(user) {
  const authSection = document.getElementById("authSection");
  const mainNav = document.getElementById("mainNav");
  const userBar = document.getElementById("userBar");

  if (user) {
    authSection.style.display = "none";
    mainNav.style.display = "flex";
    userBar.style.display = "flex";
    document.getElementById("userGreeting").textContent = `${user.name}`;
    switchPage("overviewPage");
    loadTickets();
    loadAnalytics();
  } else {
    authSection.style.display = "grid";
    mainNav.style.display = "none";
    userBar.style.display = "none";
    document.querySelectorAll(".page").forEach((p) => p.classList.remove("active"));
  }
}

function switchPage(pageId) {
  const applySwitch = () => {
    document.querySelectorAll(".page").forEach((p) => p.classList.remove("active"));
    const target = document.getElementById(pageId);
    if (target) {
      target.classList.add("active");
      if (window.Motion) window.Motion.initScrollReveals(target);
    }

    let activeBtn = null;
    document.querySelectorAll(".nav-btn").forEach((btn) => {
      const isMatch = btn.dataset.page === pageId;
      btn.classList.toggle("active", isMatch);
      if (isMatch) activeBtn = btn;
    });

    if (activeBtn && window.Motion) {
      requestAnimationFrame(() => window.Motion.moveNavIndicator(activeBtn));
    }

    if (pageId === "observatoryPage") loadAnalytics();
    if (pageId === "triagePage") loadTickets();
    if (pageId === "aboutPage") loadAnalytics();
  };

  if (
    typeof document.startViewTransition === "function" &&
    (!window.Motion || !window.Motion.prefersReducedMotion())
  ) {
    document.startViewTransition(applySwitch);
  } else {
    applySwitch();
  }
}

function renderPrediction(data) {
  if (!data || !data.priority) return;

  document.getElementById("resultPlaceholder").style.display = "none";
  document.getElementById("triageLoader").style.display = "none";
  document.getElementById("resultContent").style.display = "block";

  const pBadge = document.getElementById("resPriorityBadge");
  const pLower = String(data.priority).toLowerCase();
  const pClass = pLower === "high" ? "badge-high" : pLower === "medium" ? "badge-medium" : "badge-low";
  pBadge.textContent = data.priority;
  pBadge.className = `badge ${pClass} badge-pop`;

  const sBadge = document.getElementById("resSentimentBadge");
  const sentiment = data.sentiment || "Neutral";
  const sLower = sentiment.toLowerCase();
  const sClass = sLower === "negative" ? "tone-negative" : sLower === "positive" ? "tone-positive" : "";
  sBadge.textContent = `${sentiment} Tone`;
  sBadge.className = `badge badge-tone ${sClass} badge-pop`;

  document.getElementById("resSla").textContent = data.sla_target || "—";

  const confPct = (data.confidence || 0) * 100;
  const confEl = document.getElementById("resConfidence");
  if (window.Motion) {
    window.Motion.animateCount(confEl, confPct, { decimals: 1, suffix: "%", duration: 600 });
    const arc = document.getElementById("confidenceArc");
    if (arc) {
      arc.style.stroke =
        pLower === "high" ? "#FF4D5E" : pLower === "medium" ? "#FFB020" : "#2EE59D";
      window.Motion.setRingPercent(arc, 314.16, confPct);
    }
  } else {
    confEl.textContent = `${confPct.toFixed(1)}%`;
  }

  const reviewEl = document.getElementById("reviewNotice");
  reviewEl.style.display = data.needs_review ? "block" : "none";

  const filedBanner = document.getElementById("ticketFiledBanner");
  const ticketIdEl = document.getElementById("resTicketId");
  if (data.ticket && data.ticket.ticket_id) {
    filedBanner.style.display = "flex";
    filedBanner.classList.remove("animate-check");
    void filedBanner.offsetWidth;
    filedBanner.classList.add("animate-check");
    if (window.Motion) {
      window.Motion.typeMonoText(ticketIdEl, data.ticket.ticket_id);
    } else {
      ticketIdEl.textContent = data.ticket.ticket_id;
    }
  } else {
    filedBanner.style.display = "none";
  }

  const probs = data.probabilities || {};
  const highPct = ((probs.High || 0) * 100).toFixed(1);
  const medPct = ((probs.Medium || 0) * 100).toFixed(1);
  const lowPct = ((probs.Low || 0) * 100).toFixed(1);

  document.getElementById("pctHigh").textContent = `${highPct}%`;
  document.getElementById("pctMed").textContent = `${medPct}%`;
  document.getElementById("pctLow").textContent = `${lowPct}%`;

  requestAnimationFrame(() => {
    document.getElementById("barHigh").style.width = `${highPct}%`;
    document.getElementById("barMed").style.width = `${medPct}%`;
    document.getElementById("barLow").style.width = `${lowPct}%`;
  });
}

function openEmailsModal(emails) {
  const modal = document.getElementById("emailsModal");
  const container = document.getElementById("emailsList");
  if (!emails || !emails.length) {
    container.innerHTML = `<p class="muted">No email receipts recorded yet.</p>`;
  } else {
    container.innerHTML = emails
      .map(
        (em) => `
          <div class="email-item">
            <div><strong>Subject:</strong> ${escapeHtml(em.subject)}</div>
            <div class="muted" style="font-size:0.82rem;margin-top:2px;">To: ${escapeHtml(em.recipient)} · <span class="mono">${escapeHtml(em.created_at)}</span></div>
            <iframe class="receipt-frame" sandbox="" srcdoc="${escapeHtml(em.html_body)}"></iframe>
          </div>
        `
      )
      .join("");
  }
  modal.classList.add("open");
  modal.setAttribute("aria-hidden", "false");
  const closeBtn = document.getElementById("closeEmailsBtn");
  if (closeBtn) closeBtn.focus();
}

function closeEmailsModal() {
  const modal = document.getElementById("emailsModal");
  modal.classList.remove("open");
  modal.setAttribute("aria-hidden", "true");
}

async function loadTickets() {
  const res = await safeJsonFetch("/api/tickets");
  if (!res.ok) return;
  const tbody = document.getElementById("ticketsTbody");
  const tickets = res.data.tickets || [];
  if (!tickets.length) {
    tbody.innerHTML = `<tr><td colspan="6" class="muted">No tickets filed yet.</td></tr>`;
    return;
  }
  tbody.innerHTML = tickets
    .map((t, idx) => {
      const pCls = t.priority === "High" ? "badge-high" : t.priority === "Medium" ? "badge-medium" : "badge-low";
      const s = t.sentiment || "Neutral";
      const sCls = s === "Negative" ? "tone-negative" : s === "Positive" ? "tone-positive" : "";
      return `
        <tr class="ticket-row-anim" style="--i:${Math.min(idx, 10)};">
          <td class="mono">${escapeHtml(t.ticket_id)}</td>
          <td><span class="badge ${pCls}">${escapeHtml(t.priority)}</span></td>
          <td><span class="badge badge-tone ${sCls}">${escapeHtml(s)}</span></td>
          <td>${escapeHtml(t.complaint_type)}</td>
          <td class="mono">${escapeHtml(t.sla_target)}</td>
          <td>${escapeHtml(t.complaint_text)}</td>
        </tr>
      `;
    })
    .join("");
}

/* Pure-Canvas Offline Fallback (guarantees zero errors if chart.umd.min.js is absent) */
function drawFallbackBar(canvas, labels, values, colors) {
  const ctx = canvas.getContext("2d");
  if (!ctx) return;
  const w = (canvas.width = canvas.parentElement.clientWidth || 420);
  const h = (canvas.height = 240);
  ctx.clearRect(0, 0, w, h);

  const maxVal = Math.max(...values, 1);
  const pad = 38;
  const barW = Math.min(72, (w - pad * 2) / labels.length - 20);

  labels.forEach((lbl, i) => {
    const x = pad + i * ((w - pad * 2) / labels.length) + 12;
    const barH = ((h - 70) * values[i]) / maxVal;
    const y = h - 34 - barH;

    ctx.fillStyle = colors[i % colors.length];
    ctx.beginPath();
    ctx.roundRect(x, y, barW, barH, [8, 8, 0, 0]);
    ctx.fill();

    ctx.fillStyle = "#EEEEEE";
    ctx.font = "600 12px monospace";
    ctx.textAlign = "center";
    ctx.fillText(String(values[i]), x + barW / 2, y - 8);

    ctx.fillStyle = "#A6CCD2";
    ctx.font = "600 12px sans-serif";
    ctx.fillText(lbl, x + barW / 2, h - 12);
  });
}

function drawFallbackDoughnut(canvas, labels, values, colors) {
  const ctx = canvas.getContext("2d");
  if (!ctx) return;
  const w = (canvas.width = canvas.parentElement.clientWidth || 420);
  const h = (canvas.height = 240);
  ctx.clearRect(0, 0, w, h);

  const total = values.reduce((a, b) => a + b, 0) || 1;
  const cx = w * 0.34;
  const cy = h / 2;
  const r = Math.min(cx - 16, cy - 16);
  let angle = -Math.PI / 2;

  values.forEach((v, i) => {
    const slice = (v / total) * Math.PI * 2;
    ctx.beginPath();
    ctx.moveTo(cx, cy);
    ctx.arc(cx, cy, r, angle, angle + slice);
    ctx.closePath();
    ctx.fillStyle = colors[i % colors.length];
    ctx.fill();
    angle += slice;
  });

  ctx.beginPath();
  ctx.arc(cx, cy, r * 0.56, 0, Math.PI * 2);
  ctx.fillStyle = "#071B2B";
  ctx.fill();

  labels.forEach((lbl, i) => {
    const lx = w * 0.64;
    const ly = 36 + i * 32;
    ctx.fillStyle = colors[i % colors.length];
    ctx.fillRect(lx, ly - 10, 12, 12);
    ctx.fillStyle = "#EEEEEE";
    ctx.font = "500 12px sans-serif";
    ctx.textAlign = "left";
    ctx.fillText(`${lbl} (${values[i]})`, lx + 18, ly);
  });
}

async function loadAnalytics() {
  const res = await safeJsonFetch("/api/analytics");
  if (!res.ok) return;
  const { total_rows, priority_counts, type_counts, metrics } = res.data;

  if (typeof total_rows === "number") {
    const rowsEl = document.getElementById("statRows");
    if (window.Motion) window.Motion.animateCount(rowsEl, total_rows, { duration: 650 });
    else rowsEl.textContent = total_rows.toLocaleString();
  }

  if (metrics && typeof metrics.holdout_accuracy === "number") {
    const accPct = metrics.holdout_accuracy * 100;
    const f1Pct = (metrics.weighted_f1 || 0) * 100;
    const highRecPct = (metrics.high_priority_recall || 0) * 100;

    if (window.Motion) {
      window.Motion.animateCount(document.getElementById("statAcc"), accPct, { decimals: 1, suffix: "%" });
      window.Motion.animateCount(document.getElementById("statF1"), f1Pct, { decimals: 1, suffix: "%" });
      window.Motion.animateCount(document.getElementById("statHighRec"), highRecPct, { decimals: 1, suffix: "%" });
      window.Motion.setRingPercent(document.getElementById("accRingProgress"), 163.36, accPct);

      if (typeof metrics.group_cv_dt_mean === "number") {
        window.Motion.animateCount(document.getElementById("aboutCvDt"), metrics.group_cv_dt_mean * 100, { decimals: 1, suffix: "%" });
      }
      if (typeof metrics.group_cv_lr_mean === "number") {
        window.Motion.animateCount(document.getElementById("aboutCvLr"), metrics.group_cv_lr_mean * 100, { decimals: 1, suffix: "%" });
      }
      if (typeof metrics.group_cv_rf_mean === "number") {
        window.Motion.animateCount(document.getElementById("aboutCvRf"), metrics.group_cv_rf_mean * 100, { decimals: 1, suffix: "%" });
      }
      if (typeof metrics.deduplicated_rows === "number") {
        window.Motion.animateCount(document.getElementById("aboutDedup"), metrics.deduplicated_rows, { duration: 650 });
      }
    } else {
      document.getElementById("statAcc").textContent = `${accPct.toFixed(1)}%`;
      document.getElementById("statF1").textContent = `${f1Pct.toFixed(1)}%`;
      document.getElementById("statHighRec").textContent = `${highRecPct.toFixed(1)}%`;
    }
  }

  const pCanvas = document.getElementById("priorityChart");
  const cCanvas = document.getElementById("categoryChart");
  if (!pCanvas || !cCanvas) return;

  const pLabels = ["High", "Medium", "Low"];
  const pValues = [priority_counts?.High || 0, priority_counts?.Medium || 0, priority_counts?.Low || 0];
  const catLabels = Object.keys(type_counts || {});
  const catVals = catLabels.map((k) => type_counts[k]);
  const catColors = ["#167D8D", "#24A4B5", "#65C3CE", "#B9E4E8", "#0F5563"];

  if (typeof Chart === "undefined") {
    drawFallbackBar(pCanvas, pLabels, pValues, ["#FF4D5E", "#FFB020", "#2EE59D"]);
    drawFallbackDoughnut(cCanvas, catLabels, catVals, catColors);
    return;
  }

  if (priorityChartInstance) priorityChartInstance.destroy();
  if (categoryChartInstance) categoryChartInstance.destroy();

  const pCtx = pCanvas.getContext("2d");
  const makeGrad = (top, bottom) => {
    const g = pCtx.createLinearGradient(0, 0, 0, 260);
    g.addColorStop(0, top);
    g.addColorStop(1, bottom);
    return g;
  };

  const reduced = window.Motion && window.Motion.prefersReducedMotion();

  priorityChartInstance = new Chart(pCanvas, {
    type: "bar",
    data: {
      labels: pLabels,
      datasets: [
        {
          label: "Complaints",
          data: pValues,
          backgroundColor: [
            makeGrad("#FF4D5E", "rgba(255,77,94,0.28)"),
            makeGrad("#FFB020", "rgba(255,176,32,0.28)"),
            makeGrad("#2EE59D", "rgba(46,229,157,0.28)"),
          ],
          borderColor: ["#FF4D5E", "#FFB020", "#2EE59D"],
          borderWidth: 1.5,
          borderRadius: 10,
          borderSkipped: false,
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      animation: reduced
        ? false
        : {
            duration: 750,
            easing: "easeOutQuart",
            delay: (ctx) => ctx.dataIndex * 110,
          },
      plugins: {
        legend: { display: false },
        tooltip: {
          backgroundColor: "rgba(7, 27, 43, 0.95)",
          titleColor: "#B9E4E8",
          bodyColor: "#EEEEEE",
          borderColor: "rgba(185, 228, 232, 0.25)",
          borderWidth: 1,
          padding: 10,
          cornerRadius: 8,
        },
      },
      scales: {
        x: {
          ticks: { color: "#A6CCD2", font: { weight: "600" } },
          grid: { display: false },
        },
        y: {
          ticks: { color: "#7EA9B1" },
          grid: { color: "rgba(185, 228, 232, 0.08)" },
        },
      },
    },
  });

  categoryChartInstance = new Chart(cCanvas, {
    type: "doughnut",
    data: {
      labels: catLabels,
      datasets: [
        {
          data: catVals,
          backgroundColor: catColors,
          borderColor: "#071B2B",
          borderWidth: 3,
          hoverOffset: 8,
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      cutout: "62%",
      animation: reduced ? false : { duration: 850, easing: "easeOutQuart" },
      plugins: {
        legend: {
          position: "bottom",
          labels: { color: "#A6CCD2", padding: 14, boxWidth: 12, usePointStyle: true },
        },
        tooltip: {
          backgroundColor: "rgba(7, 27, 43, 0.95)",
          titleColor: "#B9E4E8",
          bodyColor: "#EEEEEE",
          borderColor: "rgba(185, 228, 232, 0.25)",
          borderWidth: 1,
          padding: 10,
          cornerRadius: 8,
        },
      },
    },
  });
}

async function runSteppedLoader() {
  const placeholder = document.getElementById("resultPlaceholder");
  const content = document.getElementById("resultContent");
  const loader = document.getElementById("triageLoader");
  const steps = loader.querySelectorAll(".loader-step");

  placeholder.style.display = "none";
  content.style.display = "none";
  loader.style.display = "block";
  steps.forEach((s) => s.classList.remove("active", "done"));

  if (window.Motion && window.Motion.prefersReducedMotion()) {
    steps.forEach((s) => s.classList.add("active"));
    return;
  }

  for (let i = 0; i < steps.length; i += 1) {
    steps[i].classList.add("active");
    await new Promise((r) => setTimeout(r, 140));
    steps[i].classList.remove("active");
    steps[i].classList.add("done");
  }
}

async function submitTriage(fileTicket) {
  const text = document.getElementById("complaintText").value;
  const complaint_type = document.getElementById("complaintType").value;
  const severity = document.getElementById("severitySelect").value;
  const urgency = document.getElementById("urgencySelect").value;
  const customer_tier = document.getElementById("customerTier").value;
  const submitBtn = document.getElementById("submitTriageBtn");

  if (fileTicket) setButtonLoading(submitBtn, true);

  const [res] = await Promise.all([
    safeJsonFetch("/api/predict", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        text,
        complaint_type,
        severity,
        urgency,
        customer_tier,
        file_ticket: fileTicket,
      }),
    }),
    runSteppedLoader(),
  ]);

  if (fileTicket) setButtonLoading(submitBtn, false);

  if (!res.ok) {
    document.getElementById("triageLoader").style.display = "none";
    document.getElementById("resultPlaceholder").style.display = "flex";
    return showToast(res.error);
  }

  renderPrediction(res.data);
  if (fileTicket) {
    await loadTickets();
    if (res.data.email_receipt) openEmailsModal([res.data.email_receipt]);
    showToast("Ticket filed and receipt generated.");
  } else {
    showToast("Preview generated.");
  }
}

/* ==================== EVENT WIRING ==================== */
document.getElementById("showLoginTab").addEventListener("click", () => {
  document.getElementById("showLoginTab").classList.add("active");
  document.getElementById("showLoginTab").setAttribute("aria-selected", "true");
  document.getElementById("showRegisterTab").classList.remove("active");
  document.getElementById("showRegisterTab").setAttribute("aria-selected", "false");
  document.getElementById("loginForm").style.display = "block";
  document.getElementById("registerForm").style.display = "none";
});

document.getElementById("showRegisterTab").addEventListener("click", () => {
  document.getElementById("showRegisterTab").classList.add("active");
  document.getElementById("showRegisterTab").setAttribute("aria-selected", "true");
  document.getElementById("showLoginTab").classList.remove("active");
  document.getElementById("showLoginTab").setAttribute("aria-selected", "false");
  document.getElementById("registerForm").style.display = "block";
  document.getElementById("loginForm").style.display = "none";
});

document.getElementById("loginForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  const btn = e.currentTarget.querySelector('button[type="submit"]');
  setButtonLoading(btn, true);
  const email = document.getElementById("loginEmail").value;
  const password = document.getElementById("loginPassword").value;
  const res = await safeJsonFetch("/api/auth/login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password }),
  });
  setButtonLoading(btn, false);
  if (!res.ok) return showToast(res.error);
  setAuthenticatedUI(res.data.user);
  if (res.data.email_receipt) openEmailsModal([res.data.email_receipt]);
  showToast("Signed in successfully.");
});

document.getElementById("registerForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  const btn = e.currentTarget.querySelector('button[type="submit"]');
  setButtonLoading(btn, true);
  const name = document.getElementById("regName").value;
  const email = document.getElementById("regEmail").value;
  const password = document.getElementById("regPassword").value;
  const res = await safeJsonFetch("/api/auth/register", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ name, email, password }),
  });
  setButtonLoading(btn, false);
  if (!res.ok) return showToast(res.error);
  setAuthenticatedUI(res.data.user);
  showToast("Account created.");
});

document.getElementById("logoutBtn").addEventListener("click", async () => {
  await safeJsonFetch("/api/auth/logout", { method: "POST" });
  setAuthenticatedUI(null);
  showToast("Signed out.");
});

document.querySelectorAll(".nav-btn").forEach((btn) => {
  btn.addEventListener("click", () => switchPage(btn.dataset.page));
});

document.getElementById("jumpToTriageBtn").addEventListener("click", () => switchPage("triagePage"));
const jumpObsBtn = document.getElementById("jumpToObservatoryBtn");
if (jumpObsBtn) jumpObsBtn.addEventListener("click", () => switchPage("observatoryPage"));

document.querySelectorAll(".chip").forEach((chip) => {
  chip.addEventListener("click", () => {
    const [txt, cat, sev, urg, tier] = chip.dataset.sample.split("|");
    const fields = [
      ["complaintText", txt],
      ["complaintType", cat],
      ["severitySelect", sev],
      ["urgencySelect", urg],
      ["customerTier", tier],
    ];
    fields.forEach(([id, val]) => {
      const el = document.getElementById(id);
      if (!el || !val) return;
      el.value = val;
      el.classList.remove("flash-fill");
      void el.offsetWidth;
      el.classList.add("flash-fill");
    });
  });
});

document.getElementById("triageForm").addEventListener("submit", (e) => {
  e.preventDefault();
  submitTriage(true);
});

document.getElementById("quickPreviewBtn").addEventListener("click", () => {
  submitTriage(false);
});

document.getElementById("openEmailsBtn").addEventListener("click", async () => {
  const res = await safeJsonFetch("/api/emails");
  if (!res.ok) return showToast(res.error);
  openEmailsModal(res.data.emails || []);
});

document.getElementById("closeEmailsBtn").addEventListener("click", closeEmailsModal);
document.getElementById("emailsModal").addEventListener("click", (e) => {
  if (e.target.id === "emailsModal") closeEmailsModal();
});
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape") closeEmailsModal();
});

/* Initial Session Check */
(async () => {
  const res = await safeJsonFetch("/api/auth/me");
  if (res.ok && res.data.authenticated) {
    setAuthenticatedUI(res.data.user);
  } else {
    setAuthenticatedUI(null);
  }
})();