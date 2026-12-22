# Grade 4 Practice Exams Hub (NJSLA • Perennial Math • Continental Math)

Self-contained, interactive HTML practice exams for Grade 4 Mathematics and English Language Arts (ELA), optimized for desktop, iPad, and mobile browsers.

## Exam Tracks

- **`NJSLA/<YYYY-MM-DD>/`** — Grade 4 NJSLA Mathematics Challenge Exams (15 questions across all 5 NJSLS-Math domains with SVG visuals) & Grade 4 NJSLA ELA Full Unit / Writing Exams (Literary & Informational passages, conventions, and extended writing tasks with rubrics & model responses).
- **`perennialmath/<YYYY-MM-DD>/`** — Perennial Math Rookie Division (Grades 3–4) Individual (15 questions / 30 min) and Monthly (6 questions / 30 min) competition tests referencing the strategy decks in `PerinnialMathSample/`.
- **`continental-mathematics/<YYYY-MM-DD>/`** — Continental Mathematics League (CML) Grade 4 Euclidean (`E4`) and Pythagorean (`P4`) Meet exams (6-question / 30-min meets and 12-question combined meets).

## Generating New Exams from Antigravity (Desktop or Mobile)

This repository includes a built-in workspace skill at `.agents/skills/generate-exam/SKILL.md`. From **Antigravity Mobile** or Desktop, run `/generate-exam` or ask in plain English:

- *"Generate NJSLA math and ELA for today"*
- *"Generate 6 questions for Continental Math today"*
- *"Generate a 15-question Perennial Math paper for today"*

The skill creates the new dated exam HTML, verifies every math answer and JavaScript block programmatically, and updates `index.html` automatically.
