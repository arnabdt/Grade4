#!/usr/bin/env python3
"""Scans all Grade 4 exam HTML files and regenerates the root index.html hub."""

import html
import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[4]

TRACKS = [
    ("NJSLA", "NJSLA"),
    ("perennialmath", "Perennial Math"),
    ("continental-mathematics", "Continental Math (CML)"),
]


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
    for track_dir, _ in TRACKS:
        base = ROOT / track_dir
        if not base.exists():
            continue
        for html_file in sorted(base.rglob("*.html")):
            exams.append(extract_metadata(html_file, track_dir))
    exams.sort(key=lambda e: (e["date"], e["path"]), reverse=True)
    return exams


def build_index_html(exams):
    exams_json = json.dumps(exams, indent=2)
    counts = {
        "all": len(exams),
        "njsla-math": sum(1 for e in exams if e["category"] == "njsla-math"),
        "njsla-ela": sum(1 for e in exams if e["category"] == "njsla-ela"),
        "perennial": sum(1 for e in exams if e["category"] == "perennial"),
        "cml": sum(1 for e in exams if e["category"] == "cml"),
    }
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>Grade 4 Practice Exams Hub — NJSLA, Perennial Math &amp; CML</title>
<style>
  :root {{
    --bg: #f4f6fb;
    --surface: #ffffff;
    --border: #dce3ee;
    --text: #0f172a;
    --muted: #5b6b82;
    --radius: 14px;
    --shadow: 0 6px 22px rgba(15, 23, 42, 0.06);
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
    background: var(--bg);
    color: var(--text);
    line-height: 1.5;
  }}
  .hero {{
    background: linear-gradient(135deg, #1e1b4b 0%, #312e81 55%, #0f766e 100%);
    color: #fff;
    padding: 28px 20px 24px;
    box-shadow: 0 4px 18px rgba(15, 23, 42, 0.18);
  }}
  .hero-inner {{
    max-width: 1060px;
    margin: 0 auto;
  }}
  .hero-badge {{
    display: inline-block;
    background: rgba(255, 255, 255, 0.16);
    padding: 4px 11px;
    border-radius: 999px;
    font-size: 12px;
    font-weight: 800;
    letter-spacing: 0.05em;
    text-transform: uppercase;
    margin-bottom: 8px;
  }}
  .hero h1 {{ margin: 0 0 6px; font-size: 24px; font-weight: 800; }}
  .hero p {{ margin: 0; font-size: 14px; color: #e0e7ff; }}

  .container {{ max-width: 1060px; margin: 20px auto 52px; padding: 0 16px; }}

  .toolbar {{
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    align-items: center;
    justify-content: space-between;
    margin-bottom: 18px;
  }}
  .tabs {{ display: flex; flex-wrap: wrap; gap: 8px; }}
  .tab-btn {{
    border: 1.5px solid var(--border);
    background: var(--surface);
    color: var(--text);
    font-weight: 700;
    font-size: 13.5px;
    padding: 8px 14px;
    border-radius: 999px;
    cursor: pointer;
    transition: all 0.15s ease;
  }}
  .tab-btn:hover {{ border-color: #6366f1; }}
  .tab-btn.active {{
    background: #1e1b4b;
    border-color: #1e1b4b;
    color: #fff;
  }}
  .search-input {{
    padding: 9px 14px;
    border: 1.5px solid var(--border);
    border-radius: 999px;
    font-size: 14px;
    min-width: 220px;
    background: var(--surface);
  }}
  @media (max-width: 640px) {{
    .search-input {{ width: 100%; }}
  }}

  .cards-grid {{
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(300px, 1fr));
    gap: 14px;
  }}
  .exam-card {{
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
  }}
  .exam-card:hover {{
    transform: translateY(-2px);
    border-color: #818cf8;
    box-shadow: 0 10px 26px rgba(15, 23, 42, 0.1);
  }}
  .card-top {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    margin-bottom: 10px;
  }}
  .cat-pill {{
    font-size: 11.5px;
    font-weight: 800;
    padding: 4px 10px;
    border-radius: 999px;
    letter-spacing: 0.02em;
  }}
  .date-pill {{
    font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
    font-size: 12px;
    font-weight: 700;
    color: var(--muted);
    background: #f1f5f9;
    padding: 3px 8px;
    border-radius: 6px;
  }}
  .card-title {{
    font-size: 16px;
    font-weight: 700;
    margin: 0 0 12px;
    color: #0f172a;
  }}
  .card-footer {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    font-size: 13px;
    color: var(--muted);
    padding-top: 10px;
    border-top: 1px solid #f1f5f9;
  }}
  .launch-link {{
    font-weight: 800;
    color: #4338ca;
  }}
</style>
</head>
<body>

<header class="hero">
  <div class="hero-inner">
    <div class="hero-badge">Grade 4 • Interactive Practice Portal</div>
    <h1>4th Grade Math &amp; ELA Practice Exams</h1>
    <p>Tap any exam below on iPad, mobile, or desktop — timers, scratchpads, and step-by-step solutions built in.</p>
  </div>
</header>

<main class="container">
  <div class="toolbar">
    <div class="tabs" id="tabs">
      <button class="tab-btn active" data-cat="all" type="button">All ({counts['all']})</button>
      <button class="tab-btn" data-cat="njsla-math" type="button">NJSLA Math ({counts['njsla-math']})</button>
      <button class="tab-btn" data-cat="njsla-ela" type="button">NJSLA ELA ({counts['njsla-ela']})</button>
      <button class="tab-btn" data-cat="perennial" type="button">Perennial Math ({counts['perennial']})</button>
      <button class="tab-btn" data-cat="cml" type="button">Continental Math ({counts['cml']})</button>
    </div>
    <input class="search-input" id="searchInput" type="search" placeholder="Filter by date or title..." />
  </div>

  <div class="cards-grid" id="cardsGrid"></div>
</main>

<script>
const EXAMS = {exams_json};

let activeCat = "all";
let query = "";
const grid = document.getElementById("cardsGrid");
const tabs = document.querySelectorAll(".tab-btn");
const searchInput = document.getElementById("searchInput");

function render() {{
  const q = query.trim().toLowerCase();
  const list = EXAMS.filter(e => {{
    if (activeCat !== "all" && e.category !== activeCat) return false;
    if (!q) return true;
    return e.title.toLowerCase().includes(q) || e.date.includes(q) || e.category_label.toLowerCase().includes(q);
  }});

  if (list.length === 0) {{
    grid.innerHTML = `<div style="grid-column:1/-1; text-align:center; padding:36px; color:#5b6b82;">No matching exams found.</div>`;
    return;
  }}

  grid.innerHTML = list.map(e => `
    <a class="exam-card" href="${{e.path}}">
      <div>
        <div class="card-top">
          <span class="cat-pill" style="background:${{e.soft}}; color:${{e.color}};">${{e.category_label}}</span>
          <span class="date-pill">${{e.date}}</span>
        </div>
        <h2 class="card-title">${{e.title}}</h2>
      </div>
      <div class="card-footer">
        <span>${{e.questions}} Questions${{e.has_essay ? " (incl. Writing)" : ""}}</span>
        <span class="launch-link">Start Exam &rarr;</span>
      </div>
    </a>
  `).join("");
}}

tabs.forEach(btn => {{
  btn.addEventListener("click", () => {{
    activeCat = btn.dataset.cat;
    tabs.forEach(b => b.classList.toggle("active", b === btn));
    render();
  }});
}});

searchInput.addEventListener("input", () => {{
  query = searchInput.value;
  render();
}});

render();
</script>
</body>
</html>
"""


def main():
    exams = collect_exams()
    out_path = ROOT / "index.html"
    out_path.write_text(build_index_html(exams), encoding="utf-8")
    print(f"Updated {out_path} with {len(exams)} exams.")


if __name__ == "__main__":
    main()
