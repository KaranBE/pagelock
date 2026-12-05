"""Compact 380px Kindle-sidecar HTML + Bootstrap 5 UI."""

HTML_PAGE = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Kindle Technical Ebook Companion (Zero-Spoiler)</title>
  <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/css/bootstrap.min.css" rel="stylesheet">
  <style>
    :root { --navy: #1B2A4A; --accent: #2563EB; --bg: #F8FAFC; }
    body { background: var(--bg); color: #1F2937; font-family: -apple-system, BlinkMacSystemFont, "Roboto", sans-serif; }
    .sidecar-shell { max-width: 980px; margin: 16px auto; }
    .sidecar-pane { background: #fff; border: 1px solid #E2E8F0; border-radius: 12px; padding: 16px; }
    .brand-bar { background: var(--navy); color: #fff; border-radius: 10px; padding: 12px 16px; }
    .lock-badge { background: #ECFDF5; color: #065F46; border: 1px solid #A7F3D0; font-weight: 600; }
    .pill-btn { font-size: 12px; padding: 3px 9px; border-radius: 999px; }
    .answer-box { background: #F8FAFC; border-left: 4px solid var(--accent); padding: 12px; border-radius: 6px; white-space: pre-line; }
    .citation-card { background: #FFFFFF; border: 1px solid #E2E8F0; border-radius: 8px; padding: 10px; font-size: 13px; }
    pre.code-chunk { background: #0F172A; color: #E2E8F0; padding: 8px; border-radius: 6px; font-size: 12px; overflow-x: auto; }
    .mono { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 12px; }
  </style>
</head>
<body>
<div class="container sidecar-shell">
  <div class="brand-bar d-flex justify-content-between align-items-center mb-3 flex-wrap gap-2">
    <div>
      <div class="fw-bold">Kindle Technical Ebook Companion</div>
      <div class="small opacity-75">Zero-Spoiler Catch-Up & Concept X-Ray · Local SQL Boundary Prototype</div>
    </div>
    <span class="badge bg-warning text-dark">FAKE_LLM Mode Check Enabled</span>
  </div>

  <div class="row g-3">
    <!-- Left Column: Sidecar Reader View (scales cleanly down to 380px) -->
    <div class="col-lg-5">
      <div class="sidecar-pane">
        <div class="d-flex justify-content-between align-items-center mb-2">
          <select id="bookSelect" class="form-select form-select-sm me-2"></select>
          <button id="deleteBookBtn" class="btn btn-outline-danger btn-sm" title="Wipe book & local index">Delete</button>
        </div>

        <div id="lockBanner" class="lock-badge rounded p-2 mb-2 small d-flex justify-content-between align-items-center">
          <span>Locked up to <strong id="lockLabel">Ch. 4 (32%)</strong></span>
          <span class="mono">0 leaks</span>
        </div>

        <label class="form-label small fw-semibold mb-1">Progress Boundary Slider (%)</label>
        <div class="d-flex align-items-center gap-2 mb-2">
          <input id="pctSlider" type="range" class="form-range" min="0" max="100" step="1" value="32">
          <span id="pctValue" class="badge bg-primary">32%</span>
        </div>

        <div id="chapterPills" class="d-flex flex-wrap gap-1 mb-3"></div>

        <div class="d-grid gap-2 mb-3">
          <button id="catchupBtn" class="btn btn-primary btn-sm fw-semibold">
            1-Click Break Catch-Up (&gt;=48h delta)
          </button>
        </div>

        <div class="input-group input-group-sm mb-2">
          <input id="queryInput" type="text" class="form-control" placeholder="Ask: Raft? WAL? Lock thing?">
          <button id="askBtn" class="btn btn-dark">Ask</button>
        </div>
        <div class="d-flex flex-wrap gap-1 mb-3">
          <button class="btn btn-outline-secondary btn-sm py-0 px-2 quick-q" data-q="What consensus protocol does this book recommend?">Spoiler Trap: Raft</button>
          <button class="btn btn-outline-secondary btn-sm py-0 px-2 quick-q" data-q="What's that lock thing from earlier?">Ambiguous: Lock</button>
          <button class="btn btn-outline-secondary btn-sm py-0 px-2 quick-q" data-q="Walk through listing 4-1 group commit">Code: Listing 4-1</button>
        </div>

        <div id="answerSection" class="d-none">
          <div class="d-flex justify-content-between align-items-center mb-1">
            <span class="small fw-bold text-uppercase text-primary" id="intentBadge">Answer</span>
            <span class="mono text-muted" id="metaBadge"></span>
          </div>
          <div id="answerBox" class="answer-box mb-2 small"></div>

          <div class="d-flex justify-content-between align-items-center mb-2">
            <button id="toggleEvidenceBtn" class="btn btn-outline-primary btn-sm py-0">Layer 2–3 Evidence (<span id="citeCount">0</span>)</button>
            <div class="btn-group btn-group-sm">
              <button id="flagSpoilerBtn" class="btn btn-outline-danger py-0">Report Spoiler</button>
              <button id="flagIntentBtn" class="btn btn-outline-secondary py-0">Not meant</button>
            </div>
          </div>

          <div id="evidenceDrawer" class="d-none d-grid gap-2"></div>
        </div>
      </div>
    </div>

    <!-- Right Column: Upload DRM-Free Book, TOC Editor, Telemetry Inspector -->
    <div class="col-lg-7 d-grid gap-3">
      <div class="sidecar-pane">
        <h6 class="fw-bold mb-2">Ingest DRM-Free Technical Book (.epub / .pdf / .md)</h6>
        <div class="d-flex gap-2 align-items-center">
          <input id="bookFile" type="file" class="form-control form-control-sm" accept=".epub,.pdf,.md,.txt,.azw,.kfx">
          <button id="uploadBtn" class="btn btn-success btn-sm text-nowrap">Upload & Index</button>
        </div>
        <div id="uploadStatus" class="small mt-2"></div>
      </div>

      <div class="sidecar-pane">
        <div class="d-flex justify-content-between align-items-center mb-2">
          <h6 class="fw-bold mb-0">Chapter Boundary TOC (Editable)</h6>
          <span class="small text-muted">Audited in <span class="mono">toc_edit_log</span></span>
        </div>
        <div class="table-responsive" style="max-height: 210px; overflow-y: auto;">
          <table class="table table-sm align-middle mb-0 small">
            <thead><tr><th>Ch</th><th>Title</th><th>Bounds</th><th>Edit End %</th></tr></thead>
            <tbody id="tocBody"></tbody>
          </table>
        </div>
      </div>

      <div class="sidecar-pane">
        <div class="d-flex justify-content-between align-items-center mb-2">
          <h6 class="fw-bold mb-0">Live Telemetry & Boundary Invariant Feed</h6>
          <button id="refreshTelBtn" class="btn btn-outline-secondary btn-sm py-0">Refresh</button>
        </div>
        <pre id="telemetryBox" class="bg-light border rounded p-2 mb-0 mono" style="max-height: 210px; overflow-y: auto;"></pre>
      </div>
    </div>
  </div>
</div>

<script>
let books = [];
let activeBookId = null;
let lastQueryId = null;

async function api(url, opts = {}) {
  const res = await fetch(url, opts);
  const data = await res.json();
  if (!res.ok) throw new Error(data.error || "Request failed");
  return data;
}

async function loadBooks(selectId = null) {
  const data = await api("/api/v1/books");
  books = data.books;
  const sel = document.getElementById("bookSelect");
  sel.innerHTML = "";
  books.forEach(b => {
    const opt = document.createElement("option");
    opt.value = b.id;
    opt.textContent = `${b.title} (${b.total_chunks} chunks)`;
    sel.appendChild(opt);
  });
  if (books.length) {
    activeBookId = selectId || (books.some(b => b.id === activeBookId) ? activeBookId : books[0].id);
    sel.value = activeBookId;
    renderActiveBook();
  }
}

function renderActiveBook() {
  const b = books.find(x => x.id === Number(activeBookId));
  if (!b) return;
  const pct = Math.round(b.progress.current_pct);
  document.getElementById("pctSlider").value = pct;
  document.getElementById("pctValue").textContent = `${pct}%`;
  document.getElementById("lockLabel").textContent = `Ch. ${b.progress.current_chapter} (${pct}%)`;

  const pills = document.getElementById("chapterPills");
  pills.innerHTML = "";
  b.chapters.forEach(ch => {
    const btn = document.createElement("button");
    const locked = ch.progress_pct_end <= b.progress.current_pct;
    btn.className = `btn pill-btn ${locked ? "btn-outline-primary" : "btn-outline-secondary opacity-50"}`;
    btn.textContent = `Ch.${ch.chapter_num} (${Math.round(ch.progress_pct_end)}%)`;
    btn.onclick = () => setProgress(ch.progress_pct_end, "pill");
    pills.appendChild(btn);
  });

  const tbody = document.getElementById("tocBody");
  tbody.innerHTML = "";
  b.chapters.forEach(ch => {
    const tr = document.createElement("tr");
    tr.innerHTML = `
      <td>${ch.chapter_num}</td>
      <td>${ch.title}</td>
      <td class="mono">${ch.progress_pct_start}%–${ch.progress_pct_end}%</td>
      <td>
        <div class="input-group input-group-sm" style="width:120px">
          <input type="number" class="form-control" value="${ch.progress_pct_end}" min="1" max="100" id="toc_${ch.chapter_num}">
          <button class="btn btn-outline-primary" onclick="saveToc(${ch.chapter_num})">Save</button>
        </div>
      </td>`;
    tbody.appendChild(tr);
  });
}

async function setProgress(pct, mode = "slider") {
  if (!activeBookId) return;
  await api(`/api/v1/books/${activeBookId}/progress`, {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify({current_pct: Number(pct), input_mode: mode})
  });
  await loadBooks(activeBookId);
  await loadTelemetry();
}

async function saveToc(chNum) {
  const val = document.getElementById(`toc_${chNum}`).value;
  await api(`/api/v1/books/${activeBookId}/toc`, {
    method: "PATCH",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify({chapter_num: chNum, new_pct_end: Number(val)})
  });
  await loadBooks(activeBookId);
  await loadTelemetry();
}

async function runQuery(text) {
  if (!activeBookId || !text.trim()) return;
  const data = await api(`/api/v1/books/${activeBookId}/query`, {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify({query: text})
  });
  lastQueryId = data.query_id;
  document.getElementById("answerSection").classList.remove("d-none");
  document.getElementById("intentBadge").textContent = data.intent_type;
  document.getElementById("metaBadge").textContent = `max_chunk=${data.max_chunk_pct}% | ${data.latency_ms}ms | ${data.model_used}`;
  document.getElementById("answerBox").textContent = data.answer_text;
  document.getElementById("citeCount").textContent = data.citations.length;
  const drawer = document.getElementById("evidenceDrawer");
  drawer.classList.add("d-none");
  drawer.innerHTML = data.citations.map(c => `
    <div class="citation-card">
      <div class="fw-bold text-primary mb-1">[Ch. ${c.chapter_num}] chunk#${c.chunk_id} (${c.pct}%)</div>
      <div>${c.text.replace(/</g, "&lt;")}</div>
    </div>
  `).join("") || `<div class="small text-muted">No bounded source passages returned (scripted refusal).</div>`;
  await loadTelemetry();
}

async function loadTelemetry() {
  const data = await api("/api/v1/telemetry");
  document.getElementById("telemetryBox").textContent = JSON.stringify(data.events.slice(0, 8), null, 2);
}

document.getElementById("bookSelect").onchange = e => { activeBookId = Number(e.target.value); renderActiveBook(); };
document.getElementById("pctSlider").onchange = e => setProgress(e.target.value, "slider");
document.getElementById("pctSlider").oninput = e => { document.getElementById("pctValue").textContent = `${e.target.value}%`; };
document.getElementById("catchupBtn").onclick = () => runQuery("Catch me up before I continue reading");
document.getElementById("askBtn").onclick = () => runQuery(document.getElementById("queryInput").value);
document.querySelectorAll(".quick-q").forEach(btn => {
  btn.onclick = () => { document.getElementById("queryInput").value = btn.dataset.q; runQuery(btn.dataset.q); };
});
document.getElementById("toggleEvidenceBtn").onclick = async () => {
  const drawer = document.getElementById("evidenceDrawer");
  drawer.classList.toggle("d-none");
  if (!drawer.classList.contains("d-none") && lastQueryId) {
    await api(`/api/v1/queries/${lastQueryId}/citation`, {method: "POST", headers: {"Content-Type": "application/json"}, body: "{}"});
    await loadTelemetry();
  }
};
document.getElementById("flagSpoilerBtn").onclick = () => sendFeedback("spoiler");
document.getElementById("flagIntentBtn").onclick = () => sendFeedback("wrong_intent");
async function sendFeedback(flagType) {
  if (!lastQueryId) return;
  await api(`/api/v1/queries/${lastQueryId}/feedback`, {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify({flag_type: flagType})
  });
  await loadTelemetry();
  alert(`Logged feedback flag: ${flagType}`);
}
document.getElementById("uploadBtn").onclick = async () => {
  const fileEl = document.getElementById("bookFile");
  const statusEl = document.getElementById("uploadStatus");
  if (!fileEl.files.length) return;
  const f = fileEl.files[0];
  const buf = await f.arrayBuffer();
  const b64 = btoa(String.fromCharCode(...new Uint8Array(buf)));
  try {
    const res = await api("/api/v1/books", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({filename: f.name, content_base64: b64})
    });
    statusEl.innerHTML = `<span class="text-success">Indexed "${res.title}" (${res.total_chunks || "existing"} chunks).</span>`;
    await loadBooks(res.book_id);
    await loadTelemetry();
  } catch (err) {
    statusEl.innerHTML = `<span class="text-danger">${err.message}</span>`;
  }
};
document.getElementById("deleteBookBtn").onclick = async () => {
  if (!activeBookId) return;
  await api(`/api/v1/books/${activeBookId}`, {method: "DELETE"});
  activeBookId = null;
  await loadBooks();
  await loadTelemetry();
};
document.getElementById("refreshTelBtn").onclick = loadTelemetry;

loadBooks().then(loadTelemetry);
</script>
</body>
</html>
"""
