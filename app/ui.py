"""Motion Light UI (adapted from SuperDesign prototype) wired to /api/v1 REST endpoints."""

HTML_PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Sidecar — Kindle Technical Ebook Companion</title>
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
    .mono { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; }
    pre.code-block { background: #1E2228; color: #F1F5F9; padding: 12px; border-radius: 14px; font-size: 12px; overflow-x: auto; white-space: pre-wrap; }
  </style>
</head>
<body>
  <div class="min-h-screen bg-[#F8F7F5] text-[#30343B] manrope">
    <!-- Top AppHeader -->
    <header class="h-[76px] border-b border-[#E9E5DF] bg-[#F8F7F5]/90 backdrop-blur-md sticky top-0 z-20 flex items-center justify-between px-6 lg:px-8 gap-3">
      <div class="flex items-center gap-3">
        <div class="w-10 h-10 rounded-2xl bg-[#E57D5B] text-white flex items-center justify-center shadow-sm">
          <iconify-icon icon="lucide:book-open" class="text-xl"></iconify-icon>
        </div>
        <div>
          <div class="archivo font-bold tracking-tight text-lg leading-tight">Sidecar</div>
          <div class="text-[11px] text-[#8F918F]">Kindle Technical Ebook Companion</div>
        </div>
      </div>

      <nav class="hidden md:flex items-center gap-2 bg-[#EFECE7] p-1 rounded-full text-xs font-semibold">
        <button id="navWorkspace" class="spring rounded-full bg-white text-[#30343B] px-4 py-1.5 shadow-sm">Workspace</button>
        <button id="navRead" class="spring rounded-full text-[#6B6E72] px-4 py-1.5">Read &amp; Resume</button>
        <button id="navToc" class="spring rounded-full text-[#6B6E72] px-4 py-1.5">TOC Editor</button>
        <button id="navTelemetry" class="spring rounded-full text-[#6B6E72] px-4 py-1.5">Telemetry &amp; Metrics</button>
      </nav>

      <div class="flex items-center gap-2.5 text-xs">
        <span class="hidden sm:flex items-center gap-2 rounded-full bg-[#E7F5EB] px-3 py-2 text-[#398254] font-semibold">
          <span class="w-2 h-2 rounded-full bg-[#54B676]"></span>Zero-spoiler mode on
        </span>
        <select id="bookSelect" class="rounded-full bg-white border border-[#E5E1DB] px-3 py-2 text-xs font-semibold max-w-[200px] truncate"></select>
        <button id="deleteBookBtn" title="Wipe book &amp; local SQLite index" class="spring rounded-full bg-white border border-[#F1D5D5] text-[#C24141] px-3 py-2 font-semibold">Delete</button>
      </div>
    </header>

    <!-- View 1: Main Workspace -->
    <main id="viewWorkspace" class="max-w-[1400px] mx-auto p-6 lg:p-8">
      <div class="grid grid-cols-12 gap-6">
        <!-- Left Rail: Book Status + Live Telemetry + DRM-Free Import -->
        <aside class="col-span-12 lg:col-span-3 space-y-5">
          <!-- BookStatusCard -->
          <section class="rounded-[30px] bg-[#FEF9F3] p-6 soft-shadow">
            <div class="flex items-start justify-between">
              <div>
                <p class="text-[11px] font-bold uppercase tracking-[.16em] text-[#A69A8A]">Reading now</p>
                <h2 id="cardBookTitle" class="archivo text-lg font-bold mt-2 leading-snug">Loading book...</h2>
                <p id="cardBookAuthor" class="text-xs text-[#88877F] mt-1">Local DRM-free index</p>
              </div>
              <span class="rounded-full bg-white px-2.5 py-1 text-[10px] font-bold text-[#A69A8A]" id="cardFormatBadge">EPUB</span>
            </div>
            <div class="mt-5 flex justify-between text-xs font-semibold">
              <span id="cardChapterTitle">Chapter 4</span>
              <span id="cardPctText" class="text-[#E57D5B]">32%</span>
            </div>
            <div class="h-2 rounded-full bg-[#EADFD1] mt-2 overflow-hidden">
              <div id="cardProgressBar" class="h-full rounded-full bg-[#E57D5B] transition-all duration-300" style="width: 32%"></div>
            </div>
            <div class="flex justify-between mt-3 text-[11px] text-[#979188]">
              <span>&gt;=48h break detected</span>
              <span id="cardChunkTotal">0 chunks</span>
            </div>
            <button id="cardOpenReaderBtn" class="spring mt-4 w-full rounded-full bg-[#30343B] text-white py-2 text-xs font-bold flex items-center justify-center gap-1.5">
              <iconify-icon icon="lucide:book-open-check"></iconify-icon> Read &amp; Resume Here
            </button>
          </section>

          <!-- Session Telemetry -->
          <section class="rounded-[30px] bg-[#F5F8FC] p-6 soft-shadow">
            <div class="flex justify-between items-center">
              <h3 class="archivo font-bold">Session telemetry</h3>
              <span class="rounded-full bg-white px-3 py-1 text-[10px] text-[#5E7790] font-bold flex items-center gap-1">
                <span class="w-1.5 h-1.5 rounded-full bg-[#54B676]"></span> LIVE
              </span>
            </div>
            <div class="grid grid-cols-2 gap-3 mt-4">
              <div class="rounded-2xl bg-white p-3">
                <p class="text-[11px] text-[#8C98A2]">Retrieval</p>
                <strong id="telRetrieval" class="archivo text-lg">—</strong>
                <p class="text-[10px] text-[#4E9B72] mt-0.5">&lt;350ms gate</p>
              </div>
              <div class="rounded-2xl bg-white p-3">
                <p class="text-[11px] text-[#8C98A2]">Synthesis</p>
                <strong id="telLatency" class="archivo text-lg">—</strong>
                <p class="text-[10px] text-[#4E9B72] mt-0.5">&lt;=2.0s gate</p>
              </div>
            </div>
            <div class="mt-4 flex items-center justify-between text-xs">
              <span class="text-[#71808A]">SQL Max Chunk</span>
              <b id="telMaxChunk" class="text-[#398254]">0% &lt;= 32%</b>
            </div>
            <div class="mt-2.5 flex items-center justify-between text-xs">
              <span class="text-[#71808A]">Events Logged</span>
              <b id="telEventCount">0</b>
            </div>
          </section>

          <!-- Drag-Drop Import Card -->
          <section class="rounded-[30px] bg-white p-6 soft-shadow">
            <div class="flex justify-between items-center">
              <h3 class="archivo font-bold">Import DRM-free book</h3>
              <iconify-icon icon="lucide:upload-cloud" class="text-[#E57D5B] text-xl"></iconify-icon>
            </div>
            <label id="dropZone" for="bookFile" class="mt-4 block cursor-pointer border-2 border-dashed border-[#DEDBD5] hover:border-[#E57D5B] rounded-[24px] p-5 text-center bg-[#FCFBF9] transition-colors">
              <iconify-icon icon="lucide:file-plus-2" class="text-2xl text-[#AAA69E]"></iconify-icon>
              <p class="text-xs mt-2 font-semibold">Click or drop EPUB, PDF, or MD</p>
              <p id="selectedFileName" class="text-[10px] text-[#9B9993] mt-1">DRM-free only · .azw &amp; scanned PDF blocked</p>
              <input id="bookFile" type="file" class="hidden" accept=".epub,.pdf,.md,.txt,.azw,.kfx">
            </label>
            <button id="uploadBtn" class="spring mt-3 w-full rounded-full bg-[#30343B] text-white py-2.5 text-xs font-bold">Index Book Locally</button>
            <div id="uploadStatus" class="text-[11px] mt-2.5 font-medium"></div>
          </section>
        </aside>

        <!-- Center Stage: Progress Boundary + Catch-Up + 3-Layer Citations -->
        <section class="col-span-12 lg:col-span-6 space-y-5">
          <div class="flex flex-wrap items-center justify-between gap-3">
            <div>
              <p class="text-xs uppercase tracking-[.17em] text-[#A19E98] font-bold">Catch-up workspace</p>
              <h1 class="archivo text-3xl font-bold tracking-tight mt-1">Resume without spoilers.</h1>
            </div>
            <button id="catchupBtn" class="spring rounded-full bg-[#30343B] text-white px-5 py-3 text-sm font-bold flex items-center gap-2 shadow-sm">
              <iconify-icon icon="lucide:play"></iconify-icon> 1-Click Break Catch-Up
            </button>
          </div>

          <!-- Progress & Query Card -->
          <section class="rounded-[30px] bg-white p-6 soft-shadow">
            <div id="chapterPills" class="flex gap-2 flex-wrap"></div>

            <div class="mt-5 flex items-center gap-4">
              <span class="text-xs font-bold w-8">0%</span>
              <input id="pctSlider" aria-label="Reading progress" type="range" min="0" max="100" step="1" value="32" class="w-full">
              <span id="pctValue" class="archivo text-xl font-bold text-[#E57D5B] w-14 text-right">32%</span>
            </div>

            <div class="mt-5 rounded-[24px] bg-[#FEF9F3] p-5">
              <div class="flex items-center justify-between">
                <label for="queryInput" class="text-sm font-bold">What would you like to understand?</label>
                <span class="text-[10px] text-[#A69A8A]">Strict SQL pre-filter up to locked %</span>
              </div>
              <div class="mt-3 flex items-center gap-2 rounded-2xl bg-white border border-[#EEE5DA] px-4 py-2.5">
                <iconify-icon icon="lucide:sparkles" class="text-[#E57D5B] text-lg shrink-0"></iconify-icon>
                <input id="queryInput" type="text" placeholder="Ask about WAL, Raft (spoiler trap), or 'that lock thing'..." class="w-full text-sm text-[#30343B] bg-transparent outline-none">
                <button id="askBtn" class="spring rounded-full bg-[#E57D5B] text-white w-9 h-9 flex items-center justify-center shrink-0">
                  <iconify-icon icon="lucide:arrow-up"></iconify-icon>
                </button>
              </div>
              <div class="flex flex-wrap gap-2 mt-3">
                <button class="spring rounded-full bg-white border border-[#EEE5DA] px-3 py-1.5 text-[11px] font-semibold quick-q" data-q="Catch me up on write-ahead logging before I read replication.">WAL catch-up</button>
                <button class="spring rounded-full bg-white border border-[#F5D0C5] text-[#B84A29] px-3 py-1.5 text-[11px] font-semibold quick-q" data-q="What consensus protocol does this book recommend? Raft?">Spoiler Trap: Raft</button>
                <button class="spring rounded-full bg-white border border-[#EEE5DA] px-3 py-1.5 text-[11px] font-semibold quick-q" data-q="What's that lock thing from earlier?">Ambiguous: Lock</button>
                <button class="spring rounded-full bg-white border border-[#EEE5DA] px-3 py-1.5 text-[11px] font-semibold quick-q" data-q="Walk through listing 4-1 group commit">Code: Listing 4-1</button>
              </div>
            </div>

            <div class="flex flex-wrap justify-between items-center mt-4 gap-2">
              <span class="text-[11px] text-[#77756E]">Locked invariant: <code class="mono bg-[#F3EEE7] px-2 py-0.5 rounded">progress_pct_end &lt;= <span id="sqlPct">32</span>%</code></span>
              <span class="flex items-center gap-1 text-[11px] text-[#398254] font-bold">
                <iconify-icon icon="lucide:shield-check"></iconify-icon> Boundary locked
              </span>
            </div>
          </section>

          <!-- Output & 3-Layer Citation Card -->
          <section id="answerSection" class="rounded-[30px] bg-white p-6 soft-shadow hidden">
            <div class="flex items-center justify-between gap-3">
              <div>
                <div class="flex items-center gap-2">
                  <span id="statusDot" class="w-2 h-2 bg-[#54B676] rounded-full"></span>
                  <span id="intentBadge" class="text-xs font-bold uppercase tracking-wider text-[#398254]">CATCH-UP READY</span>
                </div>
                <h2 class="archivo text-xl font-bold mt-1.5">Your spoiler-free response</h2>
              </div>
              <div class="flex items-center gap-2">
                <button id="flagSpoilerBtn" class="spring rounded-full border border-[#F3D2D2] text-[#B83B3B] px-3 py-1.5 text-[11px] font-semibold">Report spoiler</button>
                <button id="flagIntentBtn" class="spring rounded-full border border-[#E8E4DE] px-3 py-1.5 text-[11px] font-semibold">Not meant</button>
              </div>
            </div>

            <div id="answerBox" class="text-sm leading-6 mt-4 text-[#30343B] bg-[#FCFBF9] border border-[#EEEAE4] rounded-2xl p-4 whitespace-pre-line"></div>

            <!-- 3-Layer Tabs -->
            <div class="mt-4 grid grid-cols-3 gap-3">
              <button id="tabLayer1" class="spring text-left rounded-2xl border-2 border-[#CDE8D4] bg-[#F5FBF6] p-3.5">
                <p class="text-[10px] uppercase tracking-wider text-[#398254] font-bold">Layer 1</p>
                <b class="text-xs block mt-1">Short recap</b>
                <span id="wordCountBadge" class="text-[11px] text-[#398254]">0 / 60 words</span>
              </button>
              <button id="tabLayer2" class="spring text-left rounded-2xl border border-[#EEEAE4] bg-white p-3.5">
                <p class="text-[10px] uppercase tracking-wider text-[#AAA39B] font-bold">Layer 2</p>
                <b class="text-xs block mt-1">Context snippets</b>
                <span class="text-[11px] text-[#888]"><span id="citeCount">0</span> citations</span>
              </button>
              <button id="tabLayer3" class="spring text-left rounded-2xl border border-[#EEEAE4] bg-white p-3.5">
                <p class="text-[10px] uppercase tracking-wider text-[#AAA39B] font-bold">Layer 3</p>
                <b class="text-xs block mt-1">Full passages</b>
                <span class="text-[11px] text-[#888]">Expand verbatim</span>
              </button>
            </div>

            <div id="evidenceDrawer" class="mt-4 space-y-2.5 hidden"></div>

            <div class="mt-4 rounded-2xl bg-[#F8FAF8] px-4 py-3 text-xs text-[#626B65] flex flex-wrap items-center justify-between gap-2">
              <span id="metaBadge" class="mono text-[11px]">model: fake-llm-v2</span>
              <span id="boundaryProofBadge" class="flex items-center gap-1 text-[#398254] font-bold">
                <iconify-icon icon="lucide:check-circle-2"></iconify-icon> max_chunk &lt;= locked %
              </span>
            </div>
          </section>
        </section>

        <!-- Right Rail: Sticky Dark Charcoal Kindle Sidecar (380px compact look) -->
        <aside class="col-span-12 lg:col-span-3">
          <div class="lg:sticky lg:top-[96px] rounded-[30px] bg-[#30343B] text-white p-5 soft-shadow">
            <div class="flex items-center justify-between">
              <span class="text-xs uppercase tracking-[.16em] text-[#B8C0C8] font-bold">Kindle sidecar (380px)</span>
              <span class="w-2 h-2 rounded-full bg-[#65D18B]"></span>
            </div>

            <div class="mt-5 rounded-[24px] bg-[#41464E] p-4">
              <div class="flex justify-between items-center">
                <span id="sidecarChapter" class="text-xs font-semibold truncate pr-2">Ch. 4</span>
                <span id="sidecarPct" class="text-[#FFAB88] text-sm font-bold">32%</span>
              </div>
              <input id="sidecarSlider" aria-label="Sidecar progress" type="range" min="0" max="100" value="32" class="w-full mt-4">
              <div id="sidecarPills" class="grid grid-cols-3 gap-2 mt-4"></div>
            </div>

            <div class="mt-5">
              <div class="flex items-center justify-between">
                <h3 class="archivo font-bold">Quick recap</h3>
                <span id="sidecarLatency" class="text-[10px] text-[#8FE0AA] font-bold">Ready</span>
              </div>
              <p id="sidecarAnswer" class="text-xs text-[#CBD0D4] leading-5 mt-3">
                Click "1-Click Break Catch-Up" or ask a concept question to preview the spoiler-locked sidecar card.
              </p>
              <div class="mt-4 flex items-center gap-2 rounded-full bg-[#3C604A] px-3 py-2 text-[10px] text-[#B9F0C8] font-bold">
                <iconify-icon icon="lucide:shield-check"></iconify-icon>
                <span id="sidecarSafety">Spoiler-free · boundary locked</span>
              </div>
            </div>

            <button id="sidecarCatchupBtn" class="spring mt-5 w-full rounded-full bg-white text-[#30343B] py-3 text-xs font-bold flex items-center justify-center gap-2">
              <iconify-icon icon="lucide:chevron-right"></iconify-icon> Run Catch-Up in Sidecar
            </button>
            <p class="text-center text-[10px] text-[#9299A1] mt-3">Click Layer 2–3 tabs in main pane to verify quotes</p>
          </div>
        </aside>
      </div>
    </main>

    <!-- View 1B: Book Reader & Bookmark Resume -->
    <section id="viewRead" class="max-w-[1400px] mx-auto p-6 lg:p-8 hidden">
      <div class="rounded-[30px] bg-[#FEF9F3] p-5 soft-shadow mb-6 flex flex-wrap items-center justify-between gap-4">
        <div>
          <p class="text-[11px] font-bold uppercase tracking-[.16em] text-[#A69A8A]">Reading &amp; Resume</p>
          <h2 id="readerBookTitle" class="archivo text-xl font-bold mt-1">Loading book...</h2>
          <p id="resumeStatusBadge" class="text-xs text-[#398254] font-semibold mt-1">Resuming from saved position: Ch. 1 · Page 1 (10%)</p>
        </div>
        <div class="flex flex-wrap items-center gap-2 text-xs">
          <div class="flex items-center gap-1 bg-white p-1 rounded-full border border-[#E5E1DB]">
            <button id="modePdfBtn" class="spring rounded-full px-3.5 py-1.5 font-semibold hidden">PDF Viewer</button>
            <button id="modeTextBtn" class="spring rounded-full bg-[#30343B] text-white px-3.5 py-1.5 font-semibold">Clean Reader</button>
          </div>
          <button id="jumpSavedBtn" class="spring rounded-full bg-[#E57D5B] text-white px-4 py-2 font-bold flex items-center gap-1.5">
            <iconify-icon icon="lucide:bookmark"></iconify-icon> Jump to Where I Stopped
          </button>
        </div>
      </div>

      <div class="grid grid-cols-12 gap-6">
        <!-- Left Reader Pane -->
        <div class="col-span-12 lg:col-span-8">
          <!-- PDF Native Viewer Pane -->
          <div id="pdfReaderPane" class="rounded-[30px] bg-white p-5 soft-shadow hidden">
            <div class="flex flex-wrap items-center justify-between gap-3 mb-4 pb-3 border-b border-[#EEEAE4]">
              <div class="flex items-center gap-2 text-xs">
                <span class="font-bold text-[#30343B]">I stopped on PDF Page</span>
                <button id="prevPdfPageBtn" class="spring rounded-full bg-[#F3EEE7] px-2.5 py-1 font-bold">-</button>
                <input id="pdfPageInput" type="number" min="1" value="1" class="w-16 text-center rounded-full border border-[#E5E1DB] py-1 font-bold text-xs">
                <span id="pdfTotalPagesLabel" class="text-[#8F918F]">/ 1</span>
                <button id="nextPdfPageBtn" class="spring rounded-full bg-[#F3EEE7] px-2.5 py-1 font-bold">+</button>
              </div>
              <button id="savePdfPageBtn" class="spring rounded-full bg-[#30343B] text-white px-4 py-2 text-xs font-bold flex items-center gap-1.5">
                <iconify-icon icon="lucide:bookmark-check"></iconify-icon> Save Stopping Page &amp; Lock %
              </button>
            </div>
            <iframe id="pdfFrame" title="Uploaded PDF Reader" class="w-full h-[680px] rounded-2xl border border-[#E9E5DF] bg-[#F8F7F5]"></iframe>
          </div>

          <!-- Clean Scrollable Reader Pane (EPUB / PDF Extracted Text / MD) -->
          <div id="cleanReaderPane" class="rounded-[30px] bg-white p-6 lg:p-8 soft-shadow">
            <div class="flex flex-wrap items-center justify-between gap-2 mb-5 pb-3 border-b border-[#EEEAE4]">
              <span class="text-xs text-[#77756E]">Click <strong>Stop Here</strong> on any paragraph where you pause — your next session resumes right there.</span>
              <span class="rounded-full bg-[#E7F5EB] text-[#398254] px-3 py-1 text-[11px] font-bold">Auto-restored on return</span>
            </div>
            <div id="readerContent" class="space-y-4 max-h-[680px] overflow-y-auto pr-2"></div>
          </div>
        </div>

        <!-- Right Sidecar Ask Drawer inside Reader -->
        <aside class="col-span-12 lg:col-span-4">
          <div class="lg:sticky lg:top-[96px] rounded-[30px] bg-[#30343B] text-white p-6 soft-shadow">
            <div class="flex items-center justify-between">
              <span class="text-xs uppercase tracking-[.16em] text-[#B8C0C8] font-bold">Ask up to Saved Spot</span>
              <span id="readerLockPct" class="text-[#FFAB88] text-sm font-bold">32%</span>
            </div>
            <p class="text-[11px] text-[#B8C0C8] mt-1">Queries see ONLY text up to where you stopped reading.</p>

            <button id="readCatchupBtn" class="spring mt-4 w-full rounded-full bg-[#E57D5B] text-white py-2.5 text-xs font-bold flex items-center justify-center gap-2">
              <iconify-icon icon="lucide:sparkles"></iconify-icon> Resume Recap (&lt;= 60 words)
            </button>

            <div class="mt-3 flex items-center gap-2 rounded-2xl bg-[#41464E] px-3 py-2">
              <input id="readQueryInput" type="text" placeholder="Ask about anything before this point..." class="w-full bg-transparent text-xs text-white placeholder-[#9CA3AF] outline-none">
              <button id="readAskBtn" class="spring rounded-full bg-white text-[#30343B] w-8 h-8 flex items-center justify-center shrink-0">
                <iconify-icon icon="lucide:arrow-up"></iconify-icon>
              </button>
            </div>

            <div id="readAnswerBox" class="mt-4 rounded-2xl bg-[#25292F] p-4 text-xs text-[#E2E8F0] leading-5 whitespace-pre-line">
              Stop on any page or paragraph, then click Resume Recap or ask a question without spoilers.
            </div>
            <div id="readBoundaryBadge" class="mt-3 flex items-center gap-2 rounded-full bg-[#3C604A] px-3 py-2 text-[10px] text-[#B9F0C8] font-bold">
              <iconify-icon icon="lucide:shield-check"></iconify-icon>
              <span>Zero-spoiler boundary locked</span>
            </div>
          </div>
        </aside>
      </div>
    </section>

    <!-- View 2: TOC Editor -->
    <section id="viewToc" class="max-w-[960px] mx-auto p-6 lg:p-8 hidden">
      <div class="rounded-[30px] bg-white p-6 lg:p-8 soft-shadow">
        <div class="flex flex-wrap justify-between items-center gap-2 mb-5">
          <div>
            <p class="text-xs uppercase tracking-[.16em] text-[#A69A8A] font-bold">Chapter Boundaries</p>
            <h2 class="archivo text-2xl font-bold mt-1">Editable TOC (Audited in <code class="mono text-base">toc_edit_log</code>)</h2>
          </div>
          <span class="rounded-full bg-[#FEF9F3] px-3 py-1.5 text-xs font-semibold text-[#A69A8A]">Rescales chunk % cleanly</span>
        </div>
        <div class="overflow-x-auto">
          <table class="w-full text-sm text-left">
            <thead>
              <tr class="border-b border-[#EEEAE4] text-xs uppercase text-[#8F918F]">
                <th class="py-3 pr-3">Ch</th>
                <th class="py-3 pr-3">Title</th>
                <th class="py-3 pr-3">Current Range</th>
                <th class="py-3">Adjust End %</th>
              </tr>
            </thead>
            <tbody id="tocBody"></tbody>
          </table>
        </div>
      </div>
    </section>

    <!-- View 3: Telemetry & Metrics Inspector -->
    <section id="viewTelemetry" class="max-w-[1100px] mx-auto p-6 lg:p-8 hidden">
      <div class="rounded-[30px] bg-white p-6 lg:p-8 soft-shadow">
        <div class="flex justify-between items-center mb-4">
          <div>
            <p class="text-xs uppercase tracking-[.16em] text-[#A69A8A] font-bold">Module 3 · Part 3 Stack</p>
            <h2 class="archivo text-2xl font-bold mt-1">Live Telemetry &amp; Invariant Feed</h2>
          </div>
          <button id="refreshTelBtn" class="spring rounded-full bg-[#30343B] text-white px-4 py-2 text-xs font-bold">Refresh Events</button>
        </div>
        <pre id="telemetryBox" class="mono text-xs bg-[#F8F7F5] border border-[#E9E5DF] rounded-2xl p-4 overflow-x-auto max-h-[520px]"></pre>
      </div>
    </section>
  </div>

<script>
let books = [];
let activeBookId = null;
let lastQueryId = null;
let lastCitations = [];
let activeLayer = 1;

async function api(url, opts = {}) {
  const res = await fetch(url, opts);
  const data = await res.json();
  if (!res.ok) throw new Error(data.error || "Request failed");
  return data;
}

function switchView(viewId) {
  ["viewWorkspace", "viewRead", "viewToc", "viewTelemetry"].forEach(id => document.getElementById(id).classList.add("hidden"));
  document.getElementById(viewId).classList.remove("hidden");
  const navMap = { viewWorkspace: "navWorkspace", viewRead: "navRead", viewToc: "navToc", viewTelemetry: "navTelemetry" };
  Object.entries(navMap).forEach(([v, btnId]) => {
    const el = document.getElementById(btnId);
    if (v === viewId) {
      el.className = "spring rounded-full bg-white text-[#30343B] px-4 py-1.5 shadow-sm";
    } else {
      el.className = "spring rounded-full text-[#6B6E72] px-4 py-1.5";
    }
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
  const pct = Math.round(b.progress.current_pct);
  const chNum = b.progress.current_chapter;

  document.getElementById("cardBookTitle").textContent = b.title;
  document.getElementById("cardBookAuthor").textContent = b.author;
  document.getElementById("cardFormatBadge").textContent = b.format.toUpperCase();
  document.getElementById("cardChapterTitle").textContent = `Chapter ${chNum}`;
  document.getElementById("cardPctText").textContent = `${pct}%`;
  document.getElementById("cardProgressBar").style.width = `${pct}%`;
  document.getElementById("cardChunkTotal").textContent = `${b.total_chunks} chunks`;

  document.getElementById("pctSlider").value = pct;
  document.getElementById("pctValue").textContent = `${pct}%`;
  document.getElementById("sqlPct").textContent = pct;

  document.getElementById("sidecarSlider").value = pct;
  document.getElementById("sidecarPct").textContent = `${pct}%`;
  document.getElementById("sidecarChapter").textContent = `Ch. ${chNum} · Locked`;

  const pills = document.getElementById("chapterPills");
  pills.innerHTML = "";
  b.chapters.forEach(ch => {
    const isCurrent = ch.chapter_num === chNum;
    const locked = ch.progress_pct_end <= b.progress.current_pct;
    const btn = document.createElement("button");
    btn.className = `spring rounded-full px-3.5 py-1.5 text-xs font-semibold ${
      isCurrent ? "bg-[#30343B] text-white font-bold" : (locked ? "bg-[#F3EEE7] text-[#30343B]" : "bg-[#FAF8F5] text-[#A19E98] border border-[#EEEAE4]")
    }`;
    btn.textContent = isCurrent ? `I'm at Ch. ${ch.chapter_num} / ${Math.round(ch.progress_pct_end)}%` : `Ch. ${ch.chapter_num} / ${Math.round(ch.progress_pct_end)}%`;
    btn.onclick = () => setProgress(ch.progress_pct_end, "pill");
    pills.appendChild(btn);
  });

  // Sidecar 3 quick pills centered around current chapter
  const sp = document.getElementById("sidecarPills");
  sp.innerHTML = "";
  const centerIdx = Math.max(0, b.chapters.findIndex(c => c.chapter_num === chNum));
  const slice = b.chapters.slice(Math.max(0, centerIdx - 1), Math.max(3, centerIdx + 2)).slice(0, 3);
  slice.forEach(ch => {
    const btn = document.createElement("button");
    const active = ch.chapter_num === chNum;
    btn.className = `spring rounded-full px-2 py-2 text-[10px] ${active ? "bg-[#E57D5B] font-bold text-white" : "bg-[#555B63] text-white"}`;
    btn.textContent = `Ch. ${ch.chapter_num}`;
    btn.onclick = () => setProgress(ch.progress_pct_end, "pill");
    sp.appendChild(btn);
  });

  // TOC Table
  const tbody = document.getElementById("tocBody");
  tbody.innerHTML = "";
  b.chapters.forEach(ch => {
    const tr = document.createElement("tr");
    tr.className = "border-b border-[#F3EFEA]";
    tr.innerHTML = `
      <td class="py-3 pr-3 font-bold">${ch.chapter_num}</td>
      <td class="py-3 pr-3">${ch.title}</td>
      <td class="py-3 pr-3 mono text-xs text-[#77756E]">${ch.progress_pct_start}% – ${ch.progress_pct_end}%</td>
      <td class="py-3">
        <div class="flex items-center gap-2">
          <input type="number" class="w-20 rounded-full border border-[#E5E1DB] px-3 py-1 text-xs" value="${ch.progress_pct_end}" min="1" max="100" id="toc_${ch.chapter_num}">
          <button class="spring rounded-full bg-[#30343B] text-white px-3 py-1 text-xs font-semibold" onclick="saveToc(${ch.chapter_num})">Save</button>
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
  await loadTelemetry();
  if (!document.getElementById("viewRead").classList.contains("hidden")) {
    await loadReaderView(false);
  }
}

let readerMode = "text";
let savedBookmarkId = null;
let savedPageNum = 1;
let readerTotalPages = 0;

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
    const frame = document.getElementById("pdfFrame");
    frame.src = `/api/v1/books/${activeBookId}/file#page=${savedPageNum}`;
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
  const pageText = readerTotalPages ? ` · Page ${savedPageNum}/${readerTotalPages}` : "";
  document.getElementById("resumeStatusBadge").textContent = `Resuming from saved position: Ch. ${prog.current_chapter}${pageText} (${pct}%)`;

  const hasPdf = b.format === "pdf" && b.has_file;
  if (autoJump) {
    setReaderMode(hasPdf ? "pdf" : "text", hasPdf);
  } else {
    setReaderMode(readerMode === "pdf" && hasPdf ? "pdf" : "text", hasPdf);
  }

  if (hasPdf) {
    document.getElementById("pdfPageInput").value = savedPageNum;
    document.getElementById("pdfPageInput").max = Math.max(readerTotalPages, 1);
    document.getElementById("pdfTotalPagesLabel").textContent = `/ ${Math.max(readerTotalPages, 1)}`;
    const expectedSrc = `/api/v1/books/${activeBookId}/file#page=${savedPageNum}`;
    const frame = document.getElementById("pdfFrame");
    if (autoJump || !frame.src.includes(`/api/v1/books/${activeBookId}/file`)) {
      frame.src = expectedSrc;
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
    const futureNote = Number(c.progress_pct_end) > Number(prog.current_pct)
      ? `<span class="text-[10px] text-[#A19E98]">Unread beyond lock</span>`
      : `<span class="text-[10px] text-[#398254] font-semibold">Included in Q&amp;A lock</span>`;
    const safe = c.text.replace(/</g, "&lt;");
    const bodyHtml = c.has_code
      ? `<pre class="code-block mt-2">${safe.replace(/```python\\n?|```/g, "")}</pre>`
      : `<p class="text-sm leading-6 text-[#30343B]">${safe}</p>`;
    const pageBadge = c.page_num ? `Page ${c.page_num} · ` : "";
    parts.push(`
      <article id="reader-chunk-${c.id}" class="rounded-2xl p-4 transition-all ${isSaved ? "bg-[#FEF9F3] border-2 border-[#E57D5B]" : "bg-[#FAF8F5] border border-[#EEEAE4]"}">
        <div class="flex flex-wrap items-center justify-between gap-2 mb-2">
          <div class="flex items-center gap-2 text-[11px]">
            <span class="font-bold text-[#88877F]">${pageBadge}${Math.round(c.progress_pct_end)}%</span>
            ${isSaved ? '<span class="rounded-full bg-[#E57D5B] text-white px-2.5 py-0.5 font-bold">Stopped Here</span>' : futureNote}
          </div>
          <button onclick="stopHereChunk(${c.id})" class="spring rounded-full ${isSaved ? "bg-[#30343B] text-white" : "bg-white border border-[#E5E1DB] text-[#30343B]"} px-3 py-1 text-[11px] font-semibold">
            ${isSaved ? "Saved Spot" : "Stop Here · Lock " + Math.round(c.progress_pct_end) + "%"}
          </button>
        </div>
        ${bodyHtml}
      </article>
    `);
  });
  container.innerHTML = parts.join("");
  if (autoJump && readerMode === "text") {
    setTimeout(jumpToSavedPosition, 60);
  }
}

async function stopHereChunk(cid) {
  await setProgress(null, "reader_stop", {chunk_id: cid});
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

function renderEvidenceLayer(layer) {
  activeLayer = layer;
  const drawer = document.getElementById("evidenceDrawer");
  const l1 = document.getElementById("tabLayer1");
  const l2 = document.getElementById("tabLayer2");
  const l3 = document.getElementById("tabLayer3");
  [l1, l2, l3].forEach(el => el.className = "spring text-left rounded-2xl border border-[#EEEAE4] bg-white p-3.5");
  document.getElementById(`tabLayer${layer}`).className = "spring text-left rounded-2xl border-2 border-[#CDE8D4] bg-[#F5FBF6] p-3.5";

  if (layer === 1) {
    drawer.classList.add("hidden");
    return;
  }
  drawer.classList.remove("hidden");
  if (!lastCitations.length) {
    drawer.innerHTML = `<div class="rounded-2xl bg-[#FEF9F3] p-4 text-xs text-[#88877F]">No bounded passages used (scripted zero-spoiler refusal).</div>`;
    return;
  }
  drawer.innerHTML = lastCitations.map(c => {
    const safeText = c.text.replace(/</g, "&lt;");
    const snippet = layer === 2 ? (safeText.length > 160 ? safeText.slice(0, 160) + "..." : safeText) : safeText;
    const isCode = snippet.includes("```");
    const bodyHtml = isCode ? `<pre class="code-block mt-2">${snippet.replace(/```python\\n?|```/g, "")}</pre>` : `<p class="mt-1.5 text-xs leading-5 text-[#4B4F55]">${snippet}</p>`;
    return `
      <div class="rounded-2xl bg-[#F8FAF8] border border-[#DCEEE1] p-4">
        <div class="flex items-center justify-between text-[11px] font-bold text-[#398254]">
          <span>[Ch. ${c.chapter_num}] · chunk #${c.chunk_id}</span>
          <span>${c.pct}% progress bound</span>
        </div>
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

  document.getElementById("answerSection").classList.remove("hidden");
  const refused = data.insufficient_within_boundary;
  document.getElementById("intentBadge").textContent = refused ? "SPOILER BOUNDARY REFUSAL" : `${data.intent_type.replaceAll("_", " ")} · ${data.latency_ms}ms`;
  document.getElementById("intentBadge").className = `text-xs font-bold uppercase tracking-wider ${refused ? "text-[#C25E3C]" : "text-[#398254]"}`;
  document.getElementById("statusDot").className = `w-2 h-2 rounded-full ${refused ? "bg-[#E57D5B]" : "bg-[#54B676]"}`;

  document.getElementById("answerBox").textContent = data.answer_text;
  const wc = data.answer_text.trim().split(/\\s+/).length;
  document.getElementById("wordCountBadge").textContent = `${wc} / 60 words`;
  document.getElementById("citeCount").textContent = String(lastCitations.length);
  document.getElementById("metaBadge").textContent = `model: ${data.model_used} · latency: ${data.latency_ms}ms`;
  document.getElementById("boundaryProofBadge").innerHTML = `<iconify-icon icon="lucide:check-circle-2"></iconify-icon> max_chunk ${data.max_chunk_pct}% &lt;= ${data.current_pct}%`;

  // Sync Sidecar panel + Reader Sidecar
  document.getElementById("sidecarAnswer").textContent = data.answer_text;
  document.getElementById("sidecarLatency").textContent = `${data.latency_ms}ms`;
  document.getElementById("sidecarSafety").textContent = refused ? "Refused · zero leaks" : `Verified <= ${data.current_pct}%`;
  document.getElementById("readAnswerBox").textContent = data.answer_text;
  document.getElementById("readBoundaryBadge").innerHTML = `<iconify-icon icon="lucide:shield-check"></iconify-icon> <span>${refused ? "Refused · zero leaks" : "Verified <= " + data.current_pct + "% (max_chunk " + data.max_chunk_pct + "%)"}</span>`;

  renderEvidenceLayer(1);
  await loadTelemetry();
}

async function loadTelemetry() {
  const data = await api("/api/v1/telemetry");
  const events = data.events || [];
  document.getElementById("telEventCount").textContent = events.length;
  const lastSynth = events.find(e => e.event_name === "query_synthesized");
  if (lastSynth && lastSynth.payload) {
    const p = lastSynth.payload;
    document.getElementById("telRetrieval").textContent = `${p.retrieval_ms}ms`;
    document.getElementById("telLatency").textContent = `${p.llm_ms}ms`;
    document.getElementById("telMaxChunk").textContent = `${p.max_chunk_pct}% <= ${p.current_pct}%`;
  }
  document.getElementById("telemetryBox").textContent = JSON.stringify(events.slice(0, 15), null, 2);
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
    statusEl.innerHTML = `<span class="text-[#398254]">Indexed "${res.title}" (${res.total_chunks || "existing"} chunks). Opening reader...</span>`;
    localStorage.setItem("activeBookId", String(res.book_id));
    await loadBooks(res.book_id);
    await loadTelemetry();
    switchView("viewRead");
  } catch (err) {
    statusEl.innerHTML = `<span class="text-[#C24141]">${err.message}</span>`;
  }
}

document.getElementById("navWorkspace").onclick = () => switchView("viewWorkspace");
document.getElementById("navRead").onclick = () => switchView("viewRead");
document.getElementById("cardOpenReaderBtn").onclick = () => switchView("viewRead");
document.getElementById("navToc").onclick = () => switchView("viewToc");
document.getElementById("navTelemetry").onclick = () => switchView("viewTelemetry");
document.getElementById("bookSelect").onchange = e => {
  activeBookId = Number(e.target.value);
  localStorage.setItem("activeBookId", String(activeBookId));
  renderActiveBook();
  if (!document.getElementById("viewRead").classList.contains("hidden")) loadReaderView(true);
};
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
document.getElementById("readCatchupBtn").onclick = () => runQuery("Catch me up before I continue reading");
document.getElementById("readAskBtn").onclick = () => runQuery(document.getElementById("readQueryInput").value);
document.getElementById("readQueryInput").addEventListener("keydown", e => { if (e.key === "Enter") runQuery(e.target.value); });
document.getElementById("pctSlider").oninput = e => { document.getElementById("pctValue").textContent = `${e.target.value}%`; };
document.getElementById("pctSlider").onchange = e => setProgress(e.target.value, "slider");
document.getElementById("sidecarSlider").oninput = e => { document.getElementById("sidecarPct").textContent = `${e.target.value}%`; };
document.getElementById("sidecarSlider").onchange = e => setProgress(e.target.value, "slider");

document.getElementById("catchupBtn").onclick = () => runQuery("Catch me up before I continue reading");
document.getElementById("sidecarCatchupBtn").onclick = () => runQuery("Catch me up before I continue reading");
document.getElementById("askBtn").onclick = () => runQuery(document.getElementById("queryInput").value);
document.getElementById("queryInput").addEventListener("keydown", e => { if (e.key === "Enter") runQuery(e.target.value); });

document.querySelectorAll(".quick-q").forEach(btn => {
  btn.onclick = () => { document.getElementById("queryInput").value = btn.dataset.q; runQuery(btn.dataset.q); };
});

document.getElementById("tabLayer1").onclick = () => renderEvidenceLayer(1);
document.getElementById("tabLayer2").onclick = async () => {
  renderEvidenceLayer(2);
  if (lastQueryId) { await api(`/api/v1/queries/${lastQueryId}/citation`, {method: "POST", headers: {"Content-Type": "application/json"}, body: "{}"}); await loadTelemetry(); }
};
document.getElementById("tabLayer3").onclick = async () => {
  renderEvidenceLayer(3);
  if (lastQueryId) { await api(`/api/v1/queries/${lastQueryId}/citation`, {method: "POST", headers: {"Content-Type": "application/json"}, body: "{}"}); await loadTelemetry(); }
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
}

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
  await loadBooks();
  await loadTelemetry();
};
document.getElementById("refreshTelBtn").onclick = loadTelemetry;

loadBooks().then(loadTelemetry);
</script>
</body>
</html>
"""
