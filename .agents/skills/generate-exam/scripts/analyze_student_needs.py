#!/usr/bin/env python3
"""Analyzes a student's Google Sheet exam results for a single track (independent per track)
and emits a 60% Full-Curriculum / 40% Weak-Area adaptive question blueprint for generate-exam."""

import argparse
import json
import math
import pathlib
import re
import shutil
import subprocess
import sys
from collections import defaultdict

ROOT = pathlib.Path(__file__).resolve().parents[4]
CONFIG_JS = ROOT / "assets" / "portal-config.js"
GSHEETS_BIN_CANDIDATES = [
    shutil.which("gsheets"),
    "/opt/antigravity/bin/gsheets",
    "/opt/antigravity/plugins/gsheets/skills/gsheets/scripts/gsheets",
]

MASTERY_THRESHOLD = 0.88  # Domains below 88% accuracy qualify for the 40% weak-area boost
WEAK_RATIO = 0.40         # 40% weak areas / 60% full-curriculum review

TRACK_SPECS = {
    "njsla-math": {
        "sheet_track": "NJSLA Math",
        "default_questions": 15,
        "has_essay": False,
        "buckets": [
            ("Operations & Algebraic Thinking", 3.0),
            ("Number & Operations in Base Ten", 4.0),
            ("Number & Operations — Fractions", 4.0),
            ("Measurement & Data", 3.0),
            ("Geometry", 1.0),
        ],
    },
    "njsla-ela": {
        "sheet_track": "NJSLA ELA",
        "default_questions": 7,
        "has_essay": True,
        "buckets": [
            ("Reading Literature (RL.4)", 2.0),
            ("Reading Informational Text (RI.4)", 2.0),
            ("Vocabulary & Word Parts (L.4.4–5)", 1.0),
            ("Language, Grammar & Revising (L.4.1–3)", 1.0),
        ],
        "essay_genres": [
            "Narrative Continuation (W.4.3)",
            "Research Simulation (RI.4.9 / W.4.2)",
            "Opinion Essay (W.4.1)",
        ],
    },
    "perennial": {
        "sheet_track": "Perennial Math",
        "default_questions": 15,
        "has_essay": False,
        "buckets": [
            ("Acting it Out & Working Backwards", 2.5),
            ("Area, Perimeter & Geometry", 2.5),
            ("Calendar Questions (Mod 7)", 2.0),
            ("Consecutive Numbers & Averages", 2.0),
            ("Draw a Picture & Fractions", 2.0),
            ("Logic & Deduction", 2.0),
            ("Multiples, Factors & Remainders", 2.0),
        ],
    },
    "cml": {
        "sheet_track": "Continental Math",
        "default_questions": 6,
        "has_essay": False,
        "buckets": [
            ("Inverse Operations, Custom Symbols & Algebra", 1.0),
            ("Number Theory, Digits & Cryptarithms", 1.0),
            ("Rates, Catch-Up & Interval Logic", 1.0),
            ("Overlapping Sets & Deductive Logic", 1.0),
            ("Spatial Counting & Geometry", 1.0),
            ("Combinatorics, Paths & Counting", 1.0),
        ],
    },
}


def normalize_track_arg(raw: str) -> str:
    s = raw.strip().lower().replace("_", "-")
    if s in ("njsla-math", "math", "njsla"):
        return "njsla-math"
    if s in ("njsla-ela", "ela", "reading", "writing"):
        return "njsla-ela"
    if s in ("perennial", "perennialmath", "perennial-math"):
        return "perennial"
    if s in ("cml", "continental", "continental-math", "continental-mathematics"):
        return "cml"
    raise ValueError(f"Unknown track '{raw}'. Choose from: njsla-math, njsla-ela, perennial, cml.")


