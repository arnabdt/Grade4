#!/usr/bin/env python3
"""Scans all Grade 4 exam HTML files, ensures shared auth/score scripts are injected,
and regenerates the protected root index.html hub with Student & Admin Dashboards."""

import html
import json
import os
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[4]

TRACKS = [
    ("NJSLA", "NJSLA"),
    ("perennialmath", "Perennial Math"),
    ("continental-mathematics", "Continental Math (CML)"),
]

LOCK_STYLE_TAG = (
    '<style id="g4-lock-style">'
    "body:not(.g4-unlocked) > *:not(#g4AuthOverlay) { visibility: hidden !important; } "
    "body:not(.g4-unlocked) { overflow: hidden !important; }"
    "</style>"
)


def ensure_portal_auth_injected(filepath: pathlib.Path) -> bool:
    """Idempotently injects lock-screen CSS and shared portal-config/portal-auth scripts into an exam HTML file."""
    text = filepath.read_text(encoding="utf-8", errors="ignore")
    original = text

    rel_to_assets = os.path.relpath(ROOT / "assets", filepath.parent).replace("\\", "/")
    scripts_snippet = (
        f'<script src="{rel_to_assets}/portal-config.js"></script>\n'
        f'<script src="{rel_to_assets}/portal-auth.js"></script>'
    )

    if 'id="g4-lock-style"' not in text:
        if "</head>" in text:
            text = text.replace("</head>", f"  {LOCK_STYLE_TAG}\n</head>", 1)

    if "portal-auth.js" not in text:
        if "</body>" in text:
            text = text.replace("</body>", f"{scripts_snippet}\n</body>", 1)

    if text != original:
        filepath.write_text(text, encoding="utf-8")
        return True
    return False


def classify_exam(track_dir: str, filename: str, title: str):
    if track_dir == "NJSLA":
        if "ela" in filename.lower() or "ela" in title.lower():
            return "njsla-ela", "NJSLA ELA", "#be123c", "#fff1f2"
        return "njsla-math", "NJSLA Math", "#4338ca", "#eef2ff"
    if track_dir == "perennialmath":
        return "perennial", "Perennial Math", "#0f766e", "#f0fdfa"
    return "cml", "Continental Math", "#991b1b", "#fef2f2"


def extract_metadata(filepath: pathlib.Path, track_dir: str):
    text = filepath.read_text(encoding="utf-8", errors="ignore")
    m_title = re.search(r"<title>(.*?)</title>", text, re.I | re.S)
    raw_title = html.unescape(m_title.group(1).strip()) if m_title else filepath.stem

    q_count = len(re.findall(r"^\s*(?:id|uid)\s*:\s*\d+", text, re.M))
    has_essay = 'type: "essay"' in text or "type:'essay'" in text

    cat_id, cat_label, color, soft = classify_exam(track_dir, filepath.name, raw_title)
    rel_path = filepath.relative_to(ROOT).as_posix()
    date_str = filepath.parent.name

    return {
        "title": raw_title,
        "date": date_str,
        "path": rel_path,
        "filename": filepath.name,
        "questions": q_count,
        "has_essay": has_essay,
        "category": cat_id,
        "category_label": cat_label,
        "color": color,
        "soft": soft,
    }


def collect_exams():
    exams = []
    injected_count = 0
    for track_dir, _ in TRACKS:
        base = ROOT / track_dir
        if not base.exists():
            continue
        for html_file in sorted(base.rglob("*.html")):
            if ensure_portal_auth_injected(html_file):
                injected_count += 1
            exams.append(extract_metadata(html_file, track_dir))
    exams.sort(key=lambda e: (e["date"], e["path"]), reverse=True)
    return exams, injected_count


