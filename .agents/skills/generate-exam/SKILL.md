---
name: generate-exam
description: >-
  Use this skill whenever the user asks to generate, create, or build a new Grade 4 practice exam, question paper, test, or problem set in this repository—including NJSLA Math, NJSLA ELA (Reading/Writing), Perennial Math, or Continental Mathematics League (CML)—or invokes /generate-exam from desktop or Antigravity Mobile.
---

# Grade 4 Interactive Exam Generator (`generate-exam`)

Follow this workflow to generate self-contained, interactive Grade 4 `.html` practice exams that match this repository's exact UI, rigor, and directory structure, and keep the root `index.html` dashboard updated for mobile/iPad browsing.

## 1. Parse Request & Defaults

Determine from the user's prompt (only ask if genuinely ambiguous):
1. **Track(s)**:
   - **NJSLA Math** → `NJSLA/<YYYY-MM-DD>/njsla_grade4_math_exam.html` (default **15 questions**, untimed elapsed timer, indigo theme `#4338ca` / `#1e1b4b`).
   - **NJSLA ELA** → `NJSLA/<YYYY-MM-DD>/njsla_grade4_ela_exam.html` (default **7 questions**: 6 Reading/Language multiple-choice with split-pane Literary & Informational passages + 1 Extended Writing Task rotating among Narrative Continuation `W.4.3`, Research Simulation `RI.4.9/W.4.2`, and Opinion `W.4.1`, rose `#be123c` / `#4c0519` or emerald `#0f766e` / `#064e3b` theme).
   - **Perennial Math** → `perennialmath/<YYYY-MM-DD>/perennialmath_grade4_sample_exam_set<N>.html` (or `_6q.html` when 6 questions requested; default **15 questions** / `30:00` target timer, or **6 questions** / `30:00` monthly format, teal theme `#0f766e` / `#0b3b36`). Reference the 7 official strategy PDFs in `PerinnialMathSample/` (*Acting it Out, Area & Perimeter, Calendar Questions, Consecutive Numbers, Draw a Picture, Logic, Multiples*).
   - **Continental Mathematics League (CML)** → `continental-mathematics/<YYYY-MM-DD>/cml_grade4_meet_<N>q.html` (default **6 questions** / `30:00` Official Meet format, or **5 questions** / `25:00`, or **12 questions** E4+P4 Combined with mode switcher, crimson theme `#991b1b` / `#3b0a0a`).
2. **Date Folder**: Use today's local date (`YYYY-MM-DD`). If a file for the same track already exists in today's date folder, do **not** overwrite it—append `_set<N>.html` (e.g., `njsla_grade4_math_exam_set11.html`) so both sets remain accessible.
3. **Set Number & Non-Duplication**: List existing folders under the target track to pick the next sequential Set number, and read the latest 1–2 HTML files in that track both as your **exact HTML/CSS/JS template** and to ensure **zero repeated problems or passages**.

## 2. Authoring Standards

- **Clone Latest Template**: Reuse the exact responsive layout, Question Navigator, Flag for Review, collapsible Scratchpad (or Pre-Writing Graphic Organizer + Writer's Checklist for ELA essays), Final Submit confirmation modal, hidden Answer Key until submit, Domain/Topic performance bars, printable report (`@media print`), and Retake button from the most recent exam in that track.
- **Portal Login Gate & Score Recording Compatibility**: Keep the standard top-level globals (`QUESTIONS`, `answers`, `secondsElapsed`, and `function finalizeExam()`) plus `<style id="g4-lock-style">` in `<head>` and `<script src="../../assets/portal-config.js"></script>` + `<script src="../../assets/portal-auth.js"></script>` before `</body>` so Student/Admin login protection and Google Sheet score recording work automatically (`update_index.py` also verifies and auto-injects these tags if omitted).
- **Grade 4 Rigor & Visuals**:
  - *NJSLA Math*: Cover all 5 Grade 4 NJSLS-Math domains (`4.OA`, `4.NBT`, `4.NF` using Grade 4 denominators `2, 3, 4, 5, 6, 8, 10, 12, 100`, `4.MD`, `4.G`) and embed 3–4 crisp inline `<svg>` diagrams (area models, fractional line plots, protractors/angle splits, composite shapes, symmetry/polygons).
  - *Perennial Math & CML*: Focus on non-routine multi-step heuristics (working backwards, custom symbol operations, overlapping sets/sums, spatial counting, catch-up/meeting rates, remainders/LCM, calendar mod 7, logic grids) with 2–3 clean `<svg>` figures.
  - *NJSLA ELA*: Include original, engaging Grade 4 passages, domain-specific vocabulary/Greek-Latin root items (`L.4.4.B`), grammar/punctuation conventions (`L.4.1–2`), an interactive 16-point 4-criterion NJSLA Rubric (`<select data-rubric>`), and a Level-4 Exemplar Model Response.

## 3. Mandatory Verification & Dashboard Update

Before finishing, run **all three** checks in a single command:

1. **Programmatic Math Proof**: Write a short `python3 -c` assertion check verifying every numerical answer, remainder, fraction, geometry edge/rectangle count, and logic puzzle uniqueness (asserting exact question count).
2. **JavaScript Syntax Check**: Extract the inline `<script>...</script>` block (without `src=`) and run `node --check` on it to guarantee zero syntax or template-literal escaping errors.
3. **Rebuild Protected Mobile/iPad Dashboard (`index.html`) & Auto-Verify Auth Tags**: Run the repository indexer script so the new exam has `portal-config.js`/`portal-auth.js` verified and appears immediately at the top of `index.html`:
   ```bash
   python3 .agents/skills/generate-exam/scripts/update_index.py
   ```

## 4. Commit & Push to GitHub

Unless the user explicitly asks to keep changes local-only, always stage, commit, and push the newly generated exam(s) and updated `index.html` so they go live immediately on GitHub / GitHub Pages for mobile and iPad access:

```bash
git add index.html NJSLA/ perennialmath/ continental-mathematics/
git commit -m "Add <Track> Set <N> (<YYYY-MM-DD>)"
git push origin main
```