def map_domain_to_bucket(track_key: str, raw_domain: str, raw_standard: str = "") -> str:
    d = (raw_domain or "").strip()
    dl = d.lower()
    sl = (raw_standard or "").strip().lower()

    if track_key == "njsla-math":
        if "operation" in dl and "algebra" in dl or "4.oa" in sl:
            return "Operations & Algebraic Thinking"
        if "base ten" in dl or "4.nbt" in sl:
            return "Number & Operations in Base Ten"
        if "fraction" in dl or "4.nf" in sl:
            return "Number & Operations — Fractions"
        if "measurement" in dl or "data" in dl or "4.md" in sl:
            return "Measurement & Data"
        if "geometry" in dl or "4.g" in sl:
            return "Geometry"
        return "Operations & Algebraic Thinking"

    if track_key == "njsla-ela":
        if "vocab" in dl or "word part" in dl or "l.4.4" in sl or "l.4.5" in sl or "l.4.6" in sl:
            return "Vocabulary & Word Parts (L.4.4–5)"
        if (
            "language" in dl
            or "conventions" in dl
            or "revising" in dl
            or "editing" in dl
            or "punctuation" in dl
            or "linking" in dl
            or "l.4.1" in sl
            or "l.4.2" in sl
            or "l.4.3" in sl
        ):
            return "Language, Grammar & Revising (L.4.1–3)"
        if "informational" in dl or "ri.4" in sl:
            return "Reading Informational Text (RI.4)"
        return "Reading Literature (RL.4)"

    if track_key == "perennial":
        if "area" in dl or "perimeter" in dl or "geometry" in dl:
            return "Area, Perimeter & Geometry"
        if "calendar" in dl:
            return "Calendar Questions (Mod 7)"
        if "consecutive" in dl or "average" in dl or "pattern" in dl:
            return "Consecutive Numbers & Averages"
        if "picture" in dl or "fraction" in dl or "counting" in dl or "combinator" in dl:
            return "Draw a Picture & Fractions"
        if "multiple" in dl or "remainder" in dl or "number theory" in dl:
            return "Multiples, Factors & Remainders"
        if "logic" in dl and "fraction" not in dl:
            return "Logic & Deduction"
        return "Acting it Out & Working Backwards"

    # cml
    if any(k in dl for k in ("custom", "inverse", "balance", "algebra", "age")):
        return "Inverse Operations, Custom Symbols & Algebra"
    if any(k in dl for k in ("digit", "cryptarithm", "number sense", "place value", "remainder", "packaging", "lcm", "time", "average")):
        return "Number Theory, Digits & Cryptarithms"
    if any(k in dl for k in ("rate", "catch-up", "distance", "fencepost", "interval", "money", "coin")):
        return "Rates, Catch-Up & Interval Logic"
    if any(k in dl for k in ("overlap", "venn", "survey", "optimization", "puzzle")) and "geometry" not in dl:
        return "Overlapping Sets & Deductive Logic"
    if any(k in dl for k in ("spatial", "3d", "geometry", "midpoint", "cutting")):
        return "Spatial Counting & Geometry"
    if any(k in dl for k in ("combinator", "path", "flow")):
        return "Combinatorics, Paths & Counting"
    return "Inverse Operations, Custom Symbols & Algebra"


def detect_ela_essay_genre(attempt: dict) -> str:
    blob = " ".join([
        str(attempt.get("examTitle", "")),
        str(attempt.get("essayText", "")),
        json.dumps(attempt.get("domainBreakdown", {})),
    ]).lower()
    if "opinion" in blob or "w.4.1" in blob:
        return "Opinion Essay (W.4.1)"
    if "research" in blob or "informative" in blob or "explanatory" in blob or "w.4.2" in blob or "ri.4.9" in blob:
        return "Research Simulation (RI.4.9 / W.4.2)"
    if "narrative" in blob or "story" in blob or "w.4.3" in blob:
        return "Narrative Continuation (W.4.3)"
    return ""


def get_spreadsheet_id() -> str:
    if not CONFIG_JS.exists():
        return ""
    text = CONFIG_JS.read_text(encoding="utf-8", errors="ignore")
    m = re.search(r'SPREADSHEET_ID\s*:\s*"([^"]+)"', text)
    return m.group(1).strip() if m else ""


def find_gsheets_bin() -> str:
    for c in GSHEETS_BIN_CANDIDATES:
        if c and pathlib.Path(c).exists():
            return c
    return ""


