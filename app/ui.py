"""Clean end-user Motion Light UI wired to /api/v1 endpoints."""

HTML_PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Sidecar — Spoiler-Free Reading Companion</title>
  <script src="https://cdn.tailwindcss.com"></script>
  <script src="https://code.iconify.design/iconify-icon/1.0.7/iconify-icon.min.js"></script>
  <style>
    @import url('https://fonts.googleapis.com/css2?family=Archivo:wght@400;500;600;700;800&family=Manrope:wght@400;500;600;700;800&display=swap');
    * { box-sizing: border-box; }
    html { background: #F8F7F5; }
    body { margin: 0; background: #F8F7F5; color: #30343B; font-family: 'Manrope', -apple-system, sans-serif; }
    .archivo { font-family: 'Archivo', sans-serif; }
    .manrope { font-family: 'Manrope', sans-serif; }
    .spring { transition: transform .22s cubic-bezier(.34,1.56,.64,1), box-shadow .22s ease, background .22s ease; }
    .spring:hover { transform: translateY(-2px); }
    .spring:active { transform: scale(.97); }
    input[type=range] { accent-color: #E57D5B; }
    .soft-shadow { box-shadow: 0 16px 40px rgba(79,73,66,.08); }
    pre.code-block { background: #1E2228; color: #F1F5F9; padding: 14px; border-radius: 14px; font-size: 12.5px; overflow-x: auto; white-space: pre-wrap; }
  </style>
</head>
<body>
  <div class="min-h-screen bg-[#F8F7F5] text-[#30343B] manrope">
    <!-- Top Header -->
    <header class="h-[76px] border-b border-[#E9E5DF] bg-[#F8F7F5]/90 backdrop-blur-md sticky top-0 z-20 flex items-center justify-between px-6 lg:px-8 gap-3">
      <div class="flex items-center gap-3">
        <div class="w-10 h-10 rounded-2xl bg-[#E57D5B] text-white flex items-center justify-center shadow-sm">
          <iconify-icon icon="lucide:book-open" class="text-xl"></iconify-icon>
        </div>
        <div>
          <div class="archivo font-bold tracking-tight text-lg leading-tight">Sidecar</div>
          <div class="text-[11px] text-[#8F918F]">Spoiler-free reading companion</div>
        </div>
      </div>

      <nav class="flex items-center gap-1.5 bg-[#EFECE7] p-1 rounded-full text-xs font-semibold">
        <button id="navWorkspace" class="spring rounded-full bg-white text-[#30343B] px-4 py-1.5 shadow-sm">Catch-Up &amp; Q&amp;A</button>
        <button id="navRead" class="spring rounded-full text-[#6B6E72] px-4 py-1.5">Read Book</button>
      </nav>

      <div class="flex items-center gap-2.5 text-xs">
        <span class="hidden sm:flex items-center gap-2 rounded-full bg-[#E7F5EB] px-3 py-2 text-[#398254] font-semibold">
          <span class="w-2 h-2 rounded-full bg-[#54B676]"></span>
          <span id="headerSafeStatus">Spoiler-free · 32%</span>
        </span>
        <select id="bookSelect" aria-label="Select book" class="rounded-full bg-white border border-[#E5E1DB] px-3 py-2 text-xs font-semibold max-w-[210px] truncate"></select>
        <button id="deleteBookBtn" title="Remove book from library" class="spring rounded-full bg-white border border-[#E5E1DB] hover:border-[#F1D5D5] text-[#8F918F] hover:text-[#C24141] w-9 h-9 flex items-center justify-center">
          <iconify-icon icon="lucide:trash-2" class="text-sm"></iconify-icon>
        </button>
      </div>
    </header>

    <!-- View 1: Catch-Up & Q&A -->
    <main id="viewWorkspace" class="max-w-[1220px] mx-auto p-6 lg:p-8">
      <div class="grid grid-cols-12 gap-6">
        <!-- Left Rail: Book Card + Library Upload -->
        <aside class="col-span-12 lg:col-span-4 space-y-5">
          <section class="rounded-[30px] bg-[#FEF9F3] p-6 soft-shadow">
            <div class="flex items-start justify-between gap-2">
              <div>
                <p class="text-[11px] font-bold uppercase tracking-[.16em] text-[#A69A8A]">Currently reading</p>
                <h2 id="cardBookTitle" class="archivo text-xl font-bold mt-2 leading-snug">Loading book...</h2>
                <p id="cardBookAuthor" class="text-xs text-[#88877F] mt-1"></p>
              </div>
              <span class="rounded-full bg-white px-2.5 py-1 text-[10px] font-bold text-[#A69A8A] uppercase" id="cardFormatBadge">EPUB</span>
            </div>
            <div class="mt-5 flex justify-between text-xs font-semibold">
              <span id="cardChapterTitle">Chapter 4</span>
              <span id="cardPctText" class="text-[#E57D5B]">32%</span>
            </div>
            <div class="h-2 rounded-full bg-[#EADFD1] mt-2 overflow-hidden">
              <div id="cardProgressBar" class="h-full rounded-full bg-[#E57D5B] transition-all duration-300" style="width: 32%"></div>
            </div>
            <p id="cardResumeNote" class="text-[11px] text-[#979188] mt-3">Saved bookmark ready</p>
            <button id="cardOpenReaderBtn" class="spring mt-4 w-full rounded-full bg-[#30343B] text-white py-2.5 text-xs font-bold flex items-center justify-center gap-2">
              <iconify-icon icon="lucide:book-open-check"></iconify-icon> Open &amp; Resume Reading
            </button>
          </section>

          <section class="rounded-[30px] bg-white p-6 soft-shadow">
            <div class="flex justify-between items-center">
              <h3 class="archivo font-bold">Add a book</h3>
              <iconify-icon icon="lucide:upload-cloud" class="text-[#E57D5B] text-xl"></iconify-icon>
            </div>
            <label id="dropZone" for="bookFile" class="mt-4 block cursor-pointer border-2 border-dashed border-[#DEDBD5] hover:border-[#E57D5B] rounded-[24px] p-5 text-center bg-[#FCFBF9] transition-colors">
              <iconify-icon icon="lucide:file-plus-2" class="text-2xl text-[#AAA69E]"></iconify-icon>
              <p class="text-xs mt-2 font-semibold">Drop a PDF, EPUB, or notes file</p>
              <p id="selectedFileName" class="text-[10px] text-[#9B9993] mt-1">Read inside Sidecar &amp; resume anytime</p>
              <input id="bookFile" type="file" class="hidden" accept=".epub,.pdf,.md,.txt,.azw,.kfx">
            </label>
            <button id="uploadBtn" class="spring mt-3 w-full rounded-full bg-[#E57D5B] text-white py-2.5 text-xs font-bold">Upload &amp; Open Book</button>
            <div id="uploadStatus" class="text-[11px] mt-2.5 font-medium"></div>
          </section>
        </aside>

        <!-- Right Stage: Reading Boundary + Catch-Up & Questions -->
        <section class="col-span-12 lg:col-span-8 space-y-5">
          <div class="flex flex-wrap items-center justify-between gap-3">
            <div>
              <p class="text-xs uppercase tracking-[.17em] text-[#A19E98] font-bold">Pick up right where you left off</p>
              <h1 class="archivo text-3xl font-bold tracking-tight mt-1">Catch up without spoilers.</h1>
            </div>
            <button id="catchupBtn" class="spring rounded-full bg-[#30343B] text-white px-5 py-3 text-sm font-bold flex items-center gap-2 shadow-sm">
              <iconify-icon icon="lucide:sparkles"></iconify-icon> Quick Recap So Far
            </button>
          </div>

          <section class="rounded-[30px] bg-white p-6 soft-shadow">
            <div class="flex flex-wrap items-center justify-between gap-2 mb-3">
              <span class="text-xs font-bold text-[#6B6E72]">Where did you stop?</span>
              <button id="toggleTocDrawerBtn" class="text-xs font-semibold text-[#A69A8A] hover:text-[#30343B]">Adjust chapters</button>
            </div>
            <div id="chapterPills" class="flex gap-2 flex-wrap"></div>

            <div class="mt-5 flex items-center gap-4">
              <span class="text-xs font-bold w-8">0%</span>
              <input id="pctSlider" aria-label="Reading progress" type="range" min="0" max="100" step="1" value="32" class="w-full">
              <span id="pctValue" class="archivo text-xl font-bold text-[#E57D5B] w-14 text-right">32%</span>
            </div>

            <!-- Collapsible Chapter Boundary Drawer -->
            <div id="tocDrawer" class="mt-4 rounded-2xl bg-[#FCFBF9] border border-[#EEEAE4] p-4 hidden">
              <p class="text-xs font-semibold text-[#6B6E72] mb-3">Match chapter end percentages if your edition differs:</p>
              <div class="overflow-x-auto max-h-56 overflow-y-auto">
                <table class="w-full text-xs text-left">
                  <thead>
                    <tr class="border-b border-[#EEEAE4] text-[#8F918F]">
                      <th class="py-2 pr-2">Ch</th>
                      <th class="py-2 pr-2">Title</th>
                      <th class="py-2">End %</th>
                    </tr>
                  </thead>
                  <tbody id="tocBody"></tbody>
                </table>
              </div>
            </div>

            <div class="mt-5 rounded-[24px] bg-[#FEF9F3] p-5">
              <label for="queryInput" class="text-sm font-bold block">Ask anything from the chapters you've read</label>
              <div class="mt-3 flex items-center gap-2 rounded-2xl bg-white border border-[#EEE5DA] px-4 py-2.5">
                <iconify-icon icon="lucide:search" class="text-[#E57D5B] text-lg shrink-0"></iconify-icon>
                <input id="queryInput" type="text" placeholder="e.g. Remind me how this concept works so far..." class="w-full text-sm text-[#30343B] bg-transparent outline-none">
                <button id="askBtn" class="spring rounded-full bg-[#E57D5B] text-white w-9 h-9 flex items-center justify-center shrink-0">
                  <iconify-icon icon="lucide:arrow-up"></iconify-icon>
                </button>
              </div>
              <div class="flex flex-wrap gap-2 mt-3">
                <button class="spring rounded-full bg-white border border-[#EEE5DA] px-3 py-1.5 text-[11px] font-semibold quick-q" data-q="Catch me up on write-ahead logging before I read replication.">Recap prior chapter</button>
                <button class="spring rounded-full bg-white border border-[#EEE5DA] px-3 py-1.5 text-[11px] font-semibold quick-q" data-q="What's that lock thing from earlier?">Find an earlier concept</button>
                <button class="spring rounded-full bg-white border border-[#EEE5DA] px-3 py-1.5 text-[11px] font-semibold quick-q" data-q="Walk through listing 4-1 group commit">Explain code example</button>
              </div>
            </div>
          </section>

          <!-- Clean Consumer Answer Card -->
          <section id="answerSection" class="rounded-[30px] bg-white p-6 soft-shadow hidden">
            <div class="flex items-center justify-between gap-3">
              <div class="flex items-center gap-2">
                <span id="statusDot" class="w-2.5 h-2.5 bg-[#54B676] rounded-full"></span>
                <h2 id="answerHeading" class="archivo text-lg font-bold">Answer up to your bookmark</h2>
              </div>
              <div class="flex items-center gap-2 text-[11px]">
                <button id="flagSpoilerBtn" class="text-[#9B9993] hover:text-[#B83B3B] font-semibold">Flag spoiler</button>
                <span class="text-[#DEDBD5]">·</span>
                <button id="flagIntentBtn" class="text-[#9B9993] hover:text-[#30343B] font-semibold">Not helpful</button>
              </div>
            </div>

            <div id="answerBox" class="text-sm leading-6 mt-4 text-[#30343B] bg-[#FCFBF9] border border-[#EEEAE4] rounded-2xl p-4 whitespace-pre-line"></div>

            <div class="mt-4 flex flex-wrap items-center justify-between gap-2">
              <div class="flex items-center gap-2">
                <button id="toggleQuotesBtn" class="spring rounded-full border border-[#CDE8D4] bg-[#F5FBF6] text-[#398254] px-3.5 py-1.5 text-xs font-bold">
                  View source passages (<span id="citeCount">0</span>)
                </button>
                <button id="fullPassageBtn" class="spring rounded-full border border-[#EEEAE4] bg-white text-[#6B6E72] px-3.5 py-1.5 text-xs font-semibold hidden">
                  Full text
                </button>
              </div>
              <span id="safeFooterNote" class="text-[11px] text-[#398254] font-semibold flex items-center gap-1">
                <iconify-icon icon="lucide:shield-check"></iconify-icon> Only used chapters you've read
              </span>
            </div>

            <div id="evidenceDrawer" class="mt-4 space-y-2.5 hidden"></div>
          </section>
        </section>
      </div>
    </main>

    <!-- View 2: Read Book & Resume -->
    <section id="viewRead" class="max-w-[1360px] mx-auto p-6 lg:p-8 hidden">
      <div class="rounded-[30px] bg-[#FEF9F3] p-5 soft-shadow mb-6 flex flex-wrap items-center justify-between gap-4">
        <div>
          <p class="text-[11px] font-bold uppercase tracking-[.16em] text-[#A69A8A]">Your book</p>
          <h2 id="readerBookTitle" class="archivo text-xl font-bold mt-1">Loading book...</h2>
          <p id="resumeStatusBadge" class="text-xs text-[#398254] font-semibold mt-1">Saved bookmark: Ch. 1 · Page 1</p>
        </div>
        <div class="flex flex-wrap items-center gap-2 text-xs">
          <div class="flex items-center gap-1 bg-white p-1 rounded-full border border-[#E5E1DB]">
            <button id="modePdfBtn" class="spring rounded-full px-3.5 py-1.5 font-semibold hidden">PDF View</button>
            <button id="modeTextBtn" class="spring rounded-full bg-[#30343B] text-white px-3.5 py-1.5 font-semibold">Clean Text</button>
          </div>
          <button id="jumpSavedBtn" class="spring rounded-full bg-[#E57D5B] text-white px-4 py-2 font-bold flex items-center gap-1.5">
            <iconify-icon icon="lucide:bookmark"></iconify-icon> Go to Bookmark
          </button>
        </div>
      </div>

      <div class="grid grid-cols-12 gap-6">
        <!-- Left Reader Pane -->
        <div class="col-span-12 lg:col-span-8">
          <div id="pdfReaderPane" class="rounded-[30px] bg-white p-5 soft-shadow hidden">
            <div class="flex flex-wrap items-center justify-between gap-3 mb-4 pb-3 border-b border-[#EEEAE4]">
              <div class="flex items-center gap-2 text-xs">
                <span class="font-bold text-[#30343B]">Current Page</span>
                <button id="prevPdfPageBtn" class="spring rounded-full bg-[#F3EEE7] px-2.5 py-1 font-bold">-</button>
                <input id="pdfPageInput" type="number" min="1" value="1" class="w-16 text-center rounded-full border border-[#E5E1DB] py-1 font-bold text-xs">
                <span id="pdfTotalPagesLabel" class="text-[#8F918F]">/ 1</span>
                <button id="nextPdfPageBtn" class="spring rounded-full bg-[#F3EEE7] px-2.5 py-1 font-bold">+</button>
              </div>
              <button id="savePdfPageBtn" class="spring rounded-full bg-[#30343B] text-white px-4 py-2 text-xs font-bold flex items-center gap-1.5">
                <iconify-icon icon="lucide:bookmark-check"></iconify-icon> Bookmark This Page
              </button>
            </div>
            <iframe id="pdfFrame" title="PDF Reader" class="w-full h-[680px] rounded-2xl border border-[#E9E5DF] bg-[#F8F7F5]"></iframe>
          </div>

          <div id="cleanReaderPane" class="rounded-[30px] bg-white p-6 lg:p-8 soft-shadow">
            <div class="flex flex-wrap items-center justify-between gap-2 mb-5 pb-3 border-b border-[#EEEAE4]">
              <span class="text-xs text-[#77756E]">Click <strong>Bookmark here</strong> when you pause — you'll resume at this exact paragraph next time.</span>
            </div>
            <div id="readerContent" class="space-y-4 max-h-[680px] overflow-y-auto pr-2"></div>
          </div>
        </div>

        <!-- Right Companion Sidecar -->
        <aside class="col-span-12 lg:col-span-4">
          <div class="lg:sticky lg:top-[96px] rounded-[30px] bg-[#30343B] text-white p-6 soft-shadow">
            <div class="flex items-center justify-between">
              <span class="text-xs uppercase tracking-[.16em] text-[#B8C0C8] font-bold">Reading Companion</span>
              <span id="readerLockPct" class="text-[#FFAB88] text-sm font-bold">32%</span>
            </div>
            <p class="text-[11px] text-[#B8C0C8] mt-1">Answers stay strictly up to your bookmark.</p>

            <button id="readCatchupBtn" class="spring mt-4 w-full rounded-full bg-[#E57D5B] text-white py-2.5 text-xs font-bold flex items-center justify-center gap-2">
              <iconify-icon icon="lucide:sparkles"></iconify-icon> Catch Me Up to Here
            </button>

            <div class="mt-3 flex items-center gap-2 rounded-2xl bg-[#41464E] px-3 py-2">
              <input id="readQueryInput" type="text" placeholder="Ask about what you've read..." class="w-full bg-transparent text-xs text-white placeholder-[#9CA3AF] outline-none">
              <button id="readAskBtn" class="spring rounded-full bg-white text-[#30343B] w-8 h-8 flex items-center justify-center shrink-0">
                <iconify-icon icon="lucide:arrow-up"></iconify-icon>
              </button>
            </div>

            <div id="readAnswerBox" class="mt-4 rounded-2xl bg-[#25292F] p-4 text-xs text-[#E2E8F0] leading-5 whitespace-pre-line">
              Bookmark where you stop, then ask anything when you return — zero future spoilers.
            </div>
            <div id="readBoundaryBadge" class="mt-3 flex items-center gap-2 rounded-full bg-[#3C604A] px-3 py-2 text-[10px] text-[#B9F0C8] font-bold">
              <iconify-icon icon="lucide:shield-check"></iconify-icon>
              <span>Spoiler-free up to your bookmark</span>
            </div>
          </div>
        </aside>
      </div>
    </section>
  </div>

<script>
let books = [];
let activeBookId = null;
let lastQueryId = null;
let lastCitations = [];
let quotesExpanded = false;
let fullQuoteMode = false;

let readerMode = "text";
let savedBookmarkId = null;
let savedPageNum = 1;
let readerTotalPages = 0;

async function api(url, opts = {}) {
  const res = await fetch(url, opts);
  const data = await res.json();
  if (!res.ok) throw new Error(data.error || "Request failed");
  return data;
}

function switchView(viewId) {
  ["viewWorkspace", "viewRead"].forEach(id => document.getElementById(id).classList.add("hidden"));
  document.getElementById(viewId).classList.remove("hidden");
  const navMap = { viewWorkspace: "navWorkspace", viewRead: "navRead" };
  Object.entries(navMap).forEach(([v, btnId]) => {
    const el = document.getElementById(btnId);
    el.className = v === viewId
      ? "spring rounded-full bg-white text-[#30343B] px-4 py-1.5 shadow-sm"
      : "spring rounded-full text-[#6B6E72] px-4 py-1.5";
  });
  if (viewId === "viewRead") loadReaderView(true);
}

async function loadBooks(selectId = null) {
  const data = await api("/api/v1/books");
  books = data.books;
  const sel = document.getElementById("bookSelect");
  sel.innerHTML = "";
  books.forEach(b => {
    const opt = document.createElement("option");
    opt.value = b.id;
    opt.textContent = b.title;
    sel.appendChild(opt);
  });
  if (books.length) {
    const savedId = Number(localStorage.getItem("activeBookId"));
    activeBookId = selectId || (books.some(b => b.id === activeBookId) ? activeBookId : (books.some(b => b.id === savedId) ? savedId : books[0].id));
    localStorage.setItem("activeBookId", String(activeBookId));
    sel.value = activeBookId;
    renderActiveBook();
  }
}

function renderActiveBook() {
  const b = books.find(x => x.id === Number(activeBookId));
  if (!b) return;
  const pct = Math.round(b.progress.current_pct || 0);
  const chNum = b.progress.current_chapter || 1;
  const pageNum = Number(b.progress.last_page_num || 1);

  document.getElementById("headerSafeStatus").textContent = `Spoiler-free · Ch. ${chNum} (${pct}%)`;
  document.getElementById("cardBookTitle").textContent = b.title;
  document.getElementById("cardBookAuthor").textContent = b.author;
  document.getElementById("cardFormatBadge").textContent = b.format.toUpperCase();
  document.getElementById("cardChapterTitle").textContent = `Chapter ${chNum}`;
  document.getElementById("cardPctText").textContent = `${pct}%`;
  document.getElementById("cardProgressBar").style.width = `${pct}%`;
  document.getElementById("cardResumeNote").textContent = b.total_pages
    ? `Saved at Page ${pageNum} of ${b.total_pages}`
    : `Saved at Chapter ${chNum} (${pct}%)`;

  document.getElementById("pctSlider").value = pct;
  document.getElementById("pctValue").textContent = `${pct}%`;

  const pills = document.getElementById("chapterPills");
  pills.innerHTML = "";
  b.chapters.forEach(ch => {
    const isCurrent = ch.chapter_num === chNum;
    const readYet = ch.progress_pct_end <= b.progress.current_pct;
    const btn = document.createElement("button");
    btn.className = `spring rounded-full px-3.5 py-1.5 text-xs font-semibold ${
      isCurrent ? "bg-[#30343B] text-white font-bold" : (readYet ? "bg-[#F3EEE7] text-[#30343B]" : "bg-[#FAF8F5] text-[#A19E98] border border-[#EEEAE4]")
    }`;
    btn.textContent = `Ch. ${ch.chapter_num}`;
    btn.title = ch.title;
    btn.onclick = () => setProgress(ch.progress_pct_end, "pill");
    pills.appendChild(btn);
  });

  const tbody = document.getElementById("tocBody");
  tbody.innerHTML = "";
  b.chapters.forEach(ch => {
    const tr = document.createElement("tr");
    tr.className = "border-b border-[#F3EFEA]";
    tr.innerHTML = `
      <td class="py-2 pr-2 font-bold">${ch.chapter_num}</td>
      <td class="py-2 pr-2">${ch.title}</td>
      <td class="py-2">
        <div class="flex items-center gap-1.5">
          <input type="number" class="w-16 rounded-full border border-[#E5E1DB] px-2.5 py-1 text-xs" value="${ch.progress_pct_end}" min="1" max="100" id="toc_${ch.chapter_num}">
          <button class="spring rounded-full bg-[#30343B] text-white px-2.5 py-1 text-xs font-semibold" onclick="saveToc(${ch.chapter_num})">Save</button>
        </div>
      </td>`;
    tbody.appendChild(tr);
  });
}

async function setProgress(pct, mode = "slider", extra = {}) {
  if (!activeBookId) return;
  const body = {input_mode: mode, ...extra};
  if (pct !== null && pct !== undefined) body.current_pct = Number(pct);
  await api(`/api/v1/books/${activeBookId}/progress`, {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify(body)
  });
  await loadBooks(activeBookId);
  if (!document.getElementById("viewRead").classList.contains("hidden")) {
    await loadReaderView(false);
  }
}

async function saveToc(chNum) {
  const val = document.getElementById(`toc_${chNum}`).value;
  await api(`/api/v1/books/${activeBookId}/toc`, {
    method: "PATCH",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify({chapter_num: chNum, new_pct_end: Number(val)})
  });
  await loadBooks(activeBookId);
}

function renderQuotes() {
  const drawer = document.getElementById("evidenceDrawer");
  const fullBtn = document.getElementById("fullPassageBtn");
  if (!quotesExpanded) {
    drawer.classList.add("hidden");
    fullBtn.classList.add("hidden");
    return;
  }
  drawer.classList.remove("hidden");
  if (!lastCitations.length) {
    fullBtn.classList.add("hidden");
    drawer.innerHTML = `<div class="rounded-2xl bg-[#FEF9F3] p-4 text-xs text-[#88877F]">You haven't reached that section in the book yet.</div>`;
    return;
  }
  fullBtn.classList.remove("hidden");
  fullBtn.textContent = fullQuoteMode ? "Show brief snippets" : "Show full text";
  drawer.innerHTML = lastCitations.map(c => {
    const safeText = c.text.replace(/</g, "&lt;");
    const body = (!fullQuoteMode && safeText.length > 180) ? safeText.slice(0, 180) + "..." : safeText;
    const isCode = body.includes("```");
    const bodyHtml = isCode ? `<pre class="code-block mt-2">${body.replace(/```python\\n?|```/g, "")}</pre>` : `<p class="mt-1.5 text-xs leading-5 text-[#4B4F55]">${body}</p>`;
    return `
      <div class="rounded-2xl bg-[#F8FAF8] border border-[#DCEEE1] p-4">
        <div class="text-[11px] font-bold text-[#398254]">Chapter ${c.chapter_num}</div>
        ${bodyHtml}
      </div>`;
  }).join("");
}

async function runQuery(text) {
  if (!activeBookId || !text.trim()) return;
  const data = await api(`/api/v1/books/${activeBookId}/query`, {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify({query: text})
  });
  lastQueryId = data.query_id;
  lastCitations = data.citations || [];
  quotesExpanded = false;
  fullQuoteMode = false;

  document.getElementById("answerSection").classList.remove("hidden");
  const refused = data.insufficient_within_boundary;
  document.getElementById("answerHeading").textContent = refused ? "Not covered up to your bookmark" : `Answer up to Ch. ${data.current_chapter} (${Math.round(data.current_pct)}%)`;
  document.getElementById("statusDot").className = `w-2.5 h-2.5 rounded-full ${refused ? "bg-[#E57D5B]" : "bg-[#54B676]"}`;
  document.getElementById("answerBox").textContent = data.answer_text;
  document.getElementById("citeCount").textContent = String(lastCitations.length);
  document.getElementById("safeFooterNote").innerHTML = `<iconify-icon icon="lucide:shield-check"></iconify-icon> ${refused ? "Kept upcoming chapters hidden" : "Only used chapters you've read"}`;

  document.getElementById("readAnswerBox").textContent = data.answer_text;
  document.getElementById("readBoundaryBadge").innerHTML = `<iconify-icon icon="lucide:shield-check"></iconify-icon> <span>${refused ? "Upcoming chapters stayed hidden" : "Spoiler-free up to " + Math.round(data.current_pct) + "%"}</span>`;
  renderQuotes();
}

function setReaderMode(mode, hasPdf) {
  readerMode = mode;
  const pdfBtn = document.getElementById("modePdfBtn");
  const txtBtn = document.getElementById("modeTextBtn");
  const pdfPane = document.getElementById("pdfReaderPane");
  const txtPane = document.getElementById("cleanReaderPane");
  if (hasPdf) pdfBtn.classList.remove("hidden");
  else pdfBtn.classList.add("hidden");

  if (mode === "pdf" && hasPdf) {
    pdfPane.classList.remove("hidden");
    txtPane.classList.add("hidden");
    pdfBtn.className = "spring rounded-full bg-[#30343B] text-white px-3.5 py-1.5 font-semibold";
    txtBtn.className = "spring rounded-full text-[#6B6E72] px-3.5 py-1.5 font-semibold";
  } else {
    pdfPane.classList.add("hidden");
    txtPane.classList.remove("hidden");
    txtBtn.className = "spring rounded-full bg-[#30343B] text-white px-3.5 py-1.5 font-semibold";
    if (hasPdf) pdfBtn.className = "spring rounded-full text-[#6B6E72] px-3.5 py-1.5 font-semibold";
  }
}

function jumpToSavedPosition() {
  if (readerMode === "pdf") {
    document.getElementById("pdfFrame").src = `/api/v1/books/${activeBookId}/file#page=${savedPageNum}`;
    return;
  }
  if (savedBookmarkId) {
    const target = document.getElementById(`reader-chunk-${savedBookmarkId}`);
    if (target) target.scrollIntoView({behavior: "smooth", block: "center"});
  }
}

async function loadReaderView(autoJump = false) {
  if (!activeBookId) return;
  const data = await api(`/api/v1/books/${activeBookId}/read`);
  const b = data.book;
  const prog = data.progress;
  savedBookmarkId = prog.last_chunk_id;
  savedPageNum = Number(prog.last_page_num || 1);
  readerTotalPages = Number(b.total_pages || 0);
  const pct = Math.round(prog.current_pct || 0);

  document.getElementById("readerBookTitle").textContent = b.title;
  document.getElementById("readerLockPct").textContent = `${pct}%`;
  const pageText = readerTotalPages ? ` · Page ${savedPageNum} of ${readerTotalPages}` : "";
  document.getElementById("resumeStatusBadge").textContent = `Saved bookmark: Ch. ${prog.current_chapter}${pageText} (${pct}%)`;

  const hasPdf = b.format === "pdf" && b.has_file;
  if (autoJump) setReaderMode(hasPdf ? "pdf" : "text", hasPdf);
  else setReaderMode(readerMode === "pdf" && hasPdf ? "pdf" : "text", hasPdf);

  if (hasPdf) {
    document.getElementById("pdfPageInput").value = savedPageNum;
    document.getElementById("pdfPageInput").max = Math.max(readerTotalPages, 1);
    document.getElementById("pdfTotalPagesLabel").textContent = `/ ${Math.max(readerTotalPages, 1)}`;
    const frame = document.getElementById("pdfFrame");
    if (autoJump || !frame.src.includes(`/api/v1/books/${activeBookId}/file`)) {
      frame.src = `/api/v1/books/${activeBookId}/file#page=${savedPageNum}`;
    }
  }

  const chMap = {};
  data.chapters.forEach(c => { chMap[c.chapter_num] = c.title; });
  const container = document.getElementById("readerContent");
  let lastCh = null;
  const parts = [];
  data.chunks.forEach(c => {
    if (c.chapter_num !== lastCh) {
      lastCh = c.chapter_num;
      parts.push(`<div class="pt-4 pb-1 border-b border-[#EEEAE4]"><span class="text-[11px] font-bold uppercase tracking-wider text-[#E57D5B]">Chapter ${c.chapter_num}</span><h3 class="archivo text-lg font-bold">${chMap[c.chapter_num] || ""}</h3></div>`);
    }
    const isSaved = Number(c.id) === Number(savedBookmarkId);
    const safe = c.text.replace(/</g, "&lt;");
    const bodyHtml = c.has_code
      ? `<pre class="code-block mt-2">${safe.replace(/```python\\n?|```/g, "")}</pre>`
      : `<p class="text-sm leading-6 text-[#30343B]">${safe}</p>`;
    const pageBadge = c.page_num ? `Page ${c.page_num}` : `${Math.round(c.progress_pct_end)}%`;
    parts.push(`
      <article id="reader-chunk-${c.id}" class="rounded-2xl p-4 transition-all ${isSaved ? "bg-[#FEF9F3] border-2 border-[#E57D5B]" : "bg-[#FAF8F5] border border-[#EEEAE4]"}">
        <div class="flex flex-wrap items-center justify-between gap-2 mb-2">
          <div class="flex items-center gap-2 text-[11px]">
            <span class="font-bold text-[#88877F]">${pageBadge}</span>
            ${isSaved ? '<span class="rounded-full bg-[#E57D5B] text-white px-2.5 py-0.5 font-bold">Bookmarked here</span>' : ""}
          </div>
          <button onclick="stopHereChunk(${c.id})" class="spring rounded-full ${isSaved ? "bg-[#30343B] text-white" : "bg-white border border-[#E5E1DB] text-[#30343B]"} px-3 py-1 text-[11px] font-semibold">
            ${isSaved ? "Saved" : "Bookmark here"}
          </button>
        </div>
        ${bodyHtml}
      </article>
    `);
  });
  container.innerHTML = parts.join("");
  if (autoJump && readerMode === "text") setTimeout(jumpToSavedPosition, 60);
}

async function stopHereChunk(cid) {
  await setProgress(null, "reader_stop", {chunk_id: cid});
}

async function uploadSelectedFile(file) {
  if (!file) return;
  document.getElementById("selectedFileName").textContent = file.name;
  const statusEl = document.getElementById("uploadStatus");
  const buf = await file.arrayBuffer();
  const bytes = new Uint8Array(buf);
  let bin = "";
  for (let i = 0; i < bytes.length; i++) bin += String.fromCharCode(bytes[i]);
  try {
    const res = await api("/api/v1/books", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({filename: file.name, content_base64: btoa(bin)})
    });
    statusEl.innerHTML = `<span class="text-[#398254]">Added "${res.title}". Opening reader...</span>`;
    localStorage.setItem("activeBookId", String(res.book_id));
    await loadBooks(res.book_id);
    switchView("viewRead");
  } catch (err) {
    statusEl.innerHTML = `<span class="text-[#C24141]">${err.message}</span>`;
  }
}

document.getElementById("navWorkspace").onclick = () => switchView("viewWorkspace");
document.getElementById("navRead").onclick = () => switchView("viewRead");
document.getElementById("cardOpenReaderBtn").onclick = () => switchView("viewRead");
document.getElementById("toggleTocDrawerBtn").onclick = () => document.getElementById("tocDrawer").classList.toggle("hidden");

document.getElementById("bookSelect").onchange = e => {
  activeBookId = Number(e.target.value);
  localStorage.setItem("activeBookId", String(activeBookId));
  renderActiveBook();
  if (!document.getElementById("viewRead").classList.contains("hidden")) loadReaderView(true);
};

document.getElementById("pctSlider").oninput = e => { document.getElementById("pctValue").textContent = `${e.target.value}%`; };
document.getElementById("pctSlider").onchange = e => setProgress(e.target.value, "slider");

document.getElementById("catchupBtn").onclick = () => runQuery("Catch me up before I continue reading");
document.getElementById("readCatchupBtn").onclick = () => runQuery("Catch me up before I continue reading");
document.getElementById("askBtn").onclick = () => runQuery(document.getElementById("queryInput").value);
document.getElementById("queryInput").addEventListener("keydown", e => { if (e.key === "Enter") runQuery(e.target.value); });
document.getElementById("readAskBtn").onclick = () => runQuery(document.getElementById("readQueryInput").value);
document.getElementById("readQueryInput").addEventListener("keydown", e => { if (e.key === "Enter") runQuery(e.target.value); });

document.querySelectorAll(".quick-q").forEach(btn => {
  btn.onclick = () => { document.getElementById("queryInput").value = btn.dataset.q; runQuery(btn.dataset.q); };
});

document.getElementById("toggleQuotesBtn").onclick = async () => {
  quotesExpanded = !quotesExpanded;
  renderQuotes();
  if (quotesExpanded && lastQueryId) {
    await api(`/api/v1/queries/${lastQueryId}/citation`, {method: "POST", headers: {"Content-Type": "application/json"}, body: "{}"});
  }
};
document.getElementById("fullPassageBtn").onclick = () => {
  fullQuoteMode = !fullQuoteMode;
  renderQuotes();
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
}

document.getElementById("modePdfBtn").onclick = () => { setReaderMode("pdf", true); jumpToSavedPosition(); };
document.getElementById("modeTextBtn").onclick = () => { setReaderMode("text", readerTotalPages > 0); jumpToSavedPosition(); };
document.getElementById("jumpSavedBtn").onclick = () => jumpToSavedPosition();
document.getElementById("prevPdfPageBtn").onclick = () => {
  const inp = document.getElementById("pdfPageInput");
  inp.value = Math.max(1, Number(inp.value) - 1);
};
document.getElementById("nextPdfPageBtn").onclick = () => {
  const inp = document.getElementById("pdfPageInput");
  inp.value = Math.min(Math.max(readerTotalPages, 1), Number(inp.value) + 1);
};
document.getElementById("savePdfPageBtn").onclick = async () => {
  const page = Number(document.getElementById("pdfPageInput").value || 1);
  await setProgress(null, "pdf_page", {page_num: page});
  document.getElementById("pdfFrame").src = `/api/v1/books/${activeBookId}/file#page=${page}`;
};

document.getElementById("bookFile").onchange = e => {
  if (e.target.files.length) document.getElementById("selectedFileName").textContent = e.target.files[0].name;
};
document.getElementById("uploadBtn").onclick = () => uploadSelectedFile(document.getElementById("bookFile").files[0]);
const dz = document.getElementById("dropZone");
dz.ondragover = e => { e.preventDefault(); dz.classList.add("border-[#E57D5B]"); };
dz.ondragleave = () => dz.classList.remove("border-[#E57D5B]");
dz.ondrop = e => {
  e.preventDefault();
  dz.classList.remove("border-[#E57D5B]");
  if (e.dataTransfer.files.length) uploadSelectedFile(e.dataTransfer.files[0]);
};

document.getElementById("deleteBookBtn").onclick = async () => {
  if (!activeBookId) return;
  await api(`/api/v1/books/${activeBookId}`, {method: "DELETE"});
  activeBookId = null;
  localStorage.removeItem("activeBookId");
  await loadBooks();
};

loadBooks();
</script>
</body>
</html>
"""
