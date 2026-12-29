"""Checks people.csv. Run it before committing a change: python check.py"""
import csv, re

rows = list(csv.DictReader(open("people.csv", encoding="utf-8")))
PATTERNS = {"instagram": r"[\w.]{1,30}", "x": r"\w{1,15}", "tiktok": r"[\w.]{1,24}", "youtube": r"UC[\w-]{22}", "facebook": r"[\w.%-]+", "wikidata": r"Q\d+"}
problems = [f"{r['name']}: bad {k} {r[k]!r}" for r in rows for k, p in PATTERNS.items() if r[k] and not re.fullmatch(p, r[k])]
problems += [f"{r['name']}: comma or quote in a value" for r in rows if any(c in v for v in r.values() for c in ',"\n')]
problems += [f"{r['name']}: missing name, group, Wikidata ID or any account" for r in rows
             if not (r["name"] and r["group"] and r["wikidata"] and any(r[k] for k in list(PATTERNS)[:5]))]
for k in PATTERNS:
    seen = {}
    for r in rows:
        if r[k] and seen.setdefault(r[k].lower(), r["name"]) != r["name"]:
            problems.append(f"{k} {r[k]} is on both {seen[r[k].lower()]} and {r['name']}")
print("\n".join(problems) or f"{len(rows)} people, no problems")
raise SystemExit(bool(problems))