def fetch_attempts_from_sheet(spreadsheet_id: str):
    """Fetches Attempts!A1:T via gsheets CLI if authenticated. Never triggers interactive login."""
    gsheets_bin = find_gsheets_bin()
    if not gsheets_bin or not spreadsheet_id:
        return None, "gsheets_unavailable"

    try:
        st = subprocess.run(
            [gsheets_bin, "auth", "status"],
            capture_output=True,
            text=True,
            timeout=10,
        )
        if st.returncode != 0 or "Logged in" not in (st.stdout + st.stderr):
            return None, "gsheets_not_connected"

        rd = subprocess.run(
            [gsheets_bin, "readonly", "read", spreadsheet_id, "Attempts!A1:T", "--json"],
            capture_output=True,
            text=True,
            timeout=15,
        )
        if rd.returncode != 0:
            return None, f"gsheets_read_error: {rd.stderr.strip()}"

        raw = json.loads(rd.stdout or "[]")
        rows = raw.get("values", raw) if isinstance(raw, dict) else raw
        if not rows or len(rows) <= 1:
            return [], "ok"

        headers = [str(h).strip() for h in rows[0]]
        attempts = []
        for r in rows[1:]:
            if not r or not str(r[0]).strip():
                continue
            item = {}
            for i, col_name in enumerate(headers):
                item[col_name] = r[i] if i < len(r) else ""
            attempts.append(normalize_sheet_row(item))
        return attempts, "ok"
    except Exception as exc:
        return None, f"gsheets_exception: {exc}"


def safe_json(val, default):
    if isinstance(val, (dict, list)):
        return val
    if not val:
        return default
    try:
        return json.loads(str(val))
    except Exception:
        return default


def normalize_sheet_row(row: dict) -> dict:
    return {
        "attemptId": str(row.get("AttemptID", row.get("attemptId", ""))),
        "submittedAt": str(row.get("SubmittedAt", row.get("submittedAt", ""))),
        "username": str(row.get("Username", row.get("username", ""))),
        "displayName": str(row.get("DisplayName", row.get("displayName", ""))),
        "role": str(row.get("Role", row.get("role", "student"))).strip().lower(),
        "track": str(row.get("Track", row.get("track", ""))).strip(),
        "examDate": str(row.get("ExamDate", row.get("examDate", ""))),
        "examTitle": str(row.get("ExamTitle", row.get("examTitle", ""))),
        "examPath": str(row.get("ExamPath", row.get("examPath", ""))),
        "score": float(row.get("Score", row.get("score", 0)) or 0),
        "totalQuestions": float(row.get("TotalQuestions", row.get("totalQuestions", 0)) or 0),
        "percent": float(row.get("Percent", row.get("percent", 0)) or 0),
        "missedQuestions": str(row.get("MissedQuestions", row.get("missedQuestions", ""))),
        "domainBreakdown": safe_json(row.get("DomainBreakdownJSON", row.get("domainBreakdown")), {}),
        "answers": safe_json(row.get("AnswersJSON", row.get("answers")), []),
        "essayText": str(row.get("EssayText", row.get("essayText", ""))),
        "essayRubricScore": (
            None
            if row.get("EssayRubricScore", row.get("essayRubricScore", "")) in ("", None)
            else float(row.get("EssayRubricScore", row.get("essayRubricScore")))
        ),
    }


def largest_remainder_allocate(total_slots: int, weights: dict, floor_one: bool = False) -> dict:
    """Allocates exact integer slots summing to total_slots proportionally to weights."""
    keys = list(weights.keys())
    if total_slots <= 0 or not keys:
        return {k: 0 for k in keys}

    w_sum = sum(max(0.0, float(weights[k])) for k in keys)
    if w_sum <= 0:
        w_sum = float(len(keys))
        eff_weights = {k: 1.0 for k in keys}
    else:
        eff_weights = {k: max(0.0, float(weights[k])) for k in keys}

    quotas = {k: (eff_weights[k] / w_sum) * total_slots for k in keys}
    alloc = {k: int(math.floor(quotas[k])) for k in keys}

    leftover = total_slots - sum(alloc.values())
    ranked = sorted(keys, key=lambda k: (quotas[k] - alloc[k], eff_weights[k]), reverse=True)
    for k in ranked[:leftover]:
        alloc[k] += 1

    if floor_one and total_slots >= len(keys):
        for k in keys:
            if alloc[k] == 0:
                donor = max(keys, key=lambda d: (alloc[d], alloc[d] - quotas[d]))
                if alloc[donor] > 1:
                    alloc[donor] -= 1
                    alloc[k] = 1

    return alloc


