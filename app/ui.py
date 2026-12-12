"""Clean end-user Motion Light UI wired to /api/v1 endpoints with self-contained CSS."""

HTML_PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>PageLock — Spoiler-free book companion</title>
  <script src="https://cdn.tailwindcss.com"></script>
  <script src="https://code.iconify.design/iconify-icon/1.0.7/iconify-icon.min.js"></script>
  <script src="https://cdnjs.cloudflare.com/ajax/libs/pdf.js/3.11.174/pdf.min.js"></script>
  <style>
    @import url('https://fonts.googleapis.com/css2?family=Archivo:wght@500;600;700;800&family=Manrope:wght@400;500;600;700;800&display=swap');
    :root {
      --bg: #F8F7F5;
      --warm: #FEF9F3;
      --card: #FFFFFF;
      --ink: #30343B;
      --muted: #7B7E84;
      --coral: #E57D5B;
      --border: #E9E5DF;
      --green-bg: #E7F5EB;
      --green-ink: #2F7A4A;
    }
    * { box-sizing: border-box; }
    html, body { margin: 0; padding: 0; max-width: 100%; overflow-x: hidden; background: var(--bg); color: var(--ink); font-family: 'Manrope', -apple-system, BlinkMacSystemFont, sans-serif; }
    .hidden { display: none !important; }
    .archivo { font-family: 'Archivo', -apple-system, sans-serif; }
    .manrope { font-family: 'Manrope', -apple-system, sans-serif; }
    .spring { transition: transform .2s cubic-bezier(.34,1.56,.64,1), box-shadow .2s ease, background .2s ease; cursor: pointer; }
    .spring:hover { transform: translateY(-1.5px); }
    .spring:active { transform: scale(.98); }
    input[type=range] { accent-color: var(--coral); cursor: pointer; }
    .soft-shadow { box-shadow: 0 14px 36px rgba(79,73,66,.08); }
    pre.code-block { background: #1E2228; color: #F1F5F9; padding: 14px; border-radius: 14px; font-size: 12.5px; line-height: 1.5; max-width: 100%; overflow-x: auto; white-space: pre-wrap; word-break: break-word; margin: 8px 0 0; }

    /* Self-contained layout fallbacks so UI always looks crisp offline or behind proxies */
    .sc-header { position: sticky; top: 0; z-index: 20; display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 12px; min-height: 74px; padding: 10px 28px; background: rgba(248,247,245,.94); backdrop-filter: blur(10px); border-bottom: 1px solid var(--border); max-width: 100%; }
    .sc-brand { display: flex; align-items: center; gap: 12px; }
    .sc-logo { width: 40px; height: 40px; border-radius: 14px; background: var(--coral); color: #fff; display: flex; align-items: center; justify-content: center; font-weight: 800; }
    .sc-nav { display: flex; align-items: center; gap: 6px; background: #EFECE7; padding: 4px; border-radius: 999px; }
    .sc-nav button { border: 0; border-radius: 999px; padding: 7px 16px; font-size: 12px; font-weight: 700; background: transparent; color: #6B6E72; }
    .sc-nav button.is-active { background: #fff; color: var(--ink); box-shadow: 0 2px 8px rgba(0,0,0,.06); }
    .sc-main { max-width: 1240px; width: 100%; margin: 0 auto; padding: 18px 24px; }
    .sc-grid { display: grid; grid-template-columns: minmax(0, 1fr); gap: 20px; align-items: start; width: 100%; }
    .sc-grid > * { min-width: 0; max-width: 100%; }
    @media (min-width: 1024px) { .sc-grid { grid-template-columns: 340px minmax(0, 1fr); } .sc-grid-read { grid-template-columns: minmax(0, 1fr) 360px; } }
    .sc-card { background: var(--card); border-radius: 24px; padding: 18px 20px; border: 1px solid #F0ECE6; min-width: 0; max-width: 100%; }
    .sc-card-warm { background: var(--warm); border-radius: 24px; padding: 18px 20px; border: 1px solid #F2E7D8; min-width: 0; max-width: 100%; }
    .sc-card-dark { background: var(--ink); color: #fff; border-radius: 24px; padding: 20px; min-width: 0; max-width: 100%; }
    .sc-stack { display: flex; flex-direction: column; gap: 14px; min-width: 0; max-width: 100%; }
    .sc-btn-dark { border: 0; border-radius: 999px; background: var(--ink); color: #fff; padding: 11px 18px; font-size: 12.5px; font-weight: 700; display: inline-flex; align-items: center; justify-content: center; gap: 8px; }
    .sc-btn-coral { border: 0; border-radius: 999px; background: var(--coral); color: #fff; padding: 11px 18px; font-size: 12.5px; font-weight: 700; display: inline-flex; align-items: center; justify-content: center; gap: 8px; }
    .sc-pill-row { display: flex; flex-wrap: wrap; gap: 7px; max-height: 118px; overflow-y: auto; padding: 2px 2px 4px 0; }
    .sc-pill { border: 1px solid #EAE5DD; border-radius: 999px; padding: 6px 12px; font-size: 11.5px; font-weight: 600; background: #FAF8F5; color: #6E7176; white-space: nowrap; }
    .sc-pill.is-read { background: #F3EEE7; color: var(--ink); border-color: #E5DCD0; }
    .sc-pill.is-current { background: var(--ink); color: #fff; border-color: var(--ink); font-weight: 700; }
    .sc-chip { border: 1px solid #EEE5DA; border-radius: 999px; background: #fff; color: var(--ink); padding: 7px 13px; font-size: 11.5px; font-weight: 600; }
    .sc-chip:hover { border-color: var(--coral); color: #C65A38; }
    .sc-safe-pill { display: inline-flex; align-items: center; gap: 7px; border-radius: 999px; background: var(--green-bg); color: var(--green-ink); padding: 7px 12px; font-size: 12px; font-weight: 700; }
    .sc-select { border-radius: 999px; background: #fff; border: 1px solid #E5E1DB; padding: 7px 12px; font-size: 12px; font-weight: 600; color: var(--ink); max-width: min(240px, 100%); min-width: 0; }
    .sc-dropzone { display: block; cursor: pointer; border: 2px dashed #DEDBD5; border-radius: 20px; padding: 18px; text-align: center; background: #FCFBF9; margin-top: 14px; }
    .sc-dropzone:hover { border-color: var(--coral); }
    .sc-progress-track { height: 8px; border-radius: 999px; background: #EADFD1; overflow: hidden; margin-top: 8px; }
    .sc-progress-fill { height: 100%; border-radius: 999px; background: var(--coral); transition: width .25s ease; }
    .sc-search-bar { display: flex; align-items: center; gap: 8px; border-radius: 16px; background: #fff; border: 1px solid #EEE5DA; padding: 8px 12px; margin-top: 10px; min-width: 0; }
    .sc-search-bar input { flex: 1; min-width: 0; border: 0; outline: none; background: transparent; font-size: 13.5px; color: var(--ink); }
    .sc-answer-box { margin-top: 14px; border-radius: 18px; background: #FCFBF9; border: 1px solid #EEEAE4; padding: 16px; font-size: 13.5px; line-height: 1.65; color: var(--ink); white-space: pre-line; }
    .sc-reader-frame { width: 100%; height: 680px; border: 1px solid var(--border); border-radius: 18px; background: #F8F7F5; }
    .sc-accordion { display: block; max-height: 340px; overflow-y: auto; padding-right: 4px; }
    details.sc-ch-item { display: block; border: 1px solid #EDE8E0; border-radius: 14px; background: #FCFBF9; overflow: hidden; margin-bottom: 8px; transition: border-color .15s ease; }
    details.sc-ch-item[open] { border-color: #DFCBB7; background: #FFFDFB; }
    details.sc-ch-item.is-current { border-color: #E57D5B; background: #FEF9F3; }
    details.sc-ch-item summary { list-style: none; cursor: pointer; display: flex; align-items: center; justify-content: space-between; gap: 10px; padding: 10px 14px; font-size: 12.5px; font-weight: 700; min-height: 42px; }
    details.sc-ch-item summary::-webkit-details-marker { display: none; }
    details.sc-ch-item summary .sc-ch-left { display: flex; align-items: center; gap: 8px; flex: 1; min-width: 0; }
    details.sc-ch-item summary .sc-ch-title { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
    details.sc-ch-item summary .sc-ch-right { display: flex; align-items: center; gap: 8px; flex-shrink: 0; }
    details.sc-ch-item summary .sc-chevron { transition: transform .18s ease; color: #8F918F; flex-shrink: 0; }
    details.sc-ch-item[open] summary .sc-chevron { transform: rotate(90deg); color: var(--ink); }
    .sc-notes-body { max-height: 240px; overflow-y: auto; border-top: 1px solid #F0EAE1; background: #fff; }
    .sc-note-card { border-bottom: 1px solid #F3EFE9; padding: 10px 14px; background: #fff; font-size: 12px; }
    .sc-note-card:last-child { border-bottom: 0; }
    .sc-cat-bar { display: flex; flex-wrap: nowrap; gap: 6px; overflow-x: auto; min-width: 0; max-width: 100%; padding-bottom: 4px; }
    .sc-cat-chip { border: 1px solid #EAE5DD; border-radius: 999px; background: #FAF8F5; color: #5A5E65; padding: 5px 11px; font-size: 11px; font-weight: 700; white-space: nowrap; }
    .sc-cat-chip.is-active { background: var(--ink); color: #fff; border-color: var(--ink); }
    .sc-shelf-list { display: flex; flex-direction: column; gap: 8px; max-height: 230px; overflow-y: auto; margin-top: 10px; padding-right: 2px; }
    .sc-shelf-item { border: 1px solid #ECE7DF; border-radius: 16px; padding: 10px 12px; background: #FCFBF9; cursor: pointer; transition: border-color .15s ease, background .15s ease; }
    .sc-shelf-item:hover { border-color: var(--coral); background: #FFFDFB; }
    .sc-shelf-item.is-active { border-color: var(--coral); background: #FEF9F3; }
    .sc-modal-backdrop { position: fixed; inset: 0; z-index: 50; background: rgba(24,26,30,.42); backdrop-filter: blur(5px); display: flex; align-items: center; justify-content: center; padding: 20px; }
    .sc-modal { width: 100%; max-width: 410px; background: #fff; border-radius: 26px; padding: 26px; border: 1px solid #EDE8E0; box-shadow: 0 24px 60px rgba(30,34,40,.22); }

    /* Focus-visible rings, reduced motion, Chapter Tabs, and Focus Mode (/ui-skills) */
    button:focus-visible, select:focus-visible, input:focus-visible, summary:focus-visible { outline: 2px solid #2563EB; outline-offset: 2px; }
    @media (prefers-reduced-motion: reduce) {
      .spring, .sc-progress-fill, details.sc-ch-item, .sc-ch-tab { transition: none !important; transform: none !important; }
    }
    .sc-ch-tabs-wrap { display: flex; align-items: center; gap: 8px; margin-bottom: 16px; background: #fff; border: 1px solid rgba(226,222,214,.9); border-radius: 20px; padding: 7px 10px; box-shadow: 0 1px 3px 0 rgba(0,0,0,.04); min-width: 0; max-width: 100%; }
    .sc-ch-tabs { display: flex; align-items: center; gap: 6px; overflow-x: auto; scrollbar-width: thin; flex: 1; min-width: 0; padding: 2px; }
    .sc-ch-tab { display: inline-flex; align-items: center; gap: 6px; border: 1px solid #ECE7DF; border-radius: 999px; background: #FAF8F5; color: #4B4F55; padding: 6px 12px; font-size: 11.5px; font-weight: 600; white-space: nowrap; transition: all .15s ease-out; cursor: pointer; }
    .sc-ch-tab:hover { background: #F1EDE5; border-color: #DFD8CC; }
    .sc-ch-tab[aria-selected="true"] { background: #30343B; color: #fff; border-color: #30343B; font-weight: 700; box-shadow: 0 2px 6px rgba(48,52,59,.18); }
    .sc-ch-tab.is-locked { opacity: .68; }
    .sc-ch-step-btn { border: 1px solid #E8E3DA; border-radius: 999px; background: #FAF8F5; color: #30343B; width: 30px; height: 30px; display: inline-flex; align-items: center; justify-content: center; flex-shrink: 0; font-weight: 700; cursor: pointer; transition: background .15s ease-out; }
    .sc-ch-step-btn:hover { background: #EFECE5; }
    .sc-focus-bar { display: none; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap; background: rgba(255,255,255,.94); backdrop-filter: blur(10px); border: 1px solid #E9E4DC; border-radius: 20px; padding: 10px 16px; margin-bottom: 14px; box-shadow: 0 4px 16px rgba(48,52,59,.07); position: sticky; top: 12px; z-index: 25; }
    body.is-focus-mode { background: #FAF8F4; }
    body.is-focus-mode header.sc-header,
    body.is-focus-mode #readerMetaCard,
    body.is-focus-mode #readerSidecar,
    body.is-focus-mode #readerResumeBanner { display: none !important; }
    body.is-focus-mode #focusBar { display: flex; }
    body.is-focus-mode #viewRead { max-width: 960px !important; padding-top: 16px; padding-bottom: 28px; }
    body.is-focus-mode #readerGrid { grid-template-columns: 1fr !important; }
    body.is-focus-mode #pdfScrollBox,
    body.is-focus-mode #readerContent { height: calc(100vh - 210px); max-height: calc(100vh - 210px); }
    body.is-focus-mode #readerContent p.text-sm { font-size: 16px; line-height: 1.75; }

    /* Loading, Empty & Error States */
    @keyframes sc-spin { to { transform: rotate(360deg); } }
    @keyframes sc-pulse { 0%, 100% { opacity: 1; } 50% { opacity: .45; } }
    .sc-spinner { width: 18px; height: 18px; border: 2.5px solid #E5DFD6; border-top-color: var(--coral); border-radius: 50%; animation: sc-spin .75s linear infinite; flex-shrink: 0; display: inline-block; }
    .sc-spinner-dark { border-color: rgba(255,255,255,.32); border-top-color: #fff; }
    .sc-skeleton { border-radius: 12px; background: #EFEAE2; animation: sc-pulse 1.3s ease-in-out infinite; }
    @media (prefers-reduced-motion: reduce) {
      .sc-spinner, .sc-skeleton { animation: none !important; }
    }
    .sc-alert-error { border: 1px solid #F3C6C6; background: #FDF3F3; color: #9F2D2D; border-radius: 16px; padding: 12px 14px; font-size: 12.5px; }
    .sc-alert-loading { border: 1px solid #EAE4DA; background: #FAF8F4; color: #5A5E65; border-radius: 16px; padding: 12px 14px; font-size: 12.5px; }
  </style>
</head>
<body>
  <div class="min-h-screen manrope">
    <!-- Top Header -->
    <header class="sc-header">
      <div class="sc-brand">
        <div class="sc-logo shadow-sm">
          <iconify-icon icon="lucide:book-open" class="text-xl"></iconify-icon>
        </div>
        <div>
          <div class="archivo font-bold tracking-tight text-lg leading-tight">PageLock</div>
          <div class="text-[11px] text-[#8F918F]">Spoiler-free book companion</div>
        </div>
      </div>

      <nav id="navBar" class="sc-nav hidden">
        <button id="navWorkspace" class="spring is-active">Catch-Up &amp; Q&amp;A</button>
        <button id="navRead" class="spring">Read Book</button>
      </nav>

      <div class="flex flex-wrap items-center gap-2 text-xs">
        <div id="headerBookControls" class="hidden flex flex-wrap items-center gap-2">
          <span class="sc-safe-pill">
            <span class="w-2 h-2 rounded-full bg-[#54B676]"></span>
            <span id="headerSafeStatus">Spoiler-free</span>
          </span>
          <select id="bookSelect" aria-label="Select book" class="sc-select"></select>
          <button id="deleteBookBtn" title="Remove book from library" class="spring rounded-full bg-white border border-[#E5E1DB] hover:border-[#F1D5D5] text-[#8F918F] hover:text-[#C24141] w-9 h-9 flex items-center justify-center">
            <iconify-icon icon="lucide:trash-2" class="text-sm"></iconify-icon>
          </button>
        </div>
        <button id="openAuthBtn" class="spring rounded-full bg-[#30343B] text-white px-3.5 py-2 font-bold flex items-center gap-1.5 border-0">
          <iconify-icon icon="lucide:user"></iconify-icon>
          <span>Sign in</span>
        </button>
        <div id="userAccountPill" class="hidden flex items-center gap-2 rounded-full bg-white border border-[#E5E1DB] pl-1.5 pr-3 py-1">
          <span id="userInitialBadge" class="w-6 h-6 rounded-full bg-[#E57D5B] text-white text-[11px] font-extrabold flex items-center justify-center">U</span>
          <span id="userDisplayLabel" class="font-bold text-[#30343B] max-w-[110px] truncate">Reader</span>
          <button id="signOutBtn" type="button" class="text-[11px] font-semibold text-[#8F918F] hover:text-[#C24141] border-0 bg-transparent p-0">Sign out</button>
        </div>
      </div>
    </header>

    <!-- View 1: Catch-Up & Q&A -->
    <main id="viewWorkspace" class="sc-main">
      <!-- Global Non-Blocking Error Banner -->
      <div id="globalErrorBanner" role="alert" class="hidden mb-4 sc-alert-error flex flex-wrap items-center justify-between gap-3">
        <div class="flex items-center gap-2.5">
          <iconify-icon icon="lucide:alert-circle" class="text-base shrink-0"></iconify-icon>
          <span id="globalErrorText">Something went wrong.</span>
        </div>
        <div class="flex items-center gap-2">
          <button id="globalErrorRetryBtn" type="button" class="hidden spring rounded-full bg-[#9F2D2D] text-white px-3 py-1 text-[11px] font-bold border-0">Retry</button>
          <button id="dismissGlobalErrorBtn" type="button" class="text-[11px] font-bold text-[#9F2D2D] bg-transparent border-0">Dismiss</button>
        </div>
      </div>

      <!-- 1. Initial Loading State -->
      <section id="appLoadingState" aria-live="polite" class="max-w-lg mx-auto my-8 sc-card soft-shadow text-center py-10 px-6">
        <div class="flex justify-center mb-4"><span class="sc-spinner" style="width:28px;height:28px;"></span></div>
        <h2 class="archivo text-lg font-bold m-0 text-[#30343B]">Loading your library...</h2>
        <p class="text-xs text-[#7B7E84] mt-1.5 mb-5">Checking your books, categories, and saved bookmarks.</p>
        <div class="space-y-2.5 max-w-xs mx-auto">
          <div class="sc-skeleton h-3 w-full"></div>
          <div class="sc-skeleton h-3 w-4/5 mx-auto"></div>
        </div>
      </section>

      <!-- 2. Initial Load Error State -->
      <section id="appErrorState" role="alert" class="hidden max-w-lg mx-auto my-8 sc-card soft-shadow text-center py-9 px-6">
        <div class="w-12 h-12 rounded-2xl bg-[#FDF3F3] text-[#9F2D2D] mx-auto flex items-center justify-center mb-3">
          <iconify-icon icon="lucide:wifi-off" class="text-2xl"></iconify-icon>
        </div>
        <h2 class="archivo text-lg font-bold m-0 text-[#30343B]">Could not load your library</h2>
        <p id="appErrorText" class="text-xs text-[#9F2D2D] mt-2 mb-5">Check your connection and try again.</p>
        <button id="retryBootstrapBtn" type="button" class="spring sc-btn-dark">
          <iconify-icon icon="lucide:refresh-cw"></iconify-icon> Try again
        </button>
      </section>

      <!-- 3. Empty Library Onboarding State (Upload first before revealing other UI parts) -->
      <section id="emptyLibraryState" class="hidden max-w-xl mx-auto my-5 sc-card soft-shadow">
        <div class="text-center">
          <div class="w-12 h-12 rounded-2xl bg-[#FEF9F3] border border-[#F2E7D8] text-[#E57D5B] mx-auto flex items-center justify-center mb-3">
            <iconify-icon icon="lucide:book-plus" class="text-2xl"></iconify-icon>
          </div>
          <h1 class="archivo text-2xl font-bold tracking-tight m-0 text-[#30343B]">Upload a book to start reading</h1>
          <p class="text-xs text-[#7B7E84] mt-2 leading-relaxed">
            Drop a DRM-free PDF, EPUB, or Markdown book. Reading progress, chapter tabs, revision notes, and Q&amp;A appear right after your first upload.
          </p>
        </div>

        <label id="emptyDropZone" for="emptyBookFile" class="sc-dropzone mt-5 py-7">
          <iconify-icon icon="lucide:upload-cloud" class="text-3xl text-[#E57D5B]"></iconify-icon>
          <p class="text-sm mt-2 font-bold text-[#30343B]">Choose or drop a book file</p>
          <p id="emptySelectedFileName" class="text-xs text-[#88877F] mt-1">Supports .pdf, .epub, .md, and .txt (up to 50 MB)</p>
          <input id="emptyBookFile" type="file" class="hidden" accept=".epub,.pdf,.md,.txt,.azw,.kfx">
        </label>

        <div class="mt-4">
          <label for="emptyUploadCategorySelect" class="text-[11px] font-semibold text-[#7B7E84] block mb-1">Book category</label>
          <select id="emptyUploadCategorySelect" class="sc-select w-full max-w-none"></select>
          <input id="emptyUploadCustomCategoryInput" type="text" maxlength="40" placeholder="Enter custom category (e.g. Finance)" class="hidden mt-2 w-full rounded-full border border-[#E5E1DB] px-3 py-1.5 text-xs outline-none">
        </div>

        <button id="emptyUploadBtn" type="button" class="spring sc-btn-coral mt-4 w-full">
          <span>Upload &amp; Open Book</span>
        </button>
        <div id="emptyUploadStatus" class="mt-3" aria-live="polite"></div>

        <div id="emptyAuthHint" class="mt-5 pt-4 border-t border-[#EEEAE4] flex flex-wrap items-center justify-between gap-2 text-xs text-[#7B7E84]">
          <span>Already uploaded books to an account?</span>
          <button id="emptyAuthBtn" type="button" class="spring rounded-full bg-[#F3EEE7] text-[#30343B] px-3.5 py-1.5 font-bold border-0">Sign in to resume</button>
        </div>
      </section>

      <!-- 4. Populated Workspace (Hidden until >= 1 book exists) -->
      <div id="workspacePopulated" class="hidden">
        <div id="guestSyncBanner" class="mb-3.5 rounded-2xl bg-[#FEF9F3] border border-[#F2E7D8] px-4 py-2 flex flex-wrap items-center justify-between gap-2 text-xs">
          <div class="flex items-center gap-2.5 text-[#5A5E65]">
            <iconify-icon icon="lucide:bookmark-check" class="text-[#E57D5B] text-base shrink-0"></iconify-icon>
            <span><strong>Sign in</strong> to organize books by category and automatically resume your last read book next time.</span>
          </div>
          <button id="bannerAuthBtn" type="button" class="spring rounded-full bg-[#30343B] text-white px-3.5 py-1.5 text-[11px] font-bold border-0">
            Sign in / Create account
          </button>
        </div>

        <div class="sc-grid">
          <!-- Left Rail: Book Card + Categorized Shelf + Library Upload -->
          <aside class="sc-stack">
            <section class="sc-card-warm soft-shadow">
              <div class="flex items-start justify-between gap-2">
                <div>
                  <p class="text-[11px] font-bold uppercase tracking-[.16em] text-[#A69A8A] m-0">Currently reading</p>
                  <h2 id="cardBookTitle" class="archivo text-xl font-bold mt-2 leading-snug"></h2>
                  <p id="cardBookAuthor" class="text-xs text-[#88877F] mt-1"></p>
                </div>
                <span class="rounded-full bg-white px-2.5 py-1 text-[10px] font-bold text-[#A69A8A] uppercase" id="cardFormatBadge"></span>
              </div>
              <div class="mt-3 flex items-center justify-between gap-2">
                <span class="text-[11px] font-semibold text-[#88877F]">Category</span>
                <select id="activeCategorySelect" aria-label="Active book category" class="sc-select text-[11px] py-1 px-2.5"></select>
              </div>
              <div class="mt-4 flex justify-between text-xs font-semibold">
                <span id="cardChapterTitle" class="truncate max-w-[220px]"></span>
                <span id="cardPctText" class="text-[#E57D5B]">0%</span>
              </div>
              <div class="sc-progress-track">
                <div id="cardProgressBar" class="sc-progress-fill" style="width: 0%"></div>
              </div>
              <p id="cardResumeNote" class="text-[11px] text-[#979188] mt-3"></p>
              <button id="cardOpenReaderBtn" class="spring sc-btn-dark mt-4 w-full">
                <iconify-icon icon="lucide:book-open-check"></iconify-icon> Open &amp; Resume Reading
              </button>
            </section>

          <section class="sc-card soft-shadow">
            <div class="flex items-center justify-between gap-2 mb-2.5">
              <h3 class="archivo font-bold text-base m-0">My books by category</h3>
              <span id="libraryBookCount" class="rounded-full bg-[#F3EEE7] text-[#5A5E65] px-2.5 py-0.5 text-[10.5px] font-bold">0 books</span>
            </div>
            <div id="categoryFilterRow" class="sc-cat-bar"></div>
            <div id="libraryShelfList" class="sc-shelf-list"></div>
          </section>

          <section class="sc-card soft-shadow">
            <div class="flex justify-between items-center">
              <h3 class="archivo font-bold text-base m-0">Add a book</h3>
              <iconify-icon icon="lucide:upload-cloud" class="text-[#E57D5B] text-xl"></iconify-icon>
            </div>
            <label id="dropZone" for="bookFile" class="sc-dropzone">
              <iconify-icon icon="lucide:file-plus-2" class="text-2xl text-[#AAA69E]"></iconify-icon>
              <p class="text-xs mt-2 font-semibold">Drop a PDF, EPUB, or notes file</p>
              <p id="selectedFileName" class="text-[10px] text-[#9B9993] mt-1">Read inside PageLock &amp; resume anytime</p>
              <input id="bookFile" type="file" class="hidden" accept=".epub,.pdf,.md,.txt,.azw,.kfx">
            </label>
            <div class="mt-3">
              <label for="uploadCategorySelect" class="text-[11px] font-semibold text-[#7B7E84] block mb-1">Book category</label>
              <select id="uploadCategorySelect" class="sc-select w-full max-w-none"></select>
              <input id="uploadCustomCategoryInput" type="text" maxlength="40" placeholder="Enter custom category (e.g. Finance)" class="hidden mt-2 w-full rounded-full border border-[#E5E1DB] px-3 py-1.5 text-xs outline-none">
            </div>
            <button id="uploadBtn" class="spring sc-btn-coral mt-3 w-full">Upload &amp; Open Book</button>
            <div id="uploadStatus" class="text-[11px] mt-2.5 font-medium"></div>
          </section>
        </aside>

        <!-- Right Stage: Ask First (No Scroll) + Tab-Wise Chapter Notes -->
        <section class="sc-stack">
          <div class="flex flex-wrap items-center justify-between gap-3">
            <div>
              <p class="text-[11px] uppercase tracking-[.17em] text-[#A19E98] font-bold m-0">Pick up right where you left off</p>
              <h1 class="archivo text-2xl lg:text-3xl font-bold tracking-tight mt-0.5 mb-0">Catch up without spoilers.</h1>
            </div>
            <button id="catchupBtn" class="spring sc-btn-dark shadow-sm">
              <iconify-icon icon="lucide:sparkles"></iconify-icon> Quick Recap So Far
            </button>
          </div>

          <!-- Always visible above the fold: Ask + Progress Lock -->
          <section class="sc-card soft-shadow">
            <div class="rounded-[20px] bg-[#FEF9F3] p-4 border border-[#F2E7D8]">
              <div class="flex flex-wrap items-center justify-between gap-2">
                <label for="queryInput" class="text-sm font-bold">Ask anything from the chapters you've read</label>
                <span class="text-[11px] font-semibold text-[#88877F]">Uses chapters up to your bookmark</span>
              </div>
              <div class="sc-search-bar">
                <iconify-icon icon="lucide:search" class="text-[#E57D5B] text-lg shrink-0"></iconify-icon>
                <input id="queryInput" type="text" placeholder="e.g. Recap chapter 2, or explain a concept so far...">
                <button id="askBtn" class="spring rounded-full bg-[#E57D5B] text-white w-9 h-9 flex items-center justify-center shrink-0 border-0">
                  <iconify-icon icon="lucide:arrow-up"></iconify-icon>
                </button>
              </div>
              <div class="flex flex-wrap items-center justify-between gap-2 mt-2.5">
                <div class="flex flex-wrap gap-2">
                  <button id="quickRecapBtn" class="spring sc-chip quick-q" data-q="Recap prior chapter">Recap prior chapter</button>
                  <button id="quickConceptBtn" class="spring sc-chip quick-q" data-q="Find an earlier concept">Find an earlier concept</button>
                  <button id="quickCodeBtn" class="spring sc-chip quick-q" data-q="Explain code example">Explain code example</button>
                </div>
              </div>
            </div>

            <div class="mt-3.5 flex flex-wrap items-center gap-3">
              <span class="text-[11px] font-bold text-[#6B6E72]">Progress</span>
              <span class="text-xs font-bold w-7">0%</span>
              <input id="pctSlider" aria-label="Reading progress" type="range" min="0" max="100" step="1" value="32" class="flex-1 min-w-[140px]">
              <span id="pctValue" class="archivo text-lg font-bold text-[#E57D5B] w-12 text-right">32%</span>
              <select id="chapterSelect" aria-label="Jump to chapter" class="sc-select text-[11px] py-1 px-2.5"></select>
            </div>
          </section>

          <!-- Clean Consumer Answer Card -->
          <section id="answerSection" class="sc-card soft-shadow hidden">
            <div class="flex items-center justify-between gap-3">
              <div class="flex items-center gap-2">
                <span id="statusDot" class="w-2.5 h-2.5 bg-[#54B676] rounded-full"></span>
                <h2 id="answerHeading" class="archivo text-lg font-bold m-0">Answer up to your bookmark</h2>
              </div>
              <div class="flex items-center gap-2 text-[11px]">
                <button id="flagSpoilerBtn" class="text-[#9B9993] hover:text-[#B83B3B] font-semibold">Flag spoiler</button>
                <span class="text-[#DEDBD5]">·</span>
                <button id="flagIntentBtn" class="text-[#9B9993] hover:text-[#30343B] font-semibold">Not helpful</button>
              </div>
            </div>

            <div id="recapStyleBar" class="mt-3 hidden flex flex-wrap items-center gap-1.5 text-[11px]">
              <span class="text-[#88877F] font-semibold mr-1">Recap style:</span>
              <button type="button" data-style="takeaways" class="recap-style-btn spring rounded-full bg-[#30343B] text-white px-3 py-1 font-semibold">1. Key Takeaways</button>
              <button type="button" data-style="toolkit" class="recap-style-btn spring rounded-full bg-[#F3EEE7] text-[#30343B] px-3 py-1 font-semibold">2. Concepts &amp; Tools</button>
              <button type="button" data-style="bridge" class="recap-style-btn spring rounded-full bg-[#F3EEE7] text-[#30343B] px-3 py-1 font-semibold">3. Where I Left Off</button>
            </div>

            <div id="answerBox" class="sc-answer-box"></div>

            <div class="mt-4 flex flex-wrap items-center justify-between gap-2">
              <div class="flex flex-wrap items-center gap-2">
                <button id="toggleRevisionNotesBtn" class="spring rounded-full border border-[#F2D5C2] bg-[#FEF9F3] text-[#C65A38] px-3.5 py-1.5 text-xs font-bold hidden">
                  Chapter revision notes (<span id="revNoteCount">0</span>)
                </button>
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

            <div id="revisionNotesDrawer" class="mt-4 space-y-2 hidden"></div>
            <div id="evidenceDrawer" class="mt-4 space-y-2.5 hidden"></div>
          </section>

          <!-- Tab-Wise Chapter Contents & Revision Notes -->
          <section class="sc-card soft-shadow">
            <div class="flex flex-wrap items-center justify-between gap-2 mb-3">
              <span class="text-xs font-bold text-[#6B6E72]">Chapter contents &amp; revision notes</span>
              <button id="toggleTocDrawerBtn" type="button" class="text-xs font-semibold text-[#A69A8A] hover:text-[#30343B]">Adjust chapters</button>
            </div>

            <div class="flex items-center gap-2 mb-3">
              <button id="wsPrevChBtn" type="button" class="sc-ch-step-btn" title="Previous chapter" aria-label="Previous chapter"><iconify-icon icon="lucide:chevron-left"></iconify-icon></button>
              <div id="wsChapterTabs" role="tablist" aria-label="Workspace chapters" class="sc-ch-tabs"></div>
              <button id="wsNextChBtn" type="button" class="sc-ch-step-btn" title="Next chapter" aria-label="Next chapter"><iconify-icon icon="lucide:chevron-right"></iconify-icon></button>
            </div>

            <div id="wsChapterPanel" role="tabpanel" class="rounded-2xl border border-[#EDE8E0] bg-[#FCFBF9] overflow-hidden"></div>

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
          </section>
        </section>
      </div>
      </div>
    </main>

    <!-- View 2: Read Book & Resume -->
    <section id="viewRead" class="sc-main hidden" style="max-width: 1360px;">
      <div id="readerLoadingState" aria-live="polite" class="hidden max-w-lg mx-auto my-8 sc-card soft-shadow text-center py-10 px-6">
        <div class="flex justify-center mb-4"><span class="sc-spinner" style="width:28px;height:28px;"></span></div>
        <h2 class="archivo text-lg font-bold m-0 text-[#30343B]">Opening your book...</h2>
        <p class="text-xs text-[#7B7E84] mt-1.5">Loading chapters and your saved bookmark.</p>
      </div>
      <div id="readerErrorState" role="alert" class="hidden max-w-lg mx-auto my-8 sc-card soft-shadow text-center py-9 px-6">
        <h2 class="archivo text-lg font-bold m-0 text-[#30343B]">Unable to open this book</h2>
        <p id="readerErrorText" class="text-xs text-[#9F2D2D] mt-2 mb-4">Could not load book content.</p>
        <div class="flex justify-center gap-2">
          <button id="retryReaderBtn" type="button" class="spring sc-btn-dark">Retry</button>
          <button id="backToLibraryBtn" type="button" class="spring sc-chip">Back to library</button>
        </div>
      </div>
      <div id="readerBodyWrap">
      <div id="readerResumeBanner" class="hidden mb-4 rounded-2xl bg-[#E7F5EB] border border-[#BCE2C6] px-4 py-2.5 flex items-center justify-between gap-3 text-xs text-[#2F7A4A] font-semibold">
        <span id="readerResumeBannerText">Resumed your last read book</span>
        <button id="dismissResumeBannerBtn" type="button" class="text-[#2F7A4A] hover:text-[#1D5130] border-0 bg-transparent font-bold">Dismiss</button>
      </div>
      <div id="focusBar" class="sc-focus-bar" role="region" aria-label="Focus mode controls">
        <div class="flex items-center gap-2.5 min-w-0">
          <span class="rounded-full bg-[#FEF9F3] border border-[#F2D5C2] text-[#C65A38] px-2.5 py-0.5 text-[10.5px] font-bold">Focus Mode</span>
          <span id="focusBookLabel" class="archivo text-sm font-bold text-[#30343B] truncate max-w-[260px]">Book</span>
          <span id="focusChapterLabel" class="text-xs font-semibold text-[#6B6E72] truncate max-w-[220px]">Ch. 1</span>
        </div>
        <div class="flex items-center gap-2 text-xs">
          <button id="focusPrevChBtn" type="button" class="sc-ch-step-btn" title="Previous chapter" aria-label="Previous chapter"><iconify-icon icon="lucide:chevron-left"></iconify-icon></button>
          <button id="focusNextChBtn" type="button" class="sc-ch-step-btn" title="Next chapter" aria-label="Next chapter"><iconify-icon icon="lucide:chevron-right"></iconify-icon></button>
          <button id="focusBookmarkBtn" type="button" class="spring rounded-full bg-[#FEF4EC] text-[#C65A38] border border-[#F5D6C3] px-3 py-1.5 font-bold">Bookmark</button>
          <button id="exitFocusModeBtn" type="button" class="spring rounded-full bg-[#30343B] text-white px-3.5 py-1.5 font-bold border-0">Exit Focus (Esc)</button>
        </div>
      </div>

      <div id="readerMetaCard" class="sc-card-warm soft-shadow mb-5 flex flex-wrap items-center justify-between gap-4">
        <div>
          <div class="flex items-center gap-2">
            <p class="text-[11px] font-bold uppercase tracking-[.16em] text-[#A69A8A] m-0">Your book</p>
            <span id="readerCategoryBadge" class="rounded-full bg-white px-2.5 py-0.5 text-[10.5px] font-bold text-[#A69A8A] border border-[#E9E2D8]">General</span>
          </div>
          <h2 id="readerBookTitle" class="archivo text-xl font-bold mt-1 mb-0">Loading book...</h2>
          <p id="resumeStatusBadge" class="text-xs text-[#398254] font-semibold mt-1 mb-0" aria-live="polite">Saved bookmark: Ch. 1 · Page 1</p>
        </div>
        <div class="flex flex-wrap items-center gap-2 text-xs">
          <div class="flex items-center gap-1 bg-white p-1 rounded-full border border-[#E5E1DB]">
            <button id="modePdfBtn" class="spring rounded-full px-3.5 py-1.5 font-semibold hidden">PDF View</button>
            <button id="modeTextBtn" class="spring rounded-full bg-[#30343B] text-white px-3.5 py-1.5 font-semibold">Clean Text</button>
          </div>
          <button id="focusModeBtn" type="button" aria-pressed="false" class="spring rounded-full bg-white border border-[#E5E1DB] hover:border-[#30343B] text-[#30343B] px-3.5 py-2 font-bold inline-flex items-center gap-1.5">
            <iconify-icon icon="lucide:maximize-2"></iconify-icon>
            <span>Focus Mode</span>
          </button>
          <button id="jumpSavedBtn" class="spring sc-btn-coral py-2">
            <iconify-icon icon="lucide:bookmark"></iconify-icon> Go to Bookmark
          </button>
        </div>
      </div>

      <!-- Horizontal Chapter Switcher Tabs -->
      <div id="readerChapterTabsWrap" class="sc-ch-tabs-wrap">
        <button id="prevChapterTabBtn" type="button" class="sc-ch-step-btn" title="Previous chapter" aria-label="Previous chapter">
          <iconify-icon icon="lucide:chevron-left"></iconify-icon>
        </button>
        <div id="readerChapterTabs" role="tablist" aria-label="Book chapters" class="sc-ch-tabs"></div>
        <button id="nextChapterTabBtn" type="button" class="sc-ch-step-btn" title="Next chapter" aria-label="Next chapter">
          <iconify-icon icon="lucide:chevron-right"></iconify-icon>
        </button>
      </div>

      <div id="readerGrid" class="sc-grid sc-grid-read">
        <!-- Left Reader Pane -->
        <div>
          <div id="pdfReaderPane" class="sc-card soft-shadow hidden">
            <div class="flex flex-wrap items-center justify-between gap-3 mb-3 pb-3 border-b border-[#EEEAE4]">
              <div class="flex items-center gap-2 text-xs">
                <span class="font-bold text-[#30343B]">Current Page</span>
                <button id="prevPdfPageBtn" class="spring rounded-full bg-[#F3EEE7] px-2.5 py-1 font-bold">-</button>
                <input id="pdfPageInput" type="number" min="1" value="1" class="w-16 text-center rounded-full border border-[#E5E1DB] py-1 font-bold text-xs">
                <span id="pdfTotalPagesLabel" class="text-[#8F918F]">/ 1</span>
                <button id="nextPdfPageBtn" class="spring rounded-full bg-[#F3EEE7] px-2.5 py-1 font-bold">+</button>
                <button id="goPdfPageBtn" class="spring rounded-full bg-[#F3EEE7] px-3 py-1 font-semibold text-[#30343B]">Go</button>
              </div>
              <span class="text-[11px] text-[#88877F]">Click a page's top-right ribbon or the floating button to bookmark</span>
            </div>
            <div id="pdfViewportWrap" style="position: relative;">
              <div id="pdfScrollBox" class="h-[680px] overflow-y-auto rounded-2xl bg-[#EAE6DF] border border-[#DED8CE] p-4 space-y-4">
                <div id="pdfPagesHost" class="flex flex-col items-center gap-4 pb-16"></div>
              </div>
              <iframe id="pdfFrame" title="PDF Reader" class="sc-reader-frame hidden"></iframe>

              <!-- Floating bookmark overlay positioned over the bottom-right corner of the PDF page -->
              <div style="position: absolute; bottom: 18px; right: 24px; z-index: 15; display: flex; align-items: center; gap: 8px;">
                <span id="pdfSavedToast" class="hidden rounded-full bg-[#E7F5EB] text-[#2F7A4A] px-3 py-1.5 text-[11px] font-bold shadow-md border border-[#BCE2C6]">Saved!</span>
                <button id="savePdfPageBtn" class="spring sc-btn-dark" style="padding: 10px 16px; box-shadow: 0 10px 26px rgba(48,52,59,.28); backdrop-filter: blur(8px);">
                  <iconify-icon icon="lucide:bookmark-check"></iconify-icon>
                  <span>Bookmark This Page</span>
                  <span id="pdfBtnPageNum" style="opacity:.85; font-weight:600;">(p. 1)</span>
                </button>
              </div>
            </div>
          </div>

          <div id="cleanReaderPane" class="sc-card soft-shadow">
            <div class="flex flex-wrap items-center justify-between gap-2 mb-5 pb-3 border-b border-[#EEEAE4]">
              <span class="text-xs text-[#77756E]">Click <strong>Bookmark here</strong> when you pause — you'll resume at this exact paragraph next time.</span>
              <select id="readerChapterFilter" class="sc-select text-[11px] py-1 px-2.5"></select>
            </div>
            <div id="readerContent" class="space-y-4 max-h-[680px] overflow-y-auto pr-2"></div>
          </div>
        </div>

        <!-- Right Companion Sidecar -->
        <aside id="readerSidecar">
          <div class="lg:sticky lg:top-[96px] sc-card-dark soft-shadow">
            <div class="flex items-center justify-between">
              <span class="text-xs uppercase tracking-[.16em] text-[#B8C0C8] font-bold">Reading Companion</span>
              <span id="readerLockPct" class="text-[#FFAB88] text-sm font-bold">0%</span>
            </div>
            <p class="text-[11px] text-[#B8C0C8] mt-1">Answers stay strictly up to your bookmark.</p>

            <button id="readCatchupBtn" class="spring sc-btn-coral mt-4 w-full">
              <iconify-icon icon="lucide:sparkles"></iconify-icon> Catch Me Up to Here
            </button>

            <div class="mt-3 flex items-center gap-2 rounded-2xl bg-[#41464E] px-3 py-2">
              <input id="readQueryInput" type="text" placeholder="Ask about what you've read..." class="w-full bg-transparent text-xs text-white placeholder-[#9CA3AF] outline-none border-0">
              <button id="readAskBtn" class="spring rounded-full bg-white text-[#30343B] w-8 h-8 flex items-center justify-center shrink-0 border-0">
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
      </div>
    </section>
  </div>

  <!-- Lightweight Sign In / Create Account Modal -->
  <div id="authModal" class="sc-modal-backdrop hidden">
    <div class="sc-modal">
      <div class="flex items-center justify-between gap-2 mb-4">
        <div class="flex items-center gap-2 rounded-full bg-[#EFECE7] p-1 text-xs">
          <button id="authTabLogin" type="button" class="spring rounded-full bg-white text-[#30343B] px-3.5 py-1.5 font-bold border-0">Sign in</button>
          <button id="authTabRegister" type="button" class="spring rounded-full bg-transparent text-[#6B6E72] px-3.5 py-1.5 font-bold border-0">Create account</button>
        </div>
        <button id="closeAuthModalBtn" type="button" class="rounded-full bg-[#F5F2EC] text-[#6B6E72] w-8 h-8 flex items-center justify-center border-0">
          <iconify-icon icon="lucide:x"></iconify-icon>
        </button>
      </div>
      <h3 id="authModalTitle" class="archivo text-xl font-bold m-0">Sign in to PageLock</h3>
      <p class="text-xs text-[#7B7E84] mt-1 mb-4">Pick up right where you stopped in your last read book.</p>
      <div class="space-y-3">
        <div>
          <label for="authUsernameInput" class="text-[11px] font-bold text-[#5A5E65] block mb-1">Username or email</label>
          <input id="authUsernameInput" type="text" placeholder="e.g. karan@example.com" class="w-full rounded-xl border border-[#E5E1DB] px-3 py-2 text-sm outline-none">
        </div>
        <div id="authDisplayNameWrap" class="hidden">
          <label for="authDisplayNameInput" class="text-[11px] font-bold text-[#5A5E65] block mb-1">Your name</label>
          <input id="authDisplayNameInput" type="text" placeholder="e.g. Karan" class="w-full rounded-xl border border-[#E5E1DB] px-3 py-2 text-sm outline-none">
        </div>
        <div>
          <label for="authPasswordInput" class="text-[11px] font-bold text-[#5A5E65] block mb-1">Password</label>
          <input id="authPasswordInput" type="password" placeholder="At least 4 characters" class="w-full rounded-xl border border-[#E5E1DB] px-3 py-2 text-sm outline-none">
        </div>
        <div id="authErrorBox" class="hidden rounded-xl bg-[#FDF2F2] border border-[#F5D2D2] px-3 py-2 text-xs text-[#B83B3B] font-semibold"></div>
        <button id="authSubmitBtn" type="button" class="spring sc-btn-coral w-full mt-1">Sign in &amp; Resume Reading</button>
      </div>
    </div>
  </div>

<script>
let books = [];
let availableCategories = [];
let activeCategoryFilter = "All";
let lastReadBookId = null;
let currentUser = null;
let authMode = "login";
let activeBookId = null;
let lastQueryId = null;
let lastCitations = [];
let quotesExpanded = false;
let fullQuoteMode = false;

let readerMode = "text";
let focusModeActive = false;
let activeReaderChapterKey = "1";
let wsActiveTabChapter = null;
let savedBookmarkId = null;
let savedPageNum = 1;
let readerTotalPages = 0;
let readerChunksCache = [];
let readerChaptersCache = [];
let pdfDoc = null;
let loadedPdfBookId = null;
let loadedFrameKey = "";
let pdfRenderObserver = null;
let pdfTrackerObserver = null;
let pdfScrollLockUntil = 0;

let lastAttemptedQuery = "";
let globalRetryFn = null;

async function api(url, opts = {}) {
  let res;
  try {
    res = await fetch(url, opts);
  } catch (_) {
    throw new Error("Network error. Check your connection and try again.");
  }
  const rawText = await res.text();
  let data = {};
  if (rawText) {
    try {
      data = JSON.parse(rawText);
    } catch (_) {
      throw new Error(res.ok ? "Unexpected response from server." : `Server error (${res.status}). Please try again.`);
    }
  }
  if (!res.ok) throw new Error(data.error || `Request failed (${res.status})`);
  return data;
}

function setWorkspaceUiState(mode, errMsg = "") {
  document.getElementById("appLoadingState").classList.toggle("hidden", mode !== "loading");
  document.getElementById("appErrorState").classList.toggle("hidden", mode !== "error");
  document.getElementById("emptyLibraryState").classList.toggle("hidden", mode !== "empty");
  document.getElementById("workspacePopulated").classList.toggle("hidden", mode !== "ready");
  document.getElementById("navBar").classList.toggle("hidden", mode !== "ready");
  document.getElementById("headerBookControls").classList.toggle("hidden", mode !== "ready");
  if (mode === "error" && errMsg) {
    document.getElementById("appErrorText").textContent = errMsg;
  }
  if (mode !== "ready") {
    document.getElementById("answerSection").classList.add("hidden");
  }
}

function showGlobalError(msg, retryFn = null) {
  const banner = document.getElementById("globalErrorBanner");
  const textEl = document.getElementById("globalErrorText");
  const retryBtn = document.getElementById("globalErrorRetryBtn");
  globalRetryFn = retryFn;
  if (textEl) textEl.textContent = msg || "Something went wrong. Please try again.";
  if (retryBtn) retryBtn.classList.toggle("hidden", !retryFn);
  if (banner) banner.classList.remove("hidden");
}

function clearGlobalError() {
  globalRetryFn = null;
  const banner = document.getElementById("globalErrorBanner");
  if (banner) banner.classList.add("hidden");
}

function toggleFocusMode(forceState = null) {
  focusModeActive = forceState === null ? !focusModeActive : Boolean(forceState);
  document.body.classList.toggle("is-focus-mode", focusModeActive);
  const btn = document.getElementById("focusModeBtn");
  if (btn) {
    btn.setAttribute("aria-pressed", focusModeActive ? "true" : "false");
    btn.innerHTML = focusModeActive
      ? `<iconify-icon icon="lucide:minimize-2"></iconify-icon><span>Exit Focus</span>`
      : `<iconify-icon icon="lucide:maximize-2"></iconify-icon><span>Focus Mode</span>`;
  }
  const fBtn = document.getElementById("focusBookmarkBtn");
  if (fBtn) {
    fBtn.textContent = readerMode === "pdf" ? `Bookmark p. ${document.getElementById("pdfPageInput").value || 1}` : "Go to Bookmark";
  }
}

async function switchView(viewId) {
  if (viewId !== "viewRead" && focusModeActive) toggleFocusMode(false);
  ["viewWorkspace", "viewRead"].forEach(id => document.getElementById(id).classList.add("hidden"));
  document.getElementById(viewId).classList.remove("hidden");
  document.getElementById("navWorkspace").classList.toggle("is-active", viewId === "viewWorkspace");
  document.getElementById("navRead").classList.toggle("is-active", viewId === "viewRead");
  if (viewId === "viewRead") loadReaderView(true);
}

function shortChapterLabel(ch) {
  const clean = (ch.title || `Chapter ${ch.chapter_num}`).replace(/^Chapter\\s+\\d+\\.?\\s*/i, "");
  return clean.length > 26 ? `${ch.chapter_num}. ${clean.slice(0, 22)}…` : `${ch.chapter_num}. ${clean}`;
}

function populateCategorySelect(sel, includeAuto = false, currentVal = "General") {
  if (!sel) return;
  const presets = availableCategories.length
    ? availableCategories
    : ["Programming", "Systems & Data", "AI & ML", "Product & Design", "Science & Math", "Fiction & Literature", "General"];
  const list = [...presets];
  if (currentVal && currentVal !== "auto" && !list.includes(currentVal)) list.push(currentVal);
  sel.innerHTML = "";
  if (includeAuto) {
    const autoOpt = document.createElement("option");
    autoOpt.value = "auto";
    autoOpt.textContent = "Auto-detect category";
    sel.appendChild(autoOpt);
  }
  list.forEach(cat => {
    const opt = document.createElement("option");
    opt.value = cat;
    opt.textContent = cat;
    sel.appendChild(opt);
  });
  const customOpt = document.createElement("option");
  customOpt.value = "__custom__";
  customOpt.textContent = "+ Custom category...";
  sel.appendChild(customOpt);
  sel.value = includeAuto ? "auto" : (currentVal || "General");
}

function renderAuthState() {
  const openBtn = document.getElementById("openAuthBtn");
  const pill = document.getElementById("userAccountPill");
  const banner = document.getElementById("guestSyncBanner");
  if (currentUser) {
    if (openBtn) openBtn.classList.add("hidden");
    if (pill) pill.classList.remove("hidden");
    if (banner) banner.classList.add("hidden");
    const authHint = document.getElementById("emptyAuthHint");
    if (authHint) authHint.classList.add("hidden");
    const name = currentUser.display_name || currentUser.username || "Reader";
    document.getElementById("userInitialBadge").textContent = name.charAt(0).toUpperCase();
    document.getElementById("userDisplayLabel").textContent = name;
  } else {
    if (openBtn) openBtn.classList.remove("hidden");
    if (pill) pill.classList.add("hidden");
    if (banner) banner.classList.remove("hidden");
    const authHint = document.getElementById("emptyAuthHint");
    if (authHint) authHint.classList.remove("hidden");
  }
}

function renderCategoryControls() {
  const row = document.getElementById("categoryFilterRow");
  if (!row) return;
  const counts = {};
  books.forEach(b => {
    const cat = b.category || "General";
    counts[cat] = (counts[cat] || 0) + 1;
  });
  const usedCats = Object.keys(counts);
  if (activeCategoryFilter !== "All" && !usedCats.includes(activeCategoryFilter)) {
    activeCategoryFilter = "All";
  }
  const chips = [{label: "All", count: books.length}, ...usedCats.map(c => ({label: c, count: counts[c]}))];
  row.innerHTML = chips.map(ch => {
    const isAct = ch.label === activeCategoryFilter;
    return `<button type="button" onclick="setCategoryFilter('${escapeHtml(ch.label).replace(/'/g, "\\'")}')" class="sc-cat-chip spring ${isAct ? "is-active" : ""}">${escapeHtml(ch.label)} (${ch.count})</button>`;
  }).join("");
}

function setCategoryFilter(cat) {
  activeCategoryFilter = cat || "All";
  renderCategoryControls();
  renderLibraryShelf();
  const visible = getFilteredBooks();
  if (visible.length && !visible.some(b => b.id === Number(activeBookId))) {
    selectBook(visible[0].id, false);
  }
}

function getFilteredBooks() {
  if (activeCategoryFilter === "All") return books;
  return books.filter(b => (b.category || "General") === activeCategoryFilter);
}

function renderLibraryShelf() {
  const host = document.getElementById("libraryShelfList");
  const countEl = document.getElementById("libraryBookCount");
  if (!host) return;
  const filtered = getFilteredBooks();
  if (countEl) countEl.textContent = `${filtered.length} ${filtered.length === 1 ? "book" : "books"}`;
  if (!filtered.length) {
    host.innerHTML = `<div class="rounded-2xl bg-[#FCFBF9] border border-[#EEEAE4] p-3 text-xs text-[#88877F]">No books in this category yet. Upload one below or switch filter.</div>`;
    return;
  }
  host.innerHTML = filtered.map(b => {
    const isAct = Number(b.id) === Number(activeBookId);
    const isLast = Number(b.id) === Number(lastReadBookId);
    const pct = Math.round((b.progress && b.progress.current_pct) || 0);
    const cat = b.category || "General";
    return `
      <div class="sc-shelf-item ${isAct ? "is-active" : ""}" onclick="selectBook(${b.id}, false)">
        <div class="flex items-start justify-between gap-2">
          <div class="min-w-0">
            <div class="text-xs font-bold text-[#30343B] truncate">${escapeHtml(b.title)}</div>
            <div class="mt-1 flex flex-wrap items-center gap-1.5">
              <span class="rounded-full bg-white border border-[#E6DFD5] px-2 py-0.5 text-[10px] font-bold text-[#6E7176]">${escapeHtml(cat)}</span>
              ${isLast ? `<span class="rounded-full bg-[#E7F5EB] px-2 py-0.5 text-[10px] font-bold text-[#2F7A4A]">Last read</span>` : ""}
            </div>
          </div>
          <button type="button" onclick="event.stopPropagation(); selectBook(${b.id}, true)" title="Resume reading" class="spring rounded-full bg-[#30343B] text-white px-2.5 py-1 text-[10px] font-bold shrink-0 border-0">
            Resume ${pct}%
          </button>
        </div>
      </div>`;
  }).join("");
}

async function selectBook(bookId, openReader = false) {
  activeBookId = Number(bookId);
  wsActiveTabChapter = null;
  lastReadBookId = activeBookId;
  localStorage.setItem("activeBookId", String(activeBookId));
  const sel = document.getElementById("bookSelect");
  if (sel) sel.value = String(activeBookId);
  renderActiveBook();
  renderLibraryShelf();
  try {
    await api("/api/v1/auth/last-book", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({book_id: activeBookId})
    });
  } catch (_) {}
  if (openReader) {
    await switchView("viewRead");
  } else if (!document.getElementById("viewRead").classList.contains("hidden")) {
    await loadReaderView(true);
  }
}

async function loadBooks(selectId = null) {
  const data = await api("/api/v1/books");
  clearGlobalError();
  books = data.books || [];
  availableCategories = data.categories || availableCategories;
  lastReadBookId = data.last_read_book_id ? Number(data.last_read_book_id) : null;
  const upSel = document.getElementById("uploadCategorySelect");
  if (upSel && !upSel.options.length) populateCategorySelect(upSel, true, "auto");
  const emptyUpSel = document.getElementById("emptyUploadCategorySelect");
  if (emptyUpSel && !emptyUpSel.options.length) populateCategorySelect(emptyUpSel, true, "auto");

  const sel = document.getElementById("bookSelect");
  sel.innerHTML = "";
  books.forEach(b => {
    const opt = document.createElement("option");
    opt.value = b.id;
    opt.textContent = `${b.title} [${b.category || "General"}]`;
    sel.appendChild(opt);
  });
  if (books.length) {
    const savedId = Number(localStorage.getItem("activeBookId"));
    const preferred = selectId || (books.some(b => b.id === activeBookId) ? activeBookId : (books.some(b => b.id === lastReadBookId) ? lastReadBookId : (books.some(b => b.id === savedId) ? savedId : books[0].id)));
    activeBookId = Number(preferred);
    localStorage.setItem("activeBookId", String(activeBookId));
    sel.value = activeBookId;
    setWorkspaceUiState("ready");
    renderCategoryControls();
    renderLibraryShelf();
    renderActiveBook();
  } else {
    activeBookId = null;
    wsActiveTabChapter = null;
    localStorage.removeItem("activeBookId");
    document.getElementById("headerSafeStatus").textContent = "No book loaded";
    document.getElementById("wsChapterTabs").innerHTML = "";
    document.getElementById("wsChapterPanel").innerHTML = "";
    document.getElementById("chapterSelect").innerHTML = "";
    document.getElementById("tocBody").innerHTML = "";
    setWorkspaceUiState("empty");
    if (!document.getElementById("viewRead").classList.contains("hidden")) {
      switchView("viewWorkspace");
    }
  }
}

function renderActiveBook() {
  const b = books.find(x => x.id === Number(activeBookId));
  if (!b) return;
  const pct = Math.round(b.progress.current_pct || 0);
  const chNum = b.progress.current_chapter || 1;
  const pageNum = Number(b.progress.last_page_num || 1);
  const curChObj = b.chapters.find(c => c.chapter_num === chNum);
  const cat = b.category || "General";

  document.getElementById("headerSafeStatus").textContent = `Spoiler-free · Ch. ${chNum} (${pct}%)`;
  document.getElementById("cardBookTitle").textContent = b.title;
  document.getElementById("cardBookAuthor").textContent = b.author;
  document.getElementById("cardFormatBadge").textContent = b.format.toUpperCase();
  populateCategorySelect(document.getElementById("activeCategorySelect"), false, cat);
  document.getElementById("cardChapterTitle").textContent = curChObj ? curChObj.title : `Chapter ${chNum}`;
  document.getElementById("cardPctText").textContent = `${pct}%`;
  document.getElementById("cardProgressBar").style.width = `${pct}%`;
  document.getElementById("cardResumeNote").textContent = b.total_pages
    ? `Saved at Page ${pageNum} of ${b.total_pages}`
    : `Saved at Chapter ${chNum} (${pct}%)`;

  document.getElementById("pctSlider").value = pct;
  document.getElementById("pctValue").textContent = `${pct}%`;

  const sug = b.suggestions || {};
  const rBtn = document.getElementById("quickRecapBtn");
  const cBtn = document.getElementById("quickConceptBtn");
  const kBtn = document.getElementById("quickCodeBtn");
  rBtn.dataset.q = sug.recap || "Recap prior chapter";
  rBtn.title = rBtn.dataset.q;
  cBtn.dataset.q = sug.concept || "Find an earlier concept";
  cBtn.title = cBtn.dataset.q;
  kBtn.dataset.q = sug.code || "Explain code example";
  kBtn.title = kBtn.dataset.q;

  const chSelect = document.getElementById("chapterSelect");
  chSelect.innerHTML = "";
  b.chapters.forEach(ch => {
    const opt = document.createElement("option");
    opt.value = ch.progress_pct_end;
    opt.textContent = `${ch.chapter_num}. ${ch.title} (${Math.round(ch.progress_pct_end)}%)`;
    if (ch.chapter_num === chNum) opt.selected = true;
    chSelect.appendChild(opt);
  });

  if (!wsActiveTabChapter || !b.chapters.some(c => Number(c.chapter_num) === Number(wsActiveTabChapter))) {
    wsActiveTabChapter = chNum;
  }
  renderWorkspaceChapterTabs(b, wsActiveTabChapter);

  const tbody = document.getElementById("tocBody");
  tbody.innerHTML = "";
  b.chapters.forEach(ch => {
    const tr = document.createElement("tr");
    tr.className = "border-b border-[#F3EFEA]";
    tr.innerHTML = `
      <td class="py-2 pr-2 font-bold">${ch.chapter_num}</td>
      <td class="py-2 pr-2">${escapeHtml(ch.title)}</td>
      <td class="py-2">
        <div class="flex items-center gap-1.5">
          <input type="number" class="w-16 rounded-full border border-[#E5E1DB] px-2.5 py-1 text-xs" value="${ch.progress_pct_end}" min="1" max="100" id="toc_${ch.chapter_num}">
          <button class="spring rounded-full bg-[#30343B] text-white px-2.5 py-1 text-xs font-semibold" onclick="saveToc(${ch.chapter_num})">Save</button>
        </div>
      </td>`;
    tbody.appendChild(tr);
  });
}

function renderWorkspaceChapterTabs(b, selectedChNum) {
  const tabsHost = document.getElementById("wsChapterTabs");
  const panelHost = document.getElementById("wsChapterPanel");
  if (!tabsHost || !panelHost || !b) return;
  const curCh = Number(b.progress.current_chapter || 1);
  wsActiveTabChapter = Number(selectedChNum || curCh);

  tabsHost.innerHTML = b.chapters.map(ch => {
    const chN = Number(ch.chapter_num);
    const isSel = chN === wsActiveTabChapter;
    const isLocked = Boolean(ch.locked || ch.progress_pct_start > b.progress.current_pct);
    return `<button type="button" role="tab" aria-selected="${isSel ? "true" : "false"}" tabindex="${isSel ? "0" : "-1"}" data-ch="${chN}" title="${escapeHtml(ch.title)}" onclick="selectWorkspaceChapterTab(${chN})" class="sc-ch-tab ${isLocked ? "is-locked" : ""}">${escapeHtml(shortChapterLabel(ch))}</button>`;
  }).join("");

  const activeBtn = tabsHost.querySelector(`.sc-ch-tab[data-ch="${wsActiveTabChapter}"]`);
  if (activeBtn) activeBtn.scrollIntoView({behavior: "smooth", inline: "center", block: "nearest"});

  const ch = b.chapters.find(c => Number(c.chapter_num) === wsActiveTabChapter) || b.chapters[0];
  if (!ch) { panelHost.innerHTML = ""; return; }
  const isCurrent = Number(ch.chapter_num) === curCh;
  const isLocked = Boolean(ch.locked || ch.progress_pct_start > b.progress.current_pct);
  const notes = ch.revision_notes || [];
  const badgeCls = isCurrent
    ? "bg-[#E57D5B] text-white"
    : (isLocked ? "bg-[#F1EFEA] text-[#9B9993]" : "bg-[#E7F5EB] text-[#2F7A4A]");
  const badgeText = isCurrent ? "Reading now" : (isLocked ? "Locked ahead" : `Studied (${notes.length})`);

  const notesHtml = isLocked
    ? `<div class="sc-note-card text-[#8F918F]">Locked until you reach ${Math.round(ch.progress_pct_start)}%. Spoiler-free guardrail stays active.</div>`
    : (notes.length
        ? notes.map(n => {
            const pNum = Number(n.page_num || 0);
            const cid = Number(n.chunk_id || 0);
            const jumpLbl = pNum ? `p. ${pNum}` : `Ch. ${ch.chapter_num}`;
            const apis = (n.apis || []).map(a => `<span class="rounded-full bg-[#F3EEE7] text-[#30343B] px-2 py-0.5 text-[10px] font-semibold">${escapeHtml(a)}</span>`).join(" ");
            return `
              <div class="sc-note-card">
                <div class="flex items-start justify-between gap-2">
                  <div class="font-bold text-[#30343B]">${escapeHtml(n.topic)}</div>
                  <button type="button" onclick="jumpToReference(${pNum}, ${cid}, ${ch.chapter_num})" class="spring inline-flex items-center gap-1 rounded-full bg-[#FEF4EC] hover:bg-[#E57D5B] text-[#C65A38] hover:text-white border border-[#F5D6C3] px-2 py-0.5 text-[10.5px] font-bold shrink-0">
                    <iconify-icon icon="lucide:corner-up-right"></iconify-icon><span>${jumpLbl}</span>
                  </button>
                </div>
                <p class="mt-1 mb-0 text-[11.5px] leading-5 text-[#5A5E65]">${escapeHtml(n.summary)}</p>
                ${apis ? `<div class="mt-1.5 flex flex-wrap gap-1">${apis}</div>` : ""}
              </div>`;
          }).join("")
        : `<div class="sc-note-card text-[#8F918F]">Keep reading through this chapter to unlock revision notes.</div>`);

  panelHost.innerHTML = `
    <div class="flex flex-wrap items-center justify-between gap-2 px-4 py-2.5 bg-[#FFFDFB] border-b border-[#EFEAE1]">
      <div class="flex items-center gap-2 min-w-0">
        <span class="text-xs font-bold text-[#30343B] truncate">${escapeHtml(ch.title)}</span>
        <span class="rounded-full px-2 py-0.5 text-[10px] font-bold shrink-0 ${badgeCls}">${badgeText}</span>
      </div>
      <div class="flex items-center gap-2 shrink-0">
        <span class="text-[11px] font-semibold text-[#8F918F]">${Math.round(ch.progress_pct_end)}%</span>
        <button type="button" onclick="setProgress(${ch.progress_pct_end}, 'pill')" class="spring rounded-full bg-white border border-[#E5E1DB] hover:border-[#30343B] text-[#30343B] px-2.5 py-0.5 text-[10.5px] font-bold">
          Stop here
        </button>
      </div>
    </div>
    <div class="sc-notes-body" style="max-height: 210px;">${notesHtml}</div>
  `;
}

function selectWorkspaceChapterTab(chNum) {
  wsActiveTabChapter = Number(chNum);
  const b = books.find(x => x.id === Number(activeBookId));
  if (b) renderWorkspaceChapterTabs(b, wsActiveTabChapter);
}

function stepWorkspaceChapter(delta) {
  const b = books.find(x => x.id === Number(activeBookId));
  if (!b || !b.chapters.length) return;
  const idx = b.chapters.findIndex(c => Number(c.chapter_num) === Number(wsActiveTabChapter));
  const nextIdx = Math.max(0, Math.min(b.chapters.length - 1, (idx < 0 ? 0 : idx) + delta));
  selectWorkspaceChapterTab(b.chapters[nextIdx].chapter_num);
}

async function setProgress(pct, mode = "slider", extra = {}) {
  if (!activeBookId) return;
  clearGlobalError();
  try {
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
  } catch (err) {
    showGlobalError(`Could not save reading progress: ${err.message}`, () => setProgress(pct, mode, extra));
  }
}

async function saveToc(chNum) {
  clearGlobalError();
  try {
    const val = document.getElementById(`toc_${chNum}`).value;
    await api(`/api/v1/books/${activeBookId}/toc`, {
      method: "PATCH",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({chapter_num: chNum, new_pct_end: Number(val)})
    });
    await loadBooks(activeBookId);
  } catch (err) {
    showGlobalError(`Could not update chapter boundary: ${err.message}`, () => saveToc(chNum));
  }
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
    const body = (!fullQuoteMode && safeText.length > 220) ? safeText.slice(0, 220) + "..." : safeText;
    const isCode = body.includes("```");
    const bodyHtml = isCode ? `<pre class="code-block">${body.replace(/```python\\n?|```/g, "")}</pre>` : `<p class="mt-1.5 text-xs leading-5 text-[#4B4F55]">${body}</p>`;
    const label = c.chapter_title ? `${c.chapter_title}` : `Chapter ${c.chapter_num}`;
    const pNum = c.page_num ? Number(c.page_num) : 0;
    const jumpLabel = pNum ? `p. ${pNum}` : `Ch. ${c.chapter_num}`;
    return `
      <div class="rounded-2xl bg-[#F8FAF8] border border-[#DCEEE1] p-4">
        <div class="flex items-center justify-between gap-2">
          <div class="text-[11px] font-bold text-[#398254]">${label}</div>
          <button type="button" onclick="jumpToReference(${pNum}, ${Number(c.chunk_id || 0)}, ${Number(c.chapter_num || 1)})" title="Jump to ${jumpLabel} in reader" class="spring inline-flex items-center gap-1 rounded-full bg-white border border-[#CDE8D4] px-2.5 py-0.5 text-[11px] font-bold text-[#2F7A4A]">
            <iconify-icon icon="lucide:book-open"></iconify-icon> ${jumpLabel}
          </button>
        </div>
        ${bodyHtml}
      </div>`;
  }).join("");
}

let lastRecapVariations = null;
let lastRecapVariationLinks = null;
let lastRevisionNotes = [];
let revNotesExpanded = false;
let lastAnswerLinks = [];
let activeRecapStyle = "takeaways";

function renderRevisionNotesDrawer() {
  const btn = document.getElementById("toggleRevisionNotesBtn");
  const drawer = document.getElementById("revisionNotesDrawer");
  const totalCount = lastRevisionNotes.reduce((acc, ch) => acc + ((ch.notes || []).length), 0);
  if (!totalCount) {
    btn.classList.add("hidden");
    drawer.classList.add("hidden");
    return;
  }
  btn.classList.remove("hidden");
  document.getElementById("revNoteCount").textContent = String(totalCount);
  if (!revNotesExpanded) {
    drawer.classList.add("hidden");
    return;
  }
  drawer.classList.remove("hidden");
  drawer.innerHTML = lastRevisionNotes.map((ch, idx) => {
    const notes = ch.notes || [];
    if (!notes.length) return "";
    const itemsHtml = notes.map(n => {
      const pNum = Number(n.page_num || 0);
      const cid = Number(n.chunk_id || 0);
      const jumpLbl = pNum ? `p. ${pNum}` : `Ch. ${ch.chapter_num}`;
      const apis = (n.apis || []).map(a => `<span class="rounded-full bg-[#F3EEE7] text-[#30343B] px-2 py-0.5 text-[10px] font-semibold">${escapeHtml(a)}</span>`).join(" ");
      return `
        <div class="sc-note-card">
          <div class="flex items-start justify-between gap-2">
            <div class="font-bold text-[#30343B]">${escapeHtml(n.topic)}</div>
            <button type="button" onclick="jumpToReference(${pNum}, ${cid}, ${ch.chapter_num})" class="spring inline-flex items-center gap-1 rounded-full bg-[#FEF4EC] hover:bg-[#E57D5B] text-[#C65A38] hover:text-white border border-[#F5D6C3] px-2 py-0.5 text-[10.5px] font-bold shrink-0">
              <iconify-icon icon="lucide:corner-up-right"></iconify-icon><span>${jumpLbl}</span>
            </button>
          </div>
          <p class="mt-1 mb-0 text-[11.5px] leading-5 text-[#5A5E65]">${escapeHtml(n.summary)}</p>
          ${apis ? `<div class="mt-1.5 flex flex-wrap gap-1">${apis}</div>` : ""}
        </div>`;
    }).join("");
    return `
      <details class="sc-ch-item" ${idx === lastRevisionNotes.length - 1 ? "open" : ""}>
        <summary>
          <div class="flex items-center gap-2 min-w-0">
            <iconify-icon icon="lucide:chevron-right" class="sc-chevron shrink-0"></iconify-icon>
            <span class="truncate">${escapeHtml(ch.title)}</span>
            <span class="rounded-full bg-[#E7F5EB] text-[#2F7A4A] px-2 py-0.5 text-[10px] font-bold shrink-0">${notes.length} notes</span>
          </div>
        </summary>
        <div>${itemsHtml}</div>
      </details>`;
  }).join("");
}

function escapeHtml(str) {
  return String(str || "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
}

function renderAnswerBoxContent(elId, text, links, dark = false) {
  const el = document.getElementById(elId);
  if (!el) return;
  const lines = String(text || "").split("\\n");
  let bulletIdx = 0;
  const btnCls = dark
    ? "spring inline-flex items-center gap-1 rounded-full bg-[#41464E] hover:bg-[#E57D5B] text-[#FFAB88] hover:text-white px-2 py-0.5 text-[10px] font-bold shrink-0 border-0"
    : "spring inline-flex items-center gap-1 rounded-full bg-[#FEF4EC] hover:bg-[#E57D5B] text-[#C65A38] hover:text-white border border-[#F5D6C3] px-2.5 py-0.5 text-[11px] font-bold shrink-0";

  el.innerHTML = lines.map(line => {
    const trimmed = line.trim();
    if (!trimmed) return "";
    if (trimmed.startsWith("- ")) {
      const ref = (links && links[bulletIdx]) || (lastCitations && lastCitations[bulletIdx]) || (lastCitations && lastCitations[0]) || null;
      bulletIdx += 1;
      let btnHtml = "";
      if (ref) {
        const pNum = Number(ref.page_num || 0);
        const cid = Number(ref.chunk_id || 0);
        const ch = Number(ref.chapter_num || 1);
        const lbl = pNum ? `p. ${pNum}` : `Ch. ${ch}`;
        btnHtml = `<button type="button" onclick="jumpToReference(${pNum}, ${cid}, ${ch})" title="Jump to ${lbl} in reader" class="${btnCls}"><iconify-icon icon="lucide:corner-up-right"></iconify-icon><span>${lbl}</span></button>`;
      }
      return `<div class="flex items-start justify-between gap-2.5 py-1"><span>${escapeHtml(trimmed)}</span>${btnHtml}</div>`;
    }
    return `<div class="font-semibold mb-1">${escapeHtml(trimmed)}</div>`;
  }).join("");
}

async function jumpToReference(pageNum, chunkId, chapterNum) {
  ["viewWorkspace", "viewRead"].forEach(id => document.getElementById(id).classList.add("hidden"));
  document.getElementById("viewRead").classList.remove("hidden");
  document.getElementById("navWorkspace").classList.remove("is-active");
  document.getElementById("navRead").classList.add("is-active");

  await loadReaderView(false);
  const b = books.find(x => x.id === Number(activeBookId));
  const hasPdf = b && b.format === "pdf" && b.has_file;
  if (hasPdf && pageNum > 0) {
    setReaderMode("pdf", true);
    await initPdfViewer(activeBookId, pageNum);
    goToPdfPage(pageNum, true);
    return;
  }
  setReaderMode("text", hasPdf);
  if (chapterNum && document.getElementById("readerChapterFilter")) {
    const chFilter = document.getElementById("readerChapterFilter");
    if (chFilter.value !== "all" && Number(chFilter.value) !== Number(chapterNum)) {
      chFilter.value = String(chapterNum);
      renderReaderChunks(chapterNum);
    }
  }
  if (chunkId) {
    setTimeout(() => {
      const target = document.getElementById(`reader-chunk-${chunkId}`);
      if (target) target.scrollIntoView({behavior: "smooth", block: "center"});
    }, 60);
  }
}

function renderRecapStyleBar() {
  const bar = document.getElementById("recapStyleBar");
  if (!lastRecapVariations) {
    bar.classList.add("hidden");
    return;
  }
  bar.classList.remove("hidden");
  bar.querySelectorAll(".recap-style-btn").forEach(btn => {
    const active = btn.dataset.style === activeRecapStyle;
    btn.className = active
      ? "recap-style-btn spring rounded-full bg-[#30343B] text-white px-3 py-1 font-semibold"
      : "recap-style-btn spring rounded-full bg-[#F3EEE7] text-[#30343B] px-3 py-1 font-semibold";
  });
}

document.querySelectorAll(".recap-style-btn").forEach(btn => {
  btn.onclick = () => {
    if (!lastRecapVariations) return;
    activeRecapStyle = btn.dataset.style;
    const text = lastRecapVariations[activeRecapStyle] || lastRecapVariations.takeaways;
    const links = (lastRecapVariationLinks && lastRecapVariationLinks[activeRecapStyle]) || lastAnswerLinks;
    renderAnswerBoxContent("answerBox", text, links, false);
    renderAnswerBoxContent("readAnswerBox", text, links, true);
    renderRecapStyleBar();
  };
});

async function runQuery(text) {
  if (!activeBookId || !text.trim()) return;
  lastAttemptedQuery = text;
  const askBtn = document.getElementById("askBtn");
  const readAskBtn = document.getElementById("readAskBtn");
  const catchBtn = document.getElementById("catchupBtn");
  const readCatchBtn = document.getElementById("readCatchupBtn");
  const arrowHtml = `<iconify-icon icon="lucide:arrow-up"></iconify-icon>`;
  const spinHtml = `<span class="sc-spinner sc-spinner-dark" style="width:14px;height:14px;"></span>`;
  if (askBtn) { askBtn.disabled = true; askBtn.innerHTML = spinHtml; }
  if (readAskBtn) { readAskBtn.disabled = true; readAskBtn.innerHTML = spinHtml; }
  if (catchBtn) catchBtn.disabled = true;
  if (readCatchBtn) readCatchBtn.disabled = true;

  document.getElementById("answerSection").classList.remove("hidden");
  document.getElementById("answerHeading").textContent = "Searching unlocked chapters...";
  document.getElementById("statusDot").className = "w-2.5 h-2.5 rounded-full bg-[#E57D5B]";
  document.getElementById("recapStyleBar").classList.add("hidden");
  document.getElementById("toggleRevisionNotesBtn").classList.add("hidden");
  document.getElementById("revisionNotesDrawer").classList.add("hidden");
  document.getElementById("evidenceDrawer").classList.add("hidden");
  document.getElementById("answerBox").innerHTML = `<div class="sc-alert-loading flex items-center gap-2.5"><span class="sc-spinner"></span><span>Reading only the chapters up to your bookmark...</span></div>`;
  document.getElementById("readAnswerBox").innerHTML = `<div class="flex items-center gap-2 text-[#CBD5E1]"><span class="sc-spinner sc-spinner-dark" style="width:14px;height:14px;"></span><span>Searching unlocked chapters...</span></div>`;

  try {
    const data = await api(`/api/v1/books/${activeBookId}/query`, {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({query: text, recap_style: activeRecapStyle})
    });
    lastQueryId = data.query_id;
    lastCitations = data.citations || [];
    lastAnswerLinks = data.answer_links || [];
    lastRecapVariations = data.recap_variations || null;
    lastRecapVariationLinks = data.recap_variation_links || null;
    lastRevisionNotes = data.revision_notes || [];
    revNotesExpanded = false;
    quotesExpanded = false;
    fullQuoteMode = false;

    const refused = data.insufficient_within_boundary;
    document.getElementById("answerHeading").textContent = refused ? "Not covered up to your bookmark" : `Answer up to Ch. ${data.current_chapter} (${Math.round(data.current_pct)}%)`;
    document.getElementById("statusDot").className = `w-2.5 h-2.5 rounded-full ${refused ? "bg-[#E57D5B]" : "bg-[#54B676]"}`;
    renderAnswerBoxContent("answerBox", data.answer_text, refused ? [] : lastAnswerLinks, false);
    document.getElementById("citeCount").textContent = String(lastCitations.length);
    document.getElementById("safeFooterNote").innerHTML = `<iconify-icon icon="lucide:shield-check"></iconify-icon> ${refused ? "Kept upcoming chapters hidden" : "Only used chapters you've read"}`;

    renderAnswerBoxContent("readAnswerBox", data.answer_text, refused ? [] : lastAnswerLinks, true);
    document.getElementById("readBoundaryBadge").innerHTML = `<iconify-icon icon="lucide:shield-check"></iconify-icon> <span>${refused ? "Upcoming chapters stayed hidden" : "Spoiler-free up to " + Math.round(data.current_pct) + "%"}</span>`;
    renderRecapStyleBar();
    renderRevisionNotesDrawer();
    renderQuotes();
  } catch (err) {
    document.getElementById("answerSection").classList.remove("hidden");
    document.getElementById("answerHeading").textContent = "Could not fetch answer";
    document.getElementById("statusDot").className = "w-2.5 h-2.5 rounded-full bg-[#C24141]";
    document.getElementById("answerBox").innerHTML = `
      <div role="alert" class="sc-alert-error flex flex-wrap items-center justify-between gap-2">
        <span>${escapeHtml(err.message)}</span>
        <button type="button" onclick="runQuery(lastAttemptedQuery)" class="spring rounded-full bg-[#9F2D2D] text-white px-3 py-1 text-[11px] font-bold border-0">Retry</button>
      </div>`;
    document.getElementById("readAnswerBox").innerHTML = `<div role="alert" class="text-[#FCA5A5]">Error: ${escapeHtml(err.message)}</div>`;
  } finally {
    if (askBtn) { askBtn.disabled = false; askBtn.innerHTML = arrowHtml; }
    if (readAskBtn) { readAskBtn.disabled = false; readAskBtn.innerHTML = arrowHtml; }
    if (catchBtn) catchBtn.disabled = false;
    if (readCatchBtn) readCatchBtn.disabled = false;
  }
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

function showPdfSavedToast(msg) {
  const el = document.getElementById("pdfSavedToast");
  if (!el) return;
  el.textContent = msg;
  el.classList.remove("hidden");
  clearTimeout(el._hideTimer);
  el._hideTimer = setTimeout(() => el.classList.add("hidden"), 2600);
}

function syncPdfButtonState(currentPage) {
  const p = Number(currentPage || document.getElementById("pdfPageInput").value || 1);
  const pill = document.getElementById("pdfBtnPageNum");
  const btn = document.getElementById("savePdfPageBtn");
  const fBtn = document.getElementById("focusBookmarkBtn");
  if (pill) pill.textContent = `(p. ${p})`;
  if (fBtn && readerMode === "pdf") fBtn.textContent = `Bookmark p. ${p}`;
  if (btn) {
    const isAlreadySaved = Number(p) === Number(savedPageNum);
    btn.style.background = isAlreadySaved ? "#2F7A4A" : "#30343B";
  }
  if (readerMode === "pdf") syncChapterTabFromPdfPage(p);
}

function updatePdfBookmarkHighlight() {
  document.querySelectorAll(".pdf-page-slot").forEach(slot => {
    const p = Number(slot.dataset.page);
    const badge = slot.querySelector(".pdf-slot-badge");
    const isSaved = p === Number(savedPageNum);
    slot.style.outline = isSaved ? "3px solid #E57D5B" : "none";
    if (badge) {
      badge.textContent = isSaved ? `Page ${p} · Bookmarked ✓` : `Bookmark p. ${p}`;
      badge.style.background = isSaved ? "#E57D5B" : "rgba(48,52,59,.78)";
    }
  });
  syncPdfButtonState();
}

async function renderPdfPageSlot(slot) {
  if (!pdfDoc || slot.dataset.rendered === "1") return;
  const pageNum = Number(slot.dataset.page);
  slot.dataset.rendered = "1";
  try {
    const page = await pdfDoc.getPage(pageNum);
    const box = document.getElementById("pdfScrollBox");
    const targetWidth = Math.max(320, Math.min(820, (box ? box.clientWidth - 40 : 720)));
    const baseVp = page.getViewport({scale: 1});
    const scale = targetWidth / baseVp.width;
    const viewport = page.getViewport({scale});
    const dpr = Math.min(window.devicePixelRatio || 1, 2);

    const canvas = document.createElement("canvas");
    canvas.width = Math.floor(viewport.width * dpr);
    canvas.height = Math.floor(viewport.height * dpr);
    canvas.style.width = `${Math.floor(viewport.width)}px`;
    canvas.style.height = `${Math.floor(viewport.height)}px`;
    canvas.style.display = "block";
    canvas.style.borderRadius = "10px";

    slot.style.width = `${Math.floor(viewport.width)}px`;
    slot.style.height = `${Math.floor(viewport.height)}px`;
    slot.querySelector(".pdf-loading-label")?.remove();
    slot.prepend(canvas);

    const ctx = canvas.getContext("2d");
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    await page.render({canvasContext: ctx, viewport}).promise;
  } catch (err) {
    slot.dataset.rendered = "0";
  }
}

async function initPdfViewer(bookId, startPage) {
  const scrollBox = document.getElementById("pdfScrollBox");
  const frame = document.getElementById("pdfFrame");
  const host = document.getElementById("pdfPagesHost");

  if (typeof pdfjsLib === "undefined") {
    scrollBox.classList.add("hidden");
    frame.classList.remove("hidden");
    const key = `${bookId}:${startPage}`;
    if (loadedFrameKey !== key) loadPdfFrame(startPage);
    return;
  }

  scrollBox.classList.remove("hidden");
  frame.classList.add("hidden");

  if (loadedPdfBookId === bookId && pdfDoc) {
    updatePdfBookmarkHighlight();
    return;
  }

  if (pdfRenderObserver) pdfRenderObserver.disconnect();
  if (pdfTrackerObserver) pdfTrackerObserver.disconnect();
  pdfDoc = null;
  loadedPdfBookId = bookId;
  host.innerHTML = `<div class="text-xs text-[#6B6E72] py-12 font-semibold">Loading PDF pages...</div>`;

  try {
    pdfjsLib.GlobalWorkerOptions.workerSrc = "https://cdnjs.cloudflare.com/ajax/libs/pdf.js/3.11.174/pdf.worker.min.js";
    pdfDoc = await pdfjsLib.getDocument(`/api/v1/books/${bookId}/file`).promise;
    readerTotalPages = pdfDoc.numPages;
    document.getElementById("pdfPageInput").max = Math.max(readerTotalPages, 1);
    document.getElementById("pdfTotalPagesLabel").textContent = `/ ${Math.max(readerTotalPages, 1)}`;

    const firstPage = await pdfDoc.getPage(1);
    const vp1 = firstPage.getViewport({scale: 1});
    const estW = Math.max(320, Math.min(820, (scrollBox.clientWidth || 720) - 40));
    const estH = Math.round(estW * (vp1.height / vp1.width));

    host.innerHTML = "";
    const frag = document.createDocumentFragment();
    for (let p = 1; p <= pdfDoc.numPages; p++) {
      const slot = document.createElement("div");
      slot.id = `pdf-slot-${p}`;
      slot.className = "pdf-page-slot relative bg-white rounded-xl shadow-sm flex items-center justify-center";
      slot.dataset.page = String(p);
      slot.style.width = `${estW}px`;
      slot.style.height = `${estH}px`;
      slot.innerHTML = `<span class="pdf-loading-label text-xs text-[#9B9993]">Page ${p}</span>`
        + `<button type="button" onclick="bookmarkPdfPage(${p})" class="pdf-slot-badge spring" style="position:absolute; top:10px; right:10px; border:0; border-radius:999px; padding:4px 10px; font-size:10.5px; font-weight:700; color:#fff; background:rgba(48,52,59,.78);">Bookmark p. ${p}</button>`;
      frag.appendChild(slot);
    }
    host.appendChild(frag);
    updatePdfBookmarkHighlight();

    pdfRenderObserver = new IntersectionObserver(entries => {
      entries.forEach(entry => {
        if (entry.isIntersecting) renderPdfPageSlot(entry.target);
      });
    }, {root: scrollBox, rootMargin: "700px 0px"});

    pdfTrackerObserver = new IntersectionObserver(entries => {
      if (Date.now() < pdfScrollLockUntil) return;
      let best = null;
      entries.forEach(entry => {
        if (entry.isIntersecting && (!best || entry.intersectionRatio > best.intersectionRatio)) {
          best = entry;
        }
      });
      if (best) {
        document.getElementById("pdfPageInput").value = best.target.dataset.page;
        syncPdfButtonState(best.target.dataset.page);
      }
    }, {root: scrollBox, threshold: [0.25, 0.5, 0.75]});

    host.querySelectorAll(".pdf-page-slot").forEach(slot => {
      pdfRenderObserver.observe(slot);
      pdfTrackerObserver.observe(slot);
    });
    goToPdfPage(startPage, false);
  } catch (err) {
    scrollBox.classList.add("hidden");
    frame.classList.remove("hidden");
    loadPdfFrame(startPage);
  }
}

function goToPdfPage(page, smooth = true) {
  const maxP = Math.max(readerTotalPages, 1);
  const clamped = Math.max(1, Math.min(maxP, Number(page) || 1));
  document.getElementById("pdfPageInput").value = clamped;
  syncPdfButtonState(clamped);
  if (pdfDoc && !document.getElementById("pdfScrollBox").classList.contains("hidden")) {
    const slot = document.getElementById(`pdf-slot-${clamped}`);
    if (slot) {
      pdfScrollLockUntil = Date.now() + 750;
      slot.scrollIntoView({behavior: smooth ? "smooth" : "auto", block: "start"});
      renderPdfPageSlot(slot);
    }
    return;
  }
  loadPdfFrame(clamped);
}

function loadPdfFrame(page) {
  const frame = document.getElementById("pdfFrame");
  loadedFrameKey = `${activeBookId}:${page}`;
  frame.src = `/api/v1/books/${activeBookId}/file?v=${Date.now()}#page=${page}`;
}

function jumpToSavedPosition() {
  if (readerMode === "pdf") {
    goToPdfPage(savedPageNum, true);
    return;
  }
  if (savedBookmarkId) {
    const target = document.getElementById(`reader-chunk-${savedBookmarkId}`);
    if (target) target.scrollIntoView({behavior: "smooth", block: "center"});
  }
}

function renderReaderChunks(filterCh = "current") {
  const chMap = {};
  readerChaptersCache.forEach(c => { chMap[c.chapter_num] = c.title; });
  const container = document.getElementById("readerContent");
  let list = readerChunksCache;
  if (filterCh !== "all") {
    const chNum = Number(filterCh);
    list = readerChunksCache.filter(c => Number(c.chapter_num) === chNum);
  } else if (readerChunksCache.length > 250) {
    list = readerChunksCache.slice(0, 250);
  }

  const byChapter = [];
  const chIndex = {};
  list.forEach(c => {
    const chN = Number(c.chapter_num);
    if (!(chN in chIndex)) {
      chIndex[chN] = byChapter.length;
      byChapter.push({chNum: chN, title: chMap[chN] || `Chapter ${chN}`, chunks: []});
    }
    byChapter[chIndex[chN]].chunks.push(c);
  });

  const parts = byChapter.map((grp, idx) => {
    const hasSaved = grp.chunks.some(c => Number(c.id) === Number(savedBookmarkId));
    const openAttr = (filterCh !== "all" || hasSaved || idx === 0) ? "open" : "";
    const cardsHtml = grp.chunks.map(c => {
      const isSaved = Number(c.id) === Number(savedBookmarkId);
      const safe = c.text.replace(/</g, "&lt;");
      const bodyHtml = c.has_code
        ? `<pre class="code-block">${safe.replace(/```python\\n?|```/g, "")}</pre>`
        : `<p class="text-sm leading-6 text-[#30343B]">${safe}</p>`;
      const pageBadge = c.page_num ? `Page ${c.page_num}` : `${Math.round(c.progress_pct_end)}%`;
      return `
        <article id="reader-chunk-${c.id}" class="rounded-2xl p-4 transition-all ${isSaved ? "bg-[#FEF9F3] border-2 border-[#E57D5B]" : "bg-white border border-[#EEEAE4]"}">
          <div class="flex flex-wrap items-center justify-between gap-2 mb-2">
            <div class="flex items-center gap-2 text-[11px]">
              <span class="font-bold text-[#88877F]">${pageBadge}</span>
              ${isSaved ? '<span class="rounded-full bg-[#E57D5B] text-white px-2.5 py-0.5 font-bold">Bookmarked here</span>' : ""}
            </div>
            <button onclick="stopHereChunk(${c.id})" class="spring rounded-full ${isSaved ? "bg-[#30343B] text-white" : "bg-[#FAF8F5] border border-[#E5E1DB] text-[#30343B]"} px-3 py-1 text-[11px] font-semibold">
              ${isSaved ? "Saved" : "Bookmark here"}
            </button>
          </div>
          ${bodyHtml}
        </article>
      `;
    }).join("");
    return `
      <details class="sc-ch-item ${hasSaved ? "is-current" : ""}" ${openAttr}>
        <summary>
          <div class="flex items-center gap-2 min-w-0">
            <iconify-icon icon="lucide:chevron-right" class="sc-chevron shrink-0"></iconify-icon>
            <span class="truncate">${escapeHtml(grp.title)}</span>
          </div>
          <span class="rounded-full bg-[#F3EEE7] text-[#6B6E72] px-2.5 py-0.5 text-[10.5px] font-semibold shrink-0">${grp.chunks.length} passages</span>
        </summary>
        <div class="p-3 space-y-3 bg-[#FCFBF9] border-t border-[#F0EAE1]">${cardsHtml}</div>
      </details>
    `;
  });
  container.innerHTML = parts.join("") || '<p class="text-xs text-[#88877F]">No passages in this chapter.</p>';
}

function getChapterStartPage(chNum) {
  const chChunks = readerChunksCache.filter(c => Number(c.chapter_num) === Number(chNum));
  const withPage = chChunks.find(c => Number(c.page_num || 0) > 0);
  if (withPage) return Number(withPage.page_num);
  const ch = readerChaptersCache.find(c => Number(c.chapter_num) === Number(chNum));
  if (ch && readerTotalPages > 0) {
    return Math.max(1, Math.min(readerTotalPages, Math.round((Number(ch.progress_pct_start || 0) / 100) * readerTotalPages) || 1));
  }
  return 1;
}

function updateChapterTabSelection(tabKey, scrollTab = true) {
  activeReaderChapterKey = String(tabKey);
  const host = document.getElementById("readerChapterTabs");
  if (!host) return;
  let activeTitle = `Ch. ${tabKey}`;
  host.querySelectorAll(".sc-ch-tab").forEach(btn => {
    const isSel = btn.dataset.ch === activeReaderChapterKey;
    btn.setAttribute("aria-selected", isSel ? "true" : "false");
    btn.tabIndex = isSel ? 0 : -1;
    if (isSel) {
      activeTitle = btn.dataset.label || btn.textContent;
      if (scrollTab) btn.scrollIntoView({behavior: "smooth", inline: "center", block: "nearest"});
    }
  });
  const fLbl = document.getElementById("focusChapterLabel");
  if (fLbl) fLbl.textContent = activeTitle;
}

function syncChapterTabFromPdfPage(pageNum) {
  if (!readerChaptersCache.length) return;
  const p = Number(pageNum || 1);
  let matchedCh = null;
  for (let i = 0; i < readerChunksCache.length; i++) {
    const c = readerChunksCache[i];
    if (c.page_num && Number(c.page_num) <= p) matchedCh = Number(c.chapter_num);
    else if (c.page_num && Number(c.page_num) > p) break;
  }
  if (!matchedCh && readerTotalPages > 0) {
    const pct = (p / readerTotalPages) * 100;
    const chObj = [...readerChaptersCache].reverse().find(c => Number(c.progress_pct_start) <= pct);
    matchedCh = chObj ? Number(chObj.chapter_num) : Number(readerChaptersCache[0].chapter_num);
  }
  if (matchedCh && String(matchedCh) !== activeReaderChapterKey) {
    updateChapterTabSelection(String(matchedCh), false);
  }
}

function renderReaderChapterTabs(selectedKey) {
  const host = document.getElementById("readerChapterTabs");
  if (!host) return;
  const items = [];
  if (readerMode === "text" && readerChunksCache.length <= 250) {
    items.push({key: "all", label: "All Chapters", title: "All Chapters", locked: false});
  }
  readerChaptersCache.forEach(c => {
    items.push({
      key: String(c.chapter_num),
      label: shortChapterLabel(c),
      title: c.title,
      locked: Boolean(c.locked)
    });
  });
  activeReaderChapterKey = String(selectedKey || (items[0] ? items[0].key : "1"));
  host.innerHTML = items.map(it => {
    const sel = it.key === activeReaderChapterKey;
    return `<button type="button" role="tab" aria-selected="${sel ? "true" : "false"}" tabindex="${sel ? "0" : "-1"}" data-ch="${escapeHtml(it.key)}" data-label="${escapeHtml(it.label)}" title="${escapeHtml(it.title)}" onclick="selectReaderChapterTab('${escapeHtml(it.key)}')" class="sc-ch-tab ${it.locked ? "is-locked" : ""}">${escapeHtml(it.label)}</button>`;
  }).join("");
  updateChapterTabSelection(activeReaderChapterKey, false);
}

function selectReaderChapterTab(tabKey) {
  const key = String(tabKey);
  updateChapterTabSelection(key, true);
  if (readerMode === "pdf") {
    if (key === "all") return;
    const page = getChapterStartPage(Number(key));
    goToPdfPage(page, true);
    return;
  }
  const chFilter = document.getElementById("readerChapterFilter");
  if (chFilter) chFilter.value = key;
  renderReaderChunks(key);
  const rc = document.getElementById("readerContent");
  if (rc) rc.scrollTop = 0;
}

function stepReaderChapter(delta) {
  const tabs = Array.from(document.querySelectorAll("#readerChapterTabs .sc-ch-tab"));
  if (!tabs.length) return;
  const idx = tabs.findIndex(t => t.dataset.ch === activeReaderChapterKey);
  const nextIdx = Math.max(0, Math.min(tabs.length - 1, (idx < 0 ? 0 : idx) + delta));
  selectReaderChapterTab(tabs[nextIdx].dataset.ch);
}

function setReaderUiState(mode, errMsg = "") {
  document.getElementById("readerLoadingState").classList.toggle("hidden", mode !== "loading");
  document.getElementById("readerErrorState").classList.toggle("hidden", mode !== "error");
  document.getElementById("readerBodyWrap").classList.toggle("hidden", mode !== "ready");
  if (mode === "error" && errMsg) {
    document.getElementById("readerErrorText").textContent = errMsg;
  }
}

async function loadReaderView(autoJump = false) {
  if (!activeBookId) return;
  setReaderUiState("loading");
  try {
    const data = await api(`/api/v1/books/${activeBookId}/read`);
    const b = data.book;
    const prog = data.progress;
    savedBookmarkId = prog.last_chunk_id;
    savedPageNum = Number(prog.last_page_num || 1);
    readerTotalPages = Number(b.total_pages || 0);
    readerChunksCache = data.chunks || [];
    readerChaptersCache = data.chapters || [];
    const pct = Math.round(prog.current_pct || 0);

    document.getElementById("readerBookTitle").textContent = b.title;
    document.getElementById("focusBookLabel").textContent = b.title;
    document.getElementById("readerCategoryBadge").textContent = b.category || "General";
    document.getElementById("readerLockPct").textContent = `${pct}%`;
    const pageText = readerTotalPages ? ` · Page ${savedPageNum} of ${readerTotalPages}` : "";
    document.getElementById("resumeStatusBadge").textContent = `Saved bookmark: Ch. ${prog.current_chapter}${pageText} (${pct}%)`;

    setReaderUiState("ready");

    const hasPdf = b.format === "pdf" && b.has_file;
    if (autoJump) setReaderMode(hasPdf ? "pdf" : "text", hasPdf);
    else setReaderMode(readerMode === "pdf" && hasPdf ? "pdf" : "text", hasPdf);

    if (hasPdf) {
      document.getElementById("pdfPageInput").max = Math.max(readerTotalPages, 1);
      document.getElementById("pdfTotalPagesLabel").textContent = `/ ${Math.max(readerTotalPages, 1)}`;
      if (autoJump || loadedPdfBookId !== activeBookId) {
        document.getElementById("pdfPageInput").value = savedPageNum;
        await initPdfViewer(activeBookId, savedPageNum);
        if (autoJump) goToPdfPage(savedPageNum, false);
      } else {
        updatePdfBookmarkHighlight();
      }
    }

    const chFilter = document.getElementById("readerChapterFilter");
    chFilter.innerHTML = "";
    readerChaptersCache.forEach(c => {
      const opt = document.createElement("option");
      opt.value = c.chapter_num;
      opt.textContent = `${c.chapter_num}. ${c.title}`;
      if (Number(c.chapter_num) === Number(prog.current_chapter)) opt.selected = true;
      chFilter.appendChild(opt);
    });
    let initialTabKey = String(prog.current_chapter || 1);
    if (readerChunksCache.length <= 250) {
      const allOpt = document.createElement("option");
      allOpt.value = "all";
      allOpt.textContent = "All chapters";
      chFilter.appendChild(allOpt);
      chFilter.value = "all";
      renderReaderChunks("all");
      if (readerMode === "text") initialTabKey = "all";
    } else {
      renderReaderChunks(prog.current_chapter);
    }
    renderReaderChapterTabs(initialTabKey);
    if (autoJump && readerMode === "text") setTimeout(jumpToSavedPosition, 60);
  } catch (err) {
    setReaderUiState("error", err.message);
  }
}

async function stopHereChunk(cid) {
  await setProgress(null, "reader_stop", {chunk_id: cid});
}

async function uploadSelectedFile(file, source = "panel") {
  const isEmpty = source === "empty";
  const statusEl = document.getElementById(isEmpty ? "emptyUploadStatus" : "uploadStatus");
  if (!file) {
    statusEl.innerHTML = `<div role="alert" class="sc-alert-error">Choose a DRM-free .pdf, .epub, .md, or .txt file first.</div>`;
    return;
  }
  const nameEl = document.getElementById(isEmpty ? "emptySelectedFileName" : "selectedFileName");
  const catSel = document.getElementById(isEmpty ? "emptyUploadCategorySelect" : "uploadCategorySelect");
  const customInp = document.getElementById(isEmpty ? "emptyUploadCustomCategoryInput" : "uploadCustomCategoryInput");
  const panelBtn = document.getElementById("uploadBtn");
  const emptyBtn = document.getElementById("emptyUploadBtn");

  if (nameEl) nameEl.textContent = file.name;
  statusEl.innerHTML = `<div class="sc-alert-loading flex items-center gap-2.5"><span class="sc-spinner"></span><span>Uploading &amp; indexing "${escapeHtml(file.name)}"...</span></div>`;
  if (panelBtn) panelBtn.disabled = true;
  if (emptyBtn) emptyBtn.disabled = true;

  const selCat = catSel ? catSel.value : "auto";
  const customCat = customInp ? customInp.value.trim() : "";
  const chosenCategory = selCat === "__custom__" ? (customCat || "General") : selCat;
  try {
    const res = await api("/api/v1/books/raw", {
      method: "POST",
      headers: {
        "X-Filename": encodeURIComponent(file.name),
        "X-Book-Category": encodeURIComponent(chosenCategory),
        "Content-Type": "application/octet-stream"
      },
      body: file
    });
    statusEl.innerHTML = `<div class="rounded-xl bg-[#E7F5EB] border border-[#BCE2C6] px-3 py-2 text-xs text-[#2F7A4A] font-semibold">Added "${escapeHtml(res.title)}" (${escapeHtml(res.category || "General")}). Opening reader...</div>`;
    localStorage.setItem("activeBookId", String(res.book_id));
    lastReadBookId = Number(res.book_id);
    await loadBooks(res.book_id);
    switchView("viewRead");
  } catch (err) {
    statusEl.innerHTML = `<div role="alert" class="sc-alert-error">${escapeHtml(err.message)}</div>`;
  } finally {
    if (panelBtn) panelBtn.disabled = false;
    if (emptyBtn) emptyBtn.disabled = false;
  }
}

function setAuthTab(mode) {
  authMode = mode;
  const isReg = mode === "register";
  document.getElementById("authDisplayNameWrap").classList.toggle("hidden", !isReg);
  document.getElementById("authModalTitle").textContent = isReg ? "Create your PageLock account" : "Sign in to PageLock";
  document.getElementById("authSubmitBtn").textContent = isReg ? "Create account & Start reading" : "Sign in & Resume reading";
  document.getElementById("authTabLogin").className = !isReg
    ? "spring rounded-full bg-white text-[#30343B] px-3.5 py-1.5 font-bold border-0"
    : "spring rounded-full bg-transparent text-[#6B6E72] px-3.5 py-1.5 font-bold border-0";
  document.getElementById("authTabRegister").className = isReg
    ? "spring rounded-full bg-white text-[#30343B] px-3.5 py-1.5 font-bold border-0"
    : "spring rounded-full bg-transparent text-[#6B6E72] px-3.5 py-1.5 font-bold border-0";
  document.getElementById("authErrorBox").classList.add("hidden");
}

function openAuthModal(mode = "login") {
  setAuthTab(mode);
  document.getElementById("authModal").classList.remove("hidden");
  document.getElementById("authUsernameInput").focus();
}

function closeAuthModal() {
  document.getElementById("authModal").classList.add("hidden");
}

async function submitAuth() {
  const btn = document.getElementById("authSubmitBtn");
  const errBox = document.getElementById("authErrorBox");
  const username = document.getElementById("authUsernameInput").value.trim();
  const displayName = document.getElementById("authDisplayNameInput").value.trim();
  const password = document.getElementById("authPasswordInput").value;
  errBox.classList.add("hidden");
  btn.disabled = true;
  try {
    const endpoint = authMode === "register" ? "/api/v1/auth/register" : "/api/v1/auth/login";
    const body = authMode === "register" ? {username, password, display_name: displayName} : {username, password};
    const res = await api(endpoint, {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify(body)
    });
    currentUser = res.user;
    lastReadBookId = res.last_read_book ? Number(res.last_read_book.id) : null;
    renderAuthState();
    closeAuthModal();
    await loadBooks(lastReadBookId);
    if (res.last_read_book && res.last_read_book.id) {
      const lb = res.last_read_book;
      const pageTxt = lb.total_pages ? ` · Page ${lb.last_page_num}` : "";
      document.getElementById("readerResumeBannerText").textContent =
        `Welcome back, ${currentUser.display_name || currentUser.username}! Resumed "${lb.title}" at Ch. ${lb.current_chapter}${pageTxt} (${Math.round(lb.current_pct)}%).`;
      document.getElementById("readerResumeBanner").classList.remove("hidden");
      await switchView("viewRead");
    }
  } catch (err) {
    errBox.textContent = err.message;
    errBox.classList.remove("hidden");
  } finally {
    btn.disabled = false;
  }
}

document.getElementById("openAuthBtn").onclick = () => openAuthModal("login");
document.getElementById("bannerAuthBtn").onclick = () => openAuthModal("login");
document.getElementById("closeAuthModalBtn").onclick = () => closeAuthModal();
document.getElementById("authModal").onclick = e => { if (e.target.id === "authModal") closeAuthModal(); };
document.getElementById("authTabLogin").onclick = () => setAuthTab("login");
document.getElementById("authTabRegister").onclick = () => setAuthTab("register");
document.getElementById("authSubmitBtn").onclick = () => submitAuth();
document.getElementById("authPasswordInput").addEventListener("keydown", e => { if (e.key === "Enter") submitAuth(); });
document.getElementById("dismissResumeBannerBtn").onclick = () => document.getElementById("readerResumeBanner").classList.add("hidden");

document.getElementById("signOutBtn").onclick = async () => {
  try {
    await api("/api/v1/auth/logout", {method: "POST", headers: {"Content-Type": "application/json"}, body: "{}"});
    currentUser = null;
    lastReadBookId = null;
    activeBookId = null;
    localStorage.removeItem("activeBookId");
    renderAuthState();
    await loadBooks();
    switchView("viewWorkspace");
  } catch (err) {
    showGlobalError(`Sign out failed: ${err.message}`);
  }
};

function bindUploadZone(prefix, source) {
  const fileEl = document.getElementById(prefix ? `${prefix}BookFile` : "bookFile");
  const dzEl = document.getElementById(prefix ? `${prefix}DropZone` : "dropZone");
  const nameEl = document.getElementById(prefix ? `${prefix}SelectedFileName` : "selectedFileName");
  const btnEl = document.getElementById(prefix ? `${prefix}UploadBtn` : "uploadBtn");
  const catSel = document.getElementById(prefix ? `${prefix}UploadCategorySelect` : "uploadCategorySelect");
  const customInp = document.getElementById(prefix ? `${prefix}UploadCustomCategoryInput` : "uploadCustomCategoryInput");
  if (catSel && customInp) {
    catSel.onchange = e => {
      const show = e.target.value === "__custom__";
      customInp.classList.toggle("hidden", !show);
      if (show) customInp.focus();
    };
  }
  if (fileEl && nameEl) {
    fileEl.onchange = e => {
      if (e.target.files.length) nameEl.textContent = e.target.files[0].name;
    };
  }
  if (btnEl && fileEl) {
    btnEl.onclick = () => uploadSelectedFile(fileEl.files[0], source);
  }
  if (dzEl) {
    dzEl.ondragover = e => { e.preventDefault(); dzEl.classList.add("border-[#E57D5B]"); };
    dzEl.ondragleave = () => dzEl.classList.remove("border-[#E57D5B]");
    dzEl.ondrop = e => {
      e.preventDefault();
      dzEl.classList.remove("border-[#E57D5B]");
      if (e.dataTransfer.files.length) uploadSelectedFile(e.dataTransfer.files[0], source);
    };
  }
}

document.getElementById("emptyAuthBtn").onclick = () => openAuthModal("login");
document.getElementById("retryBootstrapBtn").onclick = () => bootstrapApp();
document.getElementById("dismissGlobalErrorBtn").onclick = () => clearGlobalError();
document.getElementById("globalErrorRetryBtn").onclick = () => { if (globalRetryFn) globalRetryFn(); };
document.getElementById("retryReaderBtn").onclick = () => loadReaderView(false);
document.getElementById("backToLibraryBtn").onclick = () => switchView("viewWorkspace");

document.getElementById("activeCategorySelect").onchange = async e => {
  if (!activeBookId) return;
  let newCat = e.target.value;
  if (newCat === "__custom__") {
    const typed = window.prompt("Enter category name (e.g. Finance, Architecture):");
    if (!typed || !typed.trim()) {
      renderActiveBook();
      return;
    }
    newCat = typed.trim();
  }
  try {
    await api(`/api/v1/books/${activeBookId}/category`, {
      method: "PATCH",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({category: newCat})
    });
    await loadBooks(activeBookId);
  } catch (err) {
    showGlobalError(`Could not update category: ${err.message}`);
    renderActiveBook();
  }
};

document.getElementById("navWorkspace").onclick = () => switchView("viewWorkspace");
document.getElementById("navRead").onclick = () => switchView("viewRead");
document.getElementById("cardOpenReaderBtn").onclick = () => switchView("viewRead");
document.getElementById("toggleTocDrawerBtn").onclick = () => document.getElementById("tocDrawer").classList.toggle("hidden");
document.getElementById("wsPrevChBtn").onclick = () => stepWorkspaceChapter(-1);
document.getElementById("wsNextChBtn").onclick = () => stepWorkspaceChapter(1);
document.getElementById("wsChapterTabs").addEventListener("keydown", e => {
  const tabs = Array.from(document.querySelectorAll("#wsChapterTabs .sc-ch-tab"));
  const idx = tabs.indexOf(document.activeElement);
  if (idx < 0) return;
  if (e.key === "ArrowRight") { e.preventDefault(); const n = tabs[Math.min(tabs.length - 1, idx + 1)]; n.focus(); selectWorkspaceChapterTab(n.dataset.ch); }
  else if (e.key === "ArrowLeft") { e.preventDefault(); const n = tabs[Math.max(0, idx - 1)]; n.focus(); selectWorkspaceChapterTab(n.dataset.ch); }
  else if (e.key === "Home") { e.preventDefault(); tabs[0].focus(); selectWorkspaceChapterTab(tabs[0].dataset.ch); }
  else if (e.key === "End") { e.preventDefault(); const n = tabs[tabs.length - 1]; n.focus(); selectWorkspaceChapterTab(n.dataset.ch); }
});
document.getElementById("toggleRevisionNotesBtn").onclick = () => {
  revNotesExpanded = !revNotesExpanded;
  renderRevisionNotesDrawer();
};

document.getElementById("bookSelect").onchange = e => {
  selectBook(Number(e.target.value), false);
};

document.getElementById("chapterSelect").onchange = e => setProgress(e.target.value, "pill");
document.getElementById("readerChapterFilter").onchange = e => selectReaderChapterTab(e.target.value);
document.getElementById("prevChapterTabBtn").onclick = () => stepReaderChapter(-1);
document.getElementById("nextChapterTabBtn").onclick = () => stepReaderChapter(1);
document.getElementById("focusPrevChBtn").onclick = () => stepReaderChapter(-1);
document.getElementById("focusNextChBtn").onclick = () => stepReaderChapter(1);
document.getElementById("focusModeBtn").onclick = () => toggleFocusMode();
document.getElementById("exitFocusModeBtn").onclick = () => toggleFocusMode(false);
document.getElementById("focusBookmarkBtn").onclick = () => {
  if (readerMode === "pdf") bookmarkPdfPage(document.getElementById("pdfPageInput").value);
  else jumpToSavedPosition();
};
document.getElementById("readerChapterTabs").addEventListener("keydown", e => {
  const tabs = Array.from(document.querySelectorAll("#readerChapterTabs .sc-ch-tab"));
  const idx = tabs.indexOf(document.activeElement);
  if (idx < 0) return;
  if (e.key === "ArrowRight") { e.preventDefault(); const n = tabs[Math.min(tabs.length - 1, idx + 1)]; n.focus(); selectReaderChapterTab(n.dataset.ch); }
  else if (e.key === "ArrowLeft") { e.preventDefault(); const n = tabs[Math.max(0, idx - 1)]; n.focus(); selectReaderChapterTab(n.dataset.ch); }
  else if (e.key === "Home") { e.preventDefault(); tabs[0].focus(); selectReaderChapterTab(tabs[0].dataset.ch); }
  else if (e.key === "End") { e.preventDefault(); const n = tabs[tabs.length - 1]; n.focus(); selectReaderChapterTab(n.dataset.ch); }
});
document.addEventListener("keydown", e => {
  if (e.key === "Escape") {
    if (!document.getElementById("authModal").classList.contains("hidden")) closeAuthModal();
    else if (focusModeActive) toggleFocusMode(false);
  }
});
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

document.getElementById("modePdfBtn").onclick = () => { setReaderMode("pdf", true); renderReaderChapterTabs(activeReaderChapterKey === "all" ? "1" : activeReaderChapterKey); jumpToSavedPosition(); };
document.getElementById("modeTextBtn").onclick = () => { setReaderMode("text", readerTotalPages > 0); renderReaderChapterTabs(activeReaderChapterKey); jumpToSavedPosition(); };
document.getElementById("jumpSavedBtn").onclick = () => jumpToSavedPosition();
document.getElementById("prevPdfPageBtn").onclick = () => {
  const inp = document.getElementById("pdfPageInput");
  const next = Math.max(1, Number(inp.value) - 1);
  goToPdfPage(next, true);
};
document.getElementById("nextPdfPageBtn").onclick = () => {
  const inp = document.getElementById("pdfPageInput");
  const next = Math.min(Math.max(readerTotalPages, 1), Number(inp.value) + 1);
  goToPdfPage(next, true);
};
document.getElementById("goPdfPageBtn").onclick = () => {
  goToPdfPage(document.getElementById("pdfPageInput").value, true);
};
document.getElementById("pdfPageInput").addEventListener("keydown", e => {
  if (e.key === "Enter") goToPdfPage(e.target.value, true);
});
async function bookmarkPdfPage(pageNum) {
  const btn = document.getElementById("savePdfPageBtn");
  const maxP = Math.max(readerTotalPages, 1);
  const page = Math.max(1, Math.min(maxP, Number(pageNum || document.getElementById("pdfPageInput").value || 1)));
  document.getElementById("pdfPageInput").value = page;
  btn.disabled = true;
  try {
    await setProgress(null, "pdf_page", {page_num: page});
    savedPageNum = page;
    updatePdfBookmarkHighlight();
    showPdfSavedToast(`Bookmarked Page ${page}`);
  } catch (err) {
    showPdfSavedToast(`Error: ${err.message}`);
  } finally {
    btn.disabled = false;
  }
}

document.getElementById("savePdfPageBtn").onclick = () => bookmarkPdfPage(document.getElementById("pdfPageInput").value);

bindUploadZone("", "panel");
bindUploadZone("empty", "empty");

document.getElementById("deleteBookBtn").onclick = async () => {
  if (!activeBookId) return;
  try {
    await api(`/api/v1/books/${activeBookId}`, {method: "DELETE"});
    activeBookId = null;
    localStorage.removeItem("activeBookId");
    await loadBooks();
  } catch (err) {
    showGlobalError(`Could not delete book: ${err.message}`);
  }
};

async function bootstrapApp() {
  setWorkspaceUiState("loading");
  try {
    const me = await api("/api/v1/auth/me");
    currentUser = me.user || null;
    availableCategories = me.categories || [];
    lastReadBookId = me.last_read_book ? Number(me.last_read_book.id) : null;
    renderAuthState();
    populateCategorySelect(document.getElementById("uploadCategorySelect"), true, "auto");
    populateCategorySelect(document.getElementById("emptyUploadCategorySelect"), true, "auto");
    await loadBooks(lastReadBookId);
    if (currentUser && me.last_read_book && me.last_read_book.id) {
      const lb = me.last_read_book;
      const pageTxt = lb.total_pages ? ` · Page ${lb.last_page_num}` : "";
      document.getElementById("readerResumeBannerText").textContent =
        `Signed in as ${currentUser.display_name || currentUser.username} · Resumed "${lb.title}" at Ch. ${lb.current_chapter}${pageTxt}.`;
      document.getElementById("readerResumeBanner").classList.remove("hidden");
      await switchView("viewRead");
    }
  } catch (err) {
    renderAuthState();
    setWorkspaceUiState("error", err.message || "Could not reach the server.");
  }
}

bootstrapApp();
</script>
</body>
</html>
"""