INDEX_HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>Grade 4 Practice Exams Hub — NJSLA, Perennial Math &amp; CML</title>
__LOCK_STYLE_TAG__
<style>
  :root {
    --bg: #f4f6fb;
    --surface: #ffffff;
    --surface-alt: #f8fafc;
    --border: #dce3ee;
    --text: #0f172a;
    --muted: #5b6b82;
    --primary: #4338ca;
    --primary-soft: #eef2ff;
    --success: #15803d;
    --success-soft: #f0fdf4;
    --warn: #d97706;
    --warn-soft: #fffbeb;
    --danger: #b91c1c;
    --danger-soft: #fef2f2;
    --radius: 14px;
    --shadow: 0 6px 22px rgba(15, 23, 42, 0.06);
  }
  * { box-sizing: border-box; }
  body {
    margin: 0;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
    background: var(--bg);
    color: var(--text);
    line-height: 1.5;
  }
  .hero {
    background: linear-gradient(135deg, #1e1b4b 0%, #312e81 55%, #0f766e 100%);
    color: #fff;
    padding: 24px 20px 20px;
    box-shadow: 0 4px 18px rgba(15, 23, 42, 0.18);
  }
  .hero-inner {
    max-width: 1100px;
    margin: 0 auto;
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 16px;
  }
  .hero-badge {
    display: inline-block;
    background: rgba(255, 255, 255, 0.16);
    padding: 4px 11px;
    border-radius: 999px;
    font-size: 12px;
    font-weight: 800;
    letter-spacing: 0.05em;
    text-transform: uppercase;
    margin-bottom: 8px;
  }
  .hero h1 { margin: 0 0 4px; font-size: 23px; font-weight: 800; }
  .hero p { margin: 0; font-size: 13.5px; color: #e0e7ff; }

  .account-controls {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px;
  }
  .acct-pill {
    background: rgba(255, 255, 255, 0.16);
    border: 1px solid rgba(255, 255, 255, 0.22);
    color: #fff;
    padding: 7px 13px;
    border-radius: 999px;
    font-size: 13px;
    font-weight: 700;
    text-decoration: none;
  }
  button.acct-pill { cursor: pointer; font-family: inherit; }
  button.acct-pill:hover, a.acct-pill:hover { background: rgba(255, 255, 255, 0.28); }

  .nav-strip {
    background: #ffffff;
    border-bottom: 1px solid var(--border);
    position: sticky;
    top: 0;
    z-index: 30;
  }
  .nav-strip-inner {
    max-width: 1100px;
    margin: 0 auto;
    padding: 10px 16px;
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
  }
  .view-switcher { display: flex; gap: 8px; flex-wrap: wrap; }
  .view-btn {
    border: 1.5px solid var(--border);
    background: var(--surface-alt);
    color: var(--text);
    font-weight: 800;
    font-size: 13.5px;
    padding: 8px 16px;
    border-radius: 10px;
    cursor: pointer;
    transition: all 0.15s ease;
  }
  .view-btn.active {
    background: var(--primary);
    border-color: var(--primary);
    color: #fff;
    box-shadow: 0 3px 10px rgba(67, 56, 202, 0.25);
  }

  .container { max-width: 1100px; margin: 20px auto 56px; padding: 0 16px; }

  .toolbar {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    align-items: center;
    justify-content: space-between;
    margin-bottom: 18px;
  }
  .tabs { display: flex; flex-wrap: wrap; gap: 8px; }
  .tab-btn {
    border: 1.5px solid var(--border);
    background: var(--surface);
    color: var(--text);
    font-weight: 700;
    font-size: 13.5px;
    padding: 8px 14px;
    border-radius: 999px;
    cursor: pointer;
    transition: all 0.15s ease;
  }
  .tab-btn:hover { border-color: #6366f1; }
  .tab-btn.active {
    background: #1e1b4b;
    border-color: #1e1b4b;
    color: #fff;
  }
  .search-input, .filter-select {
    padding: 9px 14px;
    border: 1.5px solid var(--border);
    border-radius: 999px;
    font-size: 13.5px;
    background: var(--surface);
    color: var(--text);
  }
  .search-input { min-width: 220px; }
  @media (max-width: 640px) {
    .search-input { width: 100%; }
  }

  .cards-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(305px, 1fr));
    gap: 14px;
  }
  .exam-card {
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    text-decoration: none;
    color: inherit;
    background: var(--surface);
    border: 1.5px solid var(--border);
    border-radius: var(--radius);
    padding: 18px 20px;
    box-shadow: var(--shadow);
    transition: transform 0.14s ease, box-shadow 0.14s ease, border-color 0.14s ease;
  }
  .exam-card:hover {
    transform: translateY(-2px);
    border-color: #818cf8;
    box-shadow: 0 10px 26px rgba(15, 23, 42, 0.1);
  }
  .card-top {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    margin-bottom: 10px;
  }
  .cat-pill {
    font-size: 11.5px;
    font-weight: 800;
    padding: 4px 10px;
    border-radius: 999px;
    letter-spacing: 0.02em;
  }
  .date-pill {
    font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
    font-size: 12px;
    font-weight: 700;
    color: var(--muted);
    background: #f1f5f9;
    padding: 3px 8px;
    border-radius: 6px;
  }
  .card-title {
    font-size: 16px;
    font-weight: 700;
    margin: 0 0 10px;
    color: #0f172a;
  }
  .status-badge {
    display: inline-block;
    font-size: 12px;
    font-weight: 700;
    padding: 4px 10px;
    border-radius: 8px;
    margin-bottom: 10px;
  }
  .status-badge.done { background: var(--success-soft); color: var(--success); border: 1px solid #bbf7d0; }
  .status-badge.new { background: #f8fafc; color: var(--muted); border: 1px solid #e2e8f0; }

  .card-footer {
    display: flex;
    align-items: center;
    justify-content: space-between;
    font-size: 13px;
    color: var(--muted);
    padding-top: 10px;
    border-top: 1px solid #f1f5f9;
  }
  .launch-link { font-weight: 800; color: #4338ca; }

  /* Dashboard Components */
  .kpi-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
    gap: 14px;
    margin-bottom: 20px;
  }
  .kpi-card {
    background: var(--surface);
    border: 1.5px solid var(--border);
    border-radius: var(--radius);
    padding: 18px 20px;
    box-shadow: var(--shadow);
  }
  .kpi-label { font-size: 12px; font-weight: 800; text-transform: uppercase; letter-spacing: 0.05em; color: var(--muted); }
  .kpi-val { font-size: 30px; font-weight: 800; color: #0f172a; margin-top: 4px; }
  .kpi-sub { font-size: 12.5px; color: var(--muted); margin-top: 2px; }

  .panel-card {
    background: var(--surface);
    border: 1.5px solid var(--border);
    border-radius: var(--radius);
    padding: 20px 22px;
    margin-bottom: 20px;
    box-shadow: var(--shadow);
  }
  .panel-card h2 { margin: 0 0 14px; font-size: 17px; }

  .bar-row {
    display: grid;
    grid-template-columns: 230px 1fr 110px;
    gap: 12px;
    align-items: center;
    margin-bottom: 10px;
    font-size: 13.5px;
  }
  @media (max-width: 640px) { .bar-row { grid-template-columns: 1fr; gap: 4px; } }
  .bar-track { height: 11px; background: #e2e8f0; border-radius: 999px; overflow: hidden; }
  .bar-fill { height: 100%; border-radius: 999px; }

  .table-wrap { overflow-x: auto; }
  table.attempts-table {
    width: 100%;
    border-collapse: collapse;
    font-size: 13.5px;
  }
  table.attempts-table th, table.attempts-table td {
    text-align: left;
    padding: 11px 12px;
    border-bottom: 1px solid #e2e8f0;
  }
  table.attempts-table th {
    font-size: 12px;
    text-transform: uppercase;
    letter-spacing: 0.04em;
    color: var(--muted);
    background: var(--surface-alt);
  }
  .score-chip {
    display: inline-block;
    font-weight: 800;
    padding: 3px 9px;
    border-radius: 999px;
    font-size: 12.5px;
  }
  .score-chip.high { background: var(--success-soft); color: var(--success); }
  .score-chip.mid { background: var(--warn-soft); color: #92400e; }
  .score-chip.low { background: var(--danger-soft); color: var(--danger); }

  .btn-sm {
    border: 1.5px solid var(--border);
    background: var(--surface-alt);
    color: var(--primary);
    font-weight: 700;
    font-size: 12.5px;
    padding: 5px 11px;
    border-radius: 8px;
    cursor: pointer;
    text-decoration: none;
    display: inline-block;
  }
  .btn-sm:hover { border-color: var(--primary); background: var(--primary-soft); }

  /* Detail / Essay Grading Modal */
  .modal-backdrop {
    position: fixed;
    inset: 0;
    background: rgba(15, 23, 42, 0.58);
    display: none;
    align-items: center;
    justify-content: center;
    z-index: 200;
    padding: 18px;
  }
  .modal-backdrop.open { display: flex; }
  .modal-box {
    background: #fff;
    border-radius: 16px;
    max-width: 760px;
    width: 100%;
    max-height: 88vh;
    overflow-y: auto;
    padding: 24px;
    box-shadow: 0 24px 60px rgba(15, 23, 42, 0.32);
  }
  .q-detail-item {
    padding: 10px 12px;
    border-radius: 10px;
    border: 1px solid var(--border);
    margin-bottom: 8px;
    font-size: 13.5px;
  }
  .q-detail-item.ok { border-left: 4px solid var(--success); background: #fcfdfc; }
  .q-detail-item.miss { border-left: 4px solid var(--danger); background: #fffafa; }
</style>
</head>
<body>

<header class="hero">
  <div class="hero-inner">
    <div>
      <div class="hero-badge">Grade 4 • Protected Practice Portal</div>
      <h1>4th Grade Math &amp; ELA Practice Exams</h1>
      <p>Timers, scratchpads, step-by-step solutions, and automatic Google Sheet score tracking.</p>
    </div>
    <div class="account-controls" id="accountControls"></div>
  </div>
</header>

<nav class="nav-strip">
  <div class="nav-strip-inner">
    <div class="view-switcher" id="viewSwitcher">
      <button type="button" class="view-btn active" data-view="exams">📚 Practice Exams (__COUNT_ALL__)</button>
      <button type="button" class="view-btn" data-view="scores" id="myScoresTabBtn">📈 My Scores</button>
      <button type="button" class="view-btn" data-view="admin" id="adminTabBtn" style="display:none;">🛡️ Admin Dashboard</button>
    </div>
    <div style="display:flex; align-items:center; gap:8px;">
      <span id="syncStatusText" style="font-size:12.5px; color:var(--muted); font-weight:600;"></span>
      <button type="button" class="btn-sm" id="refreshScoresBtn" title="Sync latest scores from Google Sheet">↻ Refresh Scores</button>
    </div>
  </div>
</nav>

<main class="container">
  <!-- VIEW 1: EXAM CATALOG -->
  <section id="examsView">
    <div class="toolbar">
      <div class="tabs" id="tabs">
        <button class="tab-btn active" data-cat="all" type="button">All (__COUNT_ALL__)</button>
        <button class="tab-btn" data-cat="njsla-math" type="button">NJSLA Math (__COUNT_NJSLA_MATH__)</button>
        <button class="tab-btn" data-cat="njsla-ela" type="button">NJSLA ELA (__COUNT_NJSLA_ELA__)</button>
        <button class="tab-btn" data-cat="perennial" type="button">Perennial Math (__COUNT_PERENNIAL__)</button>
        <button class="tab-btn" data-cat="cml" type="button">Continental Math (__COUNT_CML__)</button>
      </div>
      <input class="search-input" id="searchInput" type="search" placeholder="Filter by date or title..." />
    </div>

    <div class="cards-grid" id="cardsGrid"></div>
  </section>

  <!-- VIEW 2: STUDENT MY SCORES -->
  <section id="scoresView" style="display:none;">
    <div class="kpi-grid" id="studentKpiGrid"></div>
    <div class="panel-card">
      <h2>Mastery by Track &amp; NJSLS Domain</h2>
      <div id="studentDomainBars"></div>
    </div>
    <div class="panel-card">
      <h2>My Completed Exams</h2>
      <div class="table-wrap" id="studentAttemptsTableWrap"></div>
    </div>
  </section>

  <!-- VIEW 3: ADMIN DASHBOARD -->
  <section id="adminView" style="display:none;">
    <div class="toolbar" style="background:#fff; padding:14px 18px; border-radius:14px; border:1.5px solid var(--border); margin-bottom:18px;">
      <div style="display:flex; flex-wrap:wrap; align-items:center; gap:10px;">
        <strong style="font-size:14px;">Filter Student:</strong>
        <select id="adminStudentFilter" class="filter-select">
          <option value="ALL_STUDENTS">All Students (exclude Admin test runs)</option>
          <option value="ALL_ROLES">Everyone (including Admin runs)</option>
        </select>
        <select id="adminTrackFilter" class="filter-select">
          <option value="ALL">All Tracks</option>
          <option value="NJSLA Math">NJSLA Math</option>
          <option value="NJSLA ELA">NJSLA ELA</option>
          <option value="Perennial Math">Perennial Math</option>
          <option value="Continental Math">Continental Math</option>
        </select>
      </div>
      <div style="display:flex; flex-wrap:wrap; gap:8px;">
        <a id="openGoogleSheetBtn" class="btn-sm" href="#" target="_blank" rel="noopener">Open Google Sheet (Passwords &amp; Raw Data) ↗</a>
        <button type="button" id="adminConfigUrlBtn" class="btn-sm">⚙ Web App URL</button>
      </div>
    </div>

    <div class="kpi-grid" id="adminKpiGrid"></div>

    <div class="panel-card">
      <h2>Domain &amp; Competition Topic Accuracy (Weakest First)</h2>
      <div id="adminDomainBars"></div>
    </div>

    <div class="panel-card">
      <h2>All Recorded Exam Attempts</h2>
      <div class="table-wrap" id="adminAttemptsTableWrap"></div>
    </div>
  </section>
</main>

<!-- Attempt Drill-Down & ELA Essay Rubric Modal -->
<div class="modal-backdrop" id="attemptDetailModal">
  <div class="modal-box" role="dialog" aria-modal="true">
    <div style="display:flex; justify-content:space-between; align-items:flex-start; gap:12px; margin-bottom:14px; padding-bottom:12px; border-bottom:1px solid var(--border);">
      <div>
        <div id="detailMeta" style="font-size:12.5px; font-weight:700; color:var(--muted);"></div>
        <h2 id="detailTitle" style="margin:4px 0 0; font-size:19px;"></h2>
      </div>
      <button type="button" class="btn-sm" id="closeDetailModalBtn">✕ Close</button>
    </div>
    <div id="detailBody"></div>
  </div>
</div>

<script>
window.G4_IS_HUB = true;
const EXAMS = __EXAMS_JSON__;

let activeCat = "all";
let query = "";
let activeView = "exams";
let remoteAttempts = [];
let remoteStudents = [];
let sheetUrl = "";

const grid = document.getElementById("cardsGrid");
const tabs = document.querySelectorAll(".tab-btn");
const searchInput = document.getElementById("searchInput");
const viewBtns = document.querySelectorAll(".view-btn");
const accountControls = document.getElementById("accountControls");
const syncStatusText = document.getElementById("syncStatusText");

function esc(s) {
  return String(s === null || s === undefined ? "" : s)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function scoreChipClass(pct) {
  if (pct >= 80) return "high";
  if (pct >= 55) return "mid";
  return "low";
}

function getRelevantAttemptsForCardBadges() {
  const session = window.G4Portal ? window.G4Portal.getSession() : null;
  if (!session) return [];
  if (session.user.role === "admin") {
    return remoteAttempts.filter(a => a.role === "student");
  }
  return remoteAttempts.filter(a => a.username.toLowerCase() === session.user.username.toLowerCase());
}

function renderExamCards() {
  const q = query.trim().toLowerCase();
  const list = EXAMS.filter(e => {
    if (activeCat !== "all" && e.category !== activeCat) return false;
    if (!q) return true;
    return e.title.toLowerCase().includes(q) || e.date.includes(q) || e.category_label.toLowerCase().includes(q);
  });

  if (list.length === 0) {
    grid.innerHTML = `<div style="grid-column:1/-1; text-align:center; padding:36px; color:#5b6b82;">No matching exams found.</div>`;
    return;
  }

  const badgeAttempts = getRelevantAttemptsForCardBadges();
  const byPath = {};
  badgeAttempts.forEach(a => {
    const key = a.examPath;
    if (!byPath[key]) byPath[key] = [];
    byPath[key].push(a);
  });

  grid.innerHTML = list.map(e => {
    const tries = byPath[e.path] || [];
    let badgeHtml = `<div class="status-badge new">Not taken yet</div>`;
    if (tries.length > 0) {
      const best = tries.reduce((m, cur) => {
        const curMetric = Number(cur.totalQuestions) > 0 ? Number(cur.percent || 0) : Number(cur.essayRubricScore || 0);
        const mMetric = Number(m.totalQuestions) > 0 ? Number(m.percent || 0) : Number(m.essayRubricScore || 0);
        return curMetric > mMetric ? cur : m;
      }, tries[0]);
      const rubricTag = (best.essayRubricScore !== null && best.essayRubricScore !== undefined && best.essayRubricScore !== "")
        ? `Essay ${best.essayRubricScore}/16`
        : "";
      if (Number(best.totalQuestions) === 0) {
        badgeHtml = `<div class="status-badge done">✓ ${rubricTag || "Paragraph Submitted"} • ${tries.length} ${tries.length === 1 ? "try" : "tries"}</div>`;
      } else {
        badgeHtml = `<div class="status-badge done">✓ Best: ${best.score}/${best.totalQuestions} (${best.percent}%)${rubricTag ? " • " + rubricTag : ""} • ${tries.length} ${tries.length === 1 ? "try" : "tries"}</div>`;
      }
    }

    const qCountLabel = (e.questions === 1 && e.has_essay)
      ? "1 Writing Prompt"
      : `${e.questions} ${e.questions === 1 ? "Question" : "Questions"}${e.has_essay ? " (incl. Writing)" : ""}`;

    return `
      <a class="exam-card" href="${e.path}">
        <div>
          <div class="card-top">
            <span class="cat-pill" style="background:${e.soft}; color:${e.color};">${esc(e.category_label)}</span>
            <span class="date-pill">${esc(e.date)}</span>
          </div>
          <h2 class="card-title">${esc(e.title)}</h2>
          ${badgeHtml}
        </div>
        <div class="card-footer">
          <span>${qCountLabel}</span>
          <span class="launch-link">${tries.length > 0 ? "Practice Again &rarr;" : "Start Exam &rarr;"}</span>
        </div>
      </a>
    `;
  }).join("");
}

function attemptEffectivePct(a) {
  if (Number(a.totalQuestions) > 0) return Number(a.percent || 0);
  if (a.essayRubricScore !== null && a.essayRubricScore !== undefined && a.essayRubricScore !== "") {
    return Math.round((Number(a.essayRubricScore) / 16) * 100);
  }
  return null;
}

function buildStatsAndBars(attemptsList, kpiEl, barsEl) {
  const totalCount = attemptsList.length;
  const scoredPcts = attemptsList.map(attemptEffectivePct).filter(v => v !== null);
  const avgPct = scoredPcts.length > 0
    ? Math.round(scoredPcts.reduce((s, p) => s + p, 0) / scoredPcts.length)
    : 0;
  const bestPct = scoredPcts.length > 0
    ? Math.max(...scoredPcts)
    : 0;
  const totalMins = Math.round(attemptsList.reduce((s, a) => s + Number(a.timeSeconds || 0), 0) / 60);
  const uniqueExams = new Set(attemptsList.map(a => a.examPath)).size;

  kpiEl.innerHTML = `
    <div class="kpi-card">
      <div class="kpi-label">Completed Attempts</div>
      <div class="kpi-val">${totalCount}</div>
      <div class="kpi-sub">${uniqueExams} unique exams practiced</div>
    </div>
    <div class="kpi-card">
      <div class="kpi-label">Average Score</div>
      <div class="kpi-val">${scoredPcts.length ? avgPct + "%" : "—"}</div>
      <div class="kpi-sub">Best score: ${scoredPcts.length ? bestPct + "%" : "—"}</div>
    </div>
    <div class="kpi-card">
      <div class="kpi-label">Total Practice Time</div>
      <div class="kpi-val">${totalMins}m</div>
      <div class="kpi-sub">Focused exam time logged</div>
    </div>
    <div class="kpi-card">
      <div class="kpi-label">Exams Available</div>
      <div class="kpi-val">${uniqueExams} / ${EXAMS.length}</div>
      <div class="kpi-sub">${Math.max(0, EXAMS.length - uniqueExams)} exams still new</div>
    </div>
  `;

  const domainAgg = {};
  attemptsList.forEach(a => {
    const db = a.domainBreakdown || {};
    Object.keys(db).forEach(dom => {
      if (!domainAgg[dom]) domainAgg[dom] = { correct: 0, total: 0 };
      domainAgg[dom].correct += Number(db[dom].correct || 0);
      domainAgg[dom].total += Number(db[dom].total || 0);
    });
  });

  const entries = Object.entries(domainAgg)
    .filter(([, st]) => st.total > 0)
    .map(([dom, st]) => ({ dom, correct: st.correct, total: st.total, pct: Math.round((st.correct / st.total) * 100) }))
    .sort((a, b) => a.pct - b.pct);

  if (!entries.length) {
    barsEl.innerHTML = `<div style="color:var(--muted); font-size:14px;">Complete an exam to see NJSLS domain and heuristic accuracy bars here.</div>`;
  } else {
    barsEl.innerHTML = entries.map(item => {
      const color = item.pct >= 80 ? "#15803d" : item.pct >= 55 ? "#d97706" : "#b91c1c";
      return `
        <div class="bar-row">
          <strong>${esc(item.dom)}</strong>
          <div class="bar-track"><div class="bar-fill" style="width:${item.pct}%; background:${color};"></div></div>
          <div style="text-align:right; font-weight:700;">${item.correct}/${item.total} (${item.pct}%)</div>
        </div>
      `;
    }).join("");
  }
}

function renderAttemptsTable(attemptsList, wrapEl, showStudentCol) {
  if (!attemptsList.length) {
    wrapEl.innerHTML = `<div style="padding:20px 4px; color:var(--muted); font-size:14px;">No exam attempts recorded yet. Start any exam from the Practice Exams tab!</div>`;
    return;
  }

  wrapEl.innerHTML = `
    <table class="attempts-table">
      <thead>
        <tr>
          <th>Submitted</th>
          ${showStudentCol ? "<th>Student</th>" : ""}
          <th>Track</th>
          <th>Exam</th>
          <th>Score</th>
          <th>Time</th>
          <th>Missed</th>
          <th>Details</th>
        </tr>
      </thead>
      <tbody>
        ${attemptsList.map(a => {
          const isWritingOnly = Number(a.totalQuestions) === 0 && Boolean(a.essayText);
          const hasRubric = a.essayRubricScore !== null && a.essayRubricScore !== undefined && a.essayRubricScore !== "";
          const essayNote = (!isWritingOnly && a.essayText)
            ? (hasRubric
                ? `<div style="font-size:11.5px; color:#0f766e; font-weight:700;">Essay: ${a.essayRubricScore}/16</div>`
                : `<div style="font-size:11.5px; color:#d97706; font-weight:700;">Essay: Needs Rubric</div>`)
            : "";
          const scoreCellHtml = isWritingOnly
            ? (hasRubric
                ? `<span class="score-chip ${scoreChipClass(Math.round((Number(a.essayRubricScore) / 16) * 100))}">Essay: ${a.essayRubricScore}/16 (${Math.round((Number(a.essayRubricScore) / 16) * 100)}%)</span>`
                : `<span class="score-chip mid">Writing: Needs Rubric</span>`)
            : `<span class="score-chip ${scoreChipClass(a.percent)}">${a.score}/${a.totalQuestions} (${a.percent}%)</span>${essayNote}`;
          return `
            <tr>
              <td style="white-space:nowrap; font-size:12.5px; color:var(--muted);">${esc(a.submittedAt)}</td>
              ${showStudentCol ? `<td><strong>${esc(a.displayName)}</strong></td>` : ""}
              <td><span style="font-weight:700; font-size:12.5px;">${esc(a.track)}</span></td>
              <td>
                <a href="${esc(a.examPath)}" style="color:#0f172a; font-weight:700; text-decoration:none;">${esc(a.examTitle)}</a>
              </td>
              <td>
                ${scoreCellHtml}
              </td>
              <td style="white-space:nowrap;">${esc(a.timeFormatted)}</td>
              <td style="font-size:12.5px; color:var(--muted);">${isWritingOnly ? "Writing Only" : esc(a.missedQuestions)}</td>
              <td><button type="button" class="btn-sm" data-inspect-id="${esc(a.attemptId)}">Inspect</button></td>
            </tr>
          `;
        }).join("")}
      </tbody>
    </table>
  `;

  wrapEl.querySelectorAll("button[data-inspect-id]").forEach(btn => {
    btn.addEventListener("click", () => openAttemptModal(btn.dataset.inspectId));
  });
}

function renderStudentDashboard() {
  const session = window.G4Portal ? window.G4Portal.getSession() : null;
  if (!session) return;
  const mine = remoteAttempts.filter(a => a.username.toLowerCase() === session.user.username.toLowerCase());
  buildStatsAndBars(mine, document.getElementById("studentKpiGrid"), document.getElementById("studentDomainBars"));
  renderAttemptsTable(mine, document.getElementById("studentAttemptsTableWrap"), false);
}

function renderAdminDashboard() {
  const studentFilter = document.getElementById("adminStudentFilter").value;
  const trackFilter = document.getElementById("adminTrackFilter").value;

  const filtered = remoteAttempts.filter(a => {
    if (studentFilter === "ALL_STUDENTS" && a.role !== "student") return false;
    if (studentFilter !== "ALL_STUDENTS" && studentFilter !== "ALL_ROLES" && a.username.toLowerCase() !== studentFilter.toLowerCase()) {
      return false;
    }
    if (trackFilter !== "ALL" && a.track !== trackFilter) return false;
    return true;
  });

  buildStatsAndBars(filtered, document.getElementById("adminKpiGrid"), document.getElementById("adminDomainBars"));
  renderAttemptsTable(filtered, document.getElementById("adminAttemptsTableWrap"), true);
}

function openAttemptModal(attemptId) {
  const a = remoteAttempts.find(x => x.attemptId === attemptId);
  if (!a) return;
  const session = window.G4Portal ? window.G4Portal.getSession() : null;
  const isAdmin = session && session.user.role === "admin";

  document.getElementById("detailMeta").textContent = `${a.displayName} • ${a.track} • ${a.submittedAt} • Time: ${a.timeFormatted}`;
  const titleScoreLabel = (Number(a.totalQuestions) === 0 && a.essayText)
    ? ((a.essayRubricScore !== null && a.essayRubricScore !== undefined && a.essayRubricScore !== "") ? `Essay ${a.essayRubricScore}/16` : "Writing Task")
    : `${a.score}/${a.totalQuestions} (${a.percent}%)`;
  document.getElementById("detailTitle").textContent = `${a.examTitle} — ${titleScoreLabel}`;

  const ansList = Array.isArray(a.answers) ? a.answers : [];
  let htmlParts = [];

  if (a.essayText) {
    const curScore = (a.essayRubricScore !== null && a.essayRubricScore !== undefined) ? a.essayRubricScore : "";
    htmlParts.push(`
      <div style="background:#fff1f2; border:1px solid #fecdd3; border-radius:12px; padding:14px 16px; margin-bottom:16px;">
        <div style="font-size:12px; font-weight:800; color:#be123c; text-transform:uppercase; margin-bottom:6px;">
          Written Essay Response
        </div>
        <div style="white-space:pre-wrap; background:#fff; padding:12px; border-radius:8px; border:1px solid #ffe4e6; font-size:14px; margin-bottom:10px;">${esc(a.essayText)}</div>
        ${isAdmin ? `
          <div style="display:flex; flex-wrap:wrap; align-items:center; gap:10px;">
            <label style="font-size:13px; font-weight:700;">Parent / Admin Rubric Score (0–16):</label>
            <input type="number" id="modalRubricInput" min="0" max="16" value="${esc(curScore)}" placeholder="0-16" style="width:80px; padding:6px 10px; border-radius:8px; border:1.5px solid #cbd5e1; font-weight:700;" />
            <button type="button" class="btn-sm" id="modalSaveRubricBtn" style="background:#be123c; color:#fff; border-color:#be123c;">Save Essay Score</button>
            <span id="modalRubricMsg" style="font-size:12.5px; font-weight:700;"></span>
          </div>
        ` : (curScore !== "" ? `<div style="font-size:13px; font-weight:700; color:#0f766e;">Rubric Score: ${curScore} / 16</div>` : "")}
      </div>
    `);
  }

  if (ansList.length > 0) {
    htmlParts.push(`<div style="font-weight:800; font-size:14px; margin-bottom:8px;">Question-by-Question Breakdown</div>`);
    htmlParts.push(ansList.map(item => `
      <div class="q-detail-item ${item.isCorrect ? "ok" : "miss"}">
        <div style="display:flex; justify-content:space-between; gap:8px; font-weight:700; margin-bottom:3px;">
          <span>Q${esc(item.q)} • ${esc(item.domain)} ${item.standard ? `(${esc(item.standard)})` : ""}</span>
          <span style="color:${item.isCorrect ? "#15803d" : "#b91c1c"};">${item.isCorrect ? "✓ Correct" : "✗ Missed"}</span>
        </div>
        ${item.prompt ? `<div style="font-size:12.5px; color:var(--muted); margin-bottom:4px;">${esc(item.prompt)}</div>` : ""}
        <div style="font-size:13px;">
          <strong>Picked:</strong> ${esc(item.picked)}
          ${!item.isCorrect ? `<br><strong style="color:#15803d;">Correct:</strong> ${esc(item.correct)}` : ""}
        </div>
      </div>
    `).join(""));
  } else {
    htmlParts.push(`<div style="color:var(--muted); font-size:13.5px;">Per-question choice details not available for this attempt.</div>`);
  }

  htmlParts.push(`
    <div style="margin-top:14px; text-align:right;">
      <a href="${esc(a.examPath)}" class="btn-sm">Open Exam Paper &rarr;</a>
    </div>
  `);

  const bodyEl = document.getElementById("detailBody");
  bodyEl.innerHTML = htmlParts.join("");

  const saveBtn = bodyEl.querySelector("#modalSaveRubricBtn");
  if (saveBtn) {
    saveBtn.addEventListener("click", async () => {
      const val = Number(bodyEl.querySelector("#modalRubricInput").value);
      const msg = bodyEl.querySelector("#modalRubricMsg");
      if (Number.isNaN(val) || val < 0 || val > 16) {
        msg.style.color = "#b91c1c";
        msg.textContent = "Enter a score from 0 to 16.";
        return;
      }
      saveBtn.disabled = true;
      msg.textContent = "Saving...";
      try {
        const resp = await window.G4Portal.callApi({
          action: "gradeEssay",
          token: session.token,
          attemptId: a.attemptId,
          essayRubricScore: val,
          essayRubric: { total: val }
        });
        if (!resp || !resp.ok) throw new Error((resp && resp.error) || "Failed to save.");
        a.essayRubricScore = val;
        msg.style.color = "#15803d";
        msg.textContent = `✓ Saved ${val}/16!`;
        renderExamCards();
        renderAdminDashboard();
      } catch (e) {
        msg.style.color = "#b91c1c";
        msg.textContent = e.message;
      } finally {
        saveBtn.disabled = false;
      }
    });
  }

  document.getElementById("attemptDetailModal").classList.add("open");
}

document.getElementById("closeDetailModalBtn").addEventListener("click", () => {
  document.getElementById("attemptDetailModal").classList.remove("open");
});
document.getElementById("attemptDetailModal").addEventListener("click", (e) => {
  if (e.target.id === "attemptDetailModal") e.target.classList.remove("open");
});

function switchView(viewName) {
  activeView = viewName;
  viewBtns.forEach(b => b.classList.toggle("active", b.dataset.view === viewName));
  document.getElementById("examsView").style.display = viewName === "exams" ? "block" : "none";
  document.getElementById("scoresView").style.display = viewName === "scores" ? "block" : "none";
  document.getElementById("adminView").style.display = viewName === "admin" ? "block" : "none";
  if (viewName === "scores") renderStudentDashboard();
  if (viewName === "admin") renderAdminDashboard();
}

viewBtns.forEach(btn => {
  btn.addEventListener("click", () => switchView(btn.dataset.view));
});

tabs.forEach(btn => {
  btn.addEventListener("click", () => {
    activeCat = btn.dataset.cat;
    tabs.forEach(b => b.classList.toggle("active", b === btn));
    renderExamCards();
  });
});

searchInput.addEventListener("input", () => {
  query = searchInput.value;
  renderExamCards();
});

document.getElementById("adminStudentFilter").addEventListener("change", renderAdminDashboard);
document.getElementById("adminTrackFilter").addEventListener("change", renderAdminDashboard);

document.getElementById("adminConfigUrlBtn").addEventListener("click", () => {
  const cur = window.G4Portal.getAppsScriptUrl();
  const next = window.prompt("Google Apps Script Web App URL (/exec):", cur);
  if (next !== null && next.trim()) {
    window.G4Portal.setAppsScriptUrl(next.trim());
    loadRemoteScores();
  }
});

document.getElementById("refreshScoresBtn").addEventListener("click", () => {
  loadRemoteScores();
});

function populateStudentFilterDropdown() {
  const sel = document.getElementById("adminStudentFilter");
  const prev = sel.value || "ALL_STUDENTS";
  const studentUsers = remoteStudents.filter(u => u.role === "student");
  const seen = new Set(studentUsers.map(u => u.username.toLowerCase()));
  remoteAttempts.forEach(a => {
    if (a.role === "student" && !seen.has(a.username.toLowerCase())) {
      seen.add(a.username.toLowerCase());
      studentUsers.push({ username: a.username, displayName: a.displayName });
    }
  });

  sel.innerHTML = `
    <option value="ALL_STUDENTS">All Students (exclude Admin runs)</option>
    ${studentUsers.map(u => `<option value="${esc(u.username)}">Student: ${esc(u.displayName)} (${esc(u.username)})</option>`).join("")}
    <option value="ALL_ROLES">Everyone (include Admin test runs)</option>
  `;
  if ([...sel.options].some(o => o.value === prev)) sel.value = prev;
}

async function loadRemoteScores() {
  if (!window.G4Portal) return;
  const session = window.G4Portal.getSession();
  if (!session) return;

  syncStatusText.textContent = "Syncing scores...";
  try {
    await window.G4Portal.flushPendingAttempts();
    const action = session.user.role === "admin" ? "adminDashboard" : "myAttempts";
    const resp = await window.G4Portal.callApi({
      action: action,
      token: session.token
    });
    if (resp && resp.ok) {
      remoteAttempts = Array.isArray(resp.attempts) ? resp.attempts : [];
      remoteStudents = Array.isArray(resp.students) ? resp.students : [];
      sheetUrl = resp.sheetUrl || (window.G4_PORTAL_CONFIG && window.G4_PORTAL_CONFIG.SHEET_URL) || "#";
      const sheetBtn = document.getElementById("openGoogleSheetBtn");
      if (sheetBtn) sheetBtn.href = sheetUrl;

      if (session.user.role === "admin") populateStudentFilterDropdown();
      syncStatusText.textContent = `Synced (${remoteAttempts.length} records)`;
    } else {
      throw new Error((resp && resp.error) || "Sync error");
    }
  } catch (e) {
    // Fallback to cached local attempts on this device if offline
    remoteAttempts = window.G4Portal.getLocalCachedAttempts();
    syncStatusText.textContent = "Offline cache";
  }

  renderExamCards();
  if (activeView === "scores") renderStudentDashboard();
  if (activeView === "admin") renderAdminDashboard();
}

function setupRoleHeader(session) {
  const isAdmin = session.user.role === "admin";
  const icon = isAdmin ? "🛡️" : "👤";
  const cfgSheet = (window.G4_PORTAL_CONFIG && window.G4_PORTAL_CONFIG.SHEET_URL) || "#";

  accountControls.innerHTML = `
    <span class="acct-pill">${icon} ${esc(session.user.displayName)} (${isAdmin ? "Admin" : "Student"})</span>
    ${isAdmin ? `<a class="acct-pill" href="${esc(session.sheetUrl || cfgSheet)}" target="_blank" rel="noopener">Google Sheet ↗</a>` : ""}
    <button type="button" class="acct-pill" id="hubLogoutBtn">Sign Out</button>
  `;
  document.getElementById("hubLogoutBtn").addEventListener("click", () => {
    window.G4Portal.clearSession();
    window.location.reload();
  });

  document.getElementById("adminTabBtn").style.display = isAdmin ? "inline-block" : "none";
  document.getElementById("myScoresTabBtn").style.display = isAdmin ? "none" : "inline-block";

  if (isAdmin && activeView === "scores") {
    switchView("admin");
  }
}

window.addEventListener("g4:authenticated", (e) => {
  const session = e.detail && e.detail.session;
  if (!session) return;
  setupRoleHeader(session);
  loadRemoteScores();
});

renderExamCards();
</script>
<script src="./assets/portal-config.js"></script>
<script src="./assets/portal-auth.js"></script>
</body>
</html>
"""


def build_index_html(exams):
    exams_json = json.dumps(exams, indent=2)
    counts = {
        "all": len(exams),
        "njsla-math": sum(1 for e in exams if e["category"] == "njsla-math"),
        "njsla-ela": sum(1 for e in exams if e["category"] == "njsla-ela"),
        "perennial": sum(1 for e in exams if e["category"] == "perennial"),
        "cml": sum(1 for e in exams if e["category"] == "cml"),
    }
    return (
        INDEX_HTML_TEMPLATE
        .replace("__LOCK_STYLE_TAG__", LOCK_STYLE_TAG)
        .replace("__EXAMS_JSON__", exams_json)
        .replace("__COUNT_ALL__", str(counts["all"]))
        .replace("__COUNT_NJSLA_MATH__", str(counts["njsla-math"]))
        .replace("__COUNT_NJSLA_ELA__", str(counts["njsla-ela"]))
        .replace("__COUNT_PERENNIAL__", str(counts["perennial"]))
        .replace("__COUNT_CML__", str(counts["cml"]))
    )


def main():
    exams, injected_count = collect_exams()
    out_path = ROOT / "index.html"
    out_path.write_text(build_index_html(exams), encoding="utf-8")
    print(f"Updated {out_path} with {len(exams)} exams (injected auth/tracker into {injected_count} exam file(s)).")


if __name__ == "__main__":
    main()