def build_adaptive_blueprint(track_key: str, total_questions: int, student: str, all_attempts: list, force_balanced: bool = False) -> dict:
    spec = TRACK_SPECS[track_key]
    sheet_track = spec["sheet_track"]
    has_essay = spec["has_essay"] and total_questions >= 3
    mc_total = (total_questions - 1) if has_essay else total_questions
    bucket_weights = dict(spec["buckets"])
    bucket_names = [b[0] for b in spec["buckets"]]

    # Strictly filter to target student (role=student) AND target track ONLY (independent tracks)
    student_lc = student.strip().lower()
    track_attempts = [
        a for a in all_attempts
        if a.get("role", "student") == "student"
        and (not student_lc or a.get("username", "").strip().lower() == student_lc)
        and a.get("track", "").strip().lower() == sheet_track.lower()
    ]

    # Sort chronological oldest -> newest; apply recency multipliers (newest 3 = 1.5x, next 3 = 1.2x, older = 1.0x)
    n_att = len(track_attempts)
    bucket_stats = {b: {"w_correct": 0.0, "w_total": 0.0, "raw_correct": 0, "raw_total": 0, "missed": 0} for b in bucket_names}
    standard_stats = defaultdict(lambda: {"w_correct": 0.0, "w_total": 0.0, "raw_correct": 0, "raw_total": 0, "bucket": ""})
    recent_misses = []

    for idx, att in enumerate(track_attempts):
        from_end = n_att - 1 - idx
        recency_w = 1.5 if from_end < 3 else (1.2 if from_end < 6 else 1.0)

        ans_list = att.get("answers") or []
        if isinstance(ans_list, list) and len(ans_list) > 0:
            for item in ans_list:
                b_name = map_domain_to_bucket(track_key, item.get("domain", ""), item.get("standard", ""))
                is_ok = bool(item.get("isCorrect"))
                st = bucket_stats[b_name]
                st["w_total"] += recency_w
                st["raw_total"] += 1
                if is_ok:
                    st["w_correct"] += recency_w
                    st["raw_correct"] += 1
                else:
                    st["missed"] += 1
                    recent_misses.append({
                        "examDate": att.get("examDate", ""),
                        "examTitle": att.get("examTitle", ""),
                        "bucket": b_name,
                        "standard": item.get("standard") or item.get("domain") or b_name,
                        "prompt": item.get("prompt", ""),
                        "picked": item.get("picked", ""),
                        "correct": item.get("correct", ""),
                    })

                std_key = (item.get("standard") or item.get("domain") or b_name).strip()
                sst = standard_stats[std_key]
                sst["bucket"] = b_name
                sst["w_total"] += recency_w
                sst["raw_total"] += 1
                if is_ok:
                    sst["w_correct"] += recency_w
                    sst["raw_correct"] += 1
        else:
            # Fallback if only DomainBreakdownJSON was populated
            db = att.get("domainBreakdown") or {}
            for dom_k, d_obj in db.items():
                b_name = map_domain_to_bucket(track_key, dom_k, "")
                c_val = int(d_obj.get("correct", 0) or 0)
                t_val = int(d_obj.get("total", 0) or 0)
                st = bucket_stats[b_name]
                st["w_total"] += recency_w * t_val
                st["w_correct"] += recency_w * c_val
                st["raw_total"] += t_val
                st["raw_correct"] += c_val
                st["missed"] += max(0, t_val - c_val)

    # Summarize bucket accuracies
    domain_summary = []
    weak_weights = {}
    for b in bucket_names:
        st = bucket_stats[b]
        acc = (st["w_correct"] / st["w_total"]) if st["w_total"] > 0 else None
        raw_acc = round((st["raw_correct"] / st["raw_total"]) * 100, 1) if st["raw_total"] > 0 else None
        w_acc_pct = round(acc * 100, 1) if acc is not None else None
        domain_summary.append({
            "bucket": b,
            "attempted": st["raw_total"],
            "correct": st["raw_correct"],
            "raw_accuracy_pct": raw_acc,
            "weighted_accuracy_pct": w_acc_pct,
        })
        if acc is not None and acc < MASTERY_THRESHOLD:
            deficit = (0.92 - acc)
            miss_boost = 1.0 + 0.15 * min(st["missed"], 6)
            weak_weights[b] = deficit * miss_boost

    # Determine mode: Cold start, High mastery, Forced balanced, or 60/40 Adaptive
    if force_balanced:
        mode_used = "balanced_override"
    elif n_att == 0:
        mode_used = "balanced_cold_start"
    elif not weak_weights:
        mode_used = "balanced_high_mastery"
    else:
        mode_used = "adaptive_60_40"

    if mode_used != "adaptive_60_40":
        curriculum_alloc = largest_remainder_allocate(
            mc_total,
            bucket_weights,
            floor_one=(mc_total >= len(bucket_names)),
        )
        weak_alloc = {b: 0 for b in bucket_names}
        final_alloc = dict(curriculum_alloc)
        weak_slots_count = 0
        curriculum_slots_count = mc_total
    else:
        weak_slots_count = int(round(WEAK_RATIO * mc_total))
        curriculum_slots_count = mc_total - weak_slots_count

        curriculum_alloc = largest_remainder_allocate(
            curriculum_slots_count,
            bucket_weights,
            floor_one=(curriculum_slots_count >= len(bucket_names)),
        )
        weak_alloc = {b: 0 for b in bucket_names}
        raw_weak_alloc = largest_remainder_allocate(weak_slots_count, weak_weights, floor_one=False)
        for b, cnt in raw_weak_alloc.items():
            weak_alloc[b] = cnt

        # Cap any single bucket at ceil(55% of mc_total) on multi-question exams so variety stays healthy
        max_per_bucket = max(2, int(math.ceil(0.55 * mc_total)))
        overflow = 0
        for b in bucket_names:
            total_b = curriculum_alloc[b] + weak_alloc[b]
            if total_b > max_per_bucket:
                excess = total_b - max_per_bucket
                weak_alloc[b] -= excess
                overflow += excess

        if overflow > 0:
            eligible = [b for b in bucket_names if (curriculum_alloc[b] + weak_alloc[b]) < max_per_bucket]
            eligible.sort(key=lambda b: weak_weights.get(b, 0.01), reverse=True)
            i = 0
            while overflow > 0 and eligible:
                target_b = eligible[i % len(eligible)]
                if curriculum_alloc[target_b] + weak_alloc[target_b] < max_per_bucket:
                    weak_alloc[target_b] += 1
                    overflow -= 1
                i += 1
                if i > 50:
                    break

        final_alloc = {b: curriculum_alloc[b] + weak_alloc[b] for b in bucket_names}

    # Rank weakest sub-standards/topics for targeted authoring
    priority_standards = []
    for std_k, sst in standard_stats.items():
        if sst["w_total"] <= 0:
            continue
        s_acc = sst["w_correct"] / sst["w_total"]
        if s_acc < MASTERY_THRESHOLD:
            priority_standards.append({
                "standard": std_k,
                "bucket": sst["bucket"],
                "correct": sst["raw_correct"],
                "attempted": sst["raw_total"],
                "weighted_accuracy_pct": round(s_acc * 100, 1),
            })
    priority_standards.sort(key=lambda x: (x["weighted_accuracy_pct"], -x["attempted"]))

    # ELA Extended Writing Task selection (if applicable)
    recommended_essay = None
    if has_essay:
        genre_scores = {g: [] for g in spec["essay_genres"]}
        genre_counts = {g: 0 for g in spec["essay_genres"]}
        for att in track_attempts:
            g = detect_ela_essay_genre(att)
            if g in genre_counts:
                genre_counts[g] += 1
                if att.get("essayRubricScore") is not None:
                    genre_scores[g].append(att["essayRubricScore"])

        if n_att == 0 or force_balanced:
            recommended_essay = {
                "genre": spec["essay_genres"][0],
                "reason": "Rotate sequentially from latest ELA exam (no scored ELA essay history yet).",
            }
        else:
            # Pick lowest average rubric score first, or least practiced genre
            def essay_sort_key(g):
                scores = genre_scores[g]
                avg_s = (sum(scores) / len(scores)) if scores else 12.5
                return (avg_s, genre_counts[g])

            chosen_g = sorted(spec["essay_genres"], key=essay_sort_key)[0]
            scores = genre_scores[chosen_g]
            reason = (
                f"Lowest average rubric score ({round(sum(scores)/len(scores), 1)}/16 across {len(scores)} graded essay(s))."
                if scores
                else f"Least practiced writing task ({genre_counts[chosen_g]} attempt(s) logged)."
            )
            recommended_essay = {"genre": chosen_g, "reason": reason}

    return {
        "student": student,
        "track_key": track_key,
        "sheet_track": sheet_track,
        "track_attempts_analyzed": n_att,
        "mode_used": mode_used,
        "split_policy": "60% full-curriculum / 40% weak-area boost (independent per track)",
        "total_questions": total_questions,
        "mc_questions": mc_total,
        "curriculum_slots_60pct": curriculum_slots_count,
        "weak_focus_slots_40pct": weak_slots_count,
        "allocation": [
            {
                "bucket": b,
                "total_questions": final_alloc[b],
                "curriculum_base": curriculum_alloc[b],
                "weak_area_boost": weak_alloc[b],
            }
            for b in bucket_names
        ],
        "domain_performance": domain_summary,
        "priority_weak_standards": priority_standards[:8],
        "recent_missed_questions_to_remix": list(reversed(recent_misses))[:8],
        "recommended_essay_task": recommended_essay,
    }


def print_human_summary(bp: dict, fetch_status: str):
    print(f"=== Adaptive Exam Blueprint for {bp['student']} ({bp['sheet_track']}) ===")
    print(f"Data Source Status : {fetch_status}")
    print(f"Track Attempts     : {bp['track_attempts_analyzed']} (strictly '{bp['sheet_track']}' only)")
    print(f"Mode Selected      : {bp['mode_used']} ({bp['split_policy']})")
    print(
        f"Question Split     : {bp['mc_questions']} MC total = "
        f"{bp['curriculum_slots_60pct']} full-curriculum (60%) + {bp['weak_focus_slots_40pct']} weak-area boost (40%)"
        + (" + 1 Extended Writing Task" if bp["recommended_essay_task"] else "")
    )
    print("\nDomain / Topic Question Allocation:")
    for row in bp["allocation"]:
        boost_tag = f" (+{row['weak_area_boost']} weak-area boost)" if row["weak_area_boost"] > 0 else ""
        print(f"  - {row['bucket']}: {row['total_questions']} question(s) [base {row['curriculum_base']}{boost_tag}]")

    if bp["priority_weak_standards"]:
        print("\nPriority Weak Standards / Topics to Target in Boosted Slots:")
        for s in bp["priority_weak_standards"]:
            print(f"  - {s['standard']} ({s['bucket']}): {s['correct']}/{s['attempted']} ({s['weighted_accuracy_pct']}% weighted)")

    if bp["recent_missed_questions_to_remix"]:
        print("\nRecent Missed Question Patterns (Author FRESH Cousin Problems — Never Repeat Prompts):")
        for m in bp["recent_missed_questions_to_remix"][:5]:
            print(f"  - [{m['standard']}] {m['prompt'][:110]}... | Picked: {m['picked']} | Correct: {m['correct']}")

    if bp["recommended_essay_task"]:
        e = bp["recommended_essay_task"]
        print(f"\nRecommended Extended Writing Task: {e['genre']} — {e['reason']}")


def main():
    parser = argparse.ArgumentParser(description="Build 60/40 adaptive exam blueprint from student Google Sheet results.")
    parser.add_argument("--track", required=True, help="njsla-math | njsla-ela | perennial | cml")
    parser.add_argument("--questions", type=int, default=0, help="Total questions (defaults to track standard)")
    parser.add_argument("--student", default="Aahan", help="Student username in Google Sheet (default: Aahan)")
    parser.add_argument("--balanced", action="store_true", help="Force 100%% balanced blueprint (ignore weak-area boost)")
    parser.add_argument("--input-json", default="", help="Optional path to mock attempts JSON list for offline testing")
    parser.add_argument("--json", action="store_true", help="Output raw JSON blueprint")
    args = parser.parse_args()

    track_key = normalize_track_arg(args.track)
    total_q = args.questions if args.questions > 0 else TRACK_SPECS[track_key]["default_questions"]

    if args.input_json:
        raw_list = json.loads(pathlib.Path(args.input_json).read_text(encoding="utf-8"))
        attempts = [normalize_sheet_row(r) for r in raw_list]
        fetch_status = f"mock_file ({args.input_json})"
    elif args.balanced:
        attempts = []
        fetch_status = "offline_balanced_override"
    else:
        sid = get_spreadsheet_id()
        attempts, fetch_status = fetch_attempts_from_sheet(sid)
        if attempts is None:
            attempts = []

    bp = build_adaptive_blueprint(
        track_key=track_key,
        total_questions=total_q,
        student=args.student,
        all_attempts=attempts,
        force_balanced=args.balanced,
    )
    bp["fetch_status"] = fetch_status

    if args.json:
        print(json.dumps(bp, indent=2))
    else:
        print_human_summary(bp, fetch_status)


if __name__ == "__main__":
    main()
