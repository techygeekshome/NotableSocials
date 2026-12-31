"""Checks people.csv, then writes the lists into README.md. Run it after every change: python build.py"""
import csv, re

PATTERNS = {"instagram": r"[\w.]{1,30}", "x": r"\w{1,15}", "tiktok": r"[\w.]{1,24}", "youtube": r"UC[\w-]{22}", "facebook": r"[\w.%-]+",
            "threads": r"[\w.]{1,30}", "bluesky": r"[a-zA-Z0-9-]+(\.[a-zA-Z0-9-]+)+", "pinterest": r"[\w.-]{1,30}", "truthsocial": r"\w{1,30}", "wikidata": r"Q\d+"}


def main():
    rows = list(csv.DictReader(open("people.csv", encoding="utf-8")))
    problems = [f"{r['name']}: bad {k} {r[k]!r}" for r in rows for k, p in PATTERNS.items() if r[k] and not re.fullmatch(p, r[k])]
    problems += [f"{r['name']}: comma or quote in a value" for r in rows if any(c in v for v in r.values() for c in ',"\n')]
    problems += [f"{r['name']}: missing name, group, Wikidata ID or any account" for r in rows
                 if not (r["name"] and r["group"] and r["wikidata"] and any(r[k] for k in PATTERNS if k != "wikidata"))]
    for k in PATTERNS:
        seen = {}
        for r in rows:
            if r[k] and seen.setdefault(r[k].lower(), r["name"]) != r["name"]:
                problems.append(f"{k} {r[k]} is on both {seen[r[k].lower()]} and {r['name']}")
    if problems:
        raise SystemExit("\n".join(problems))

    SITES = {"instagram": ("Instagram", "https://www.instagram.com/{}/"), "x": ("X", "https://x.com/{}"), "tiktok": ("TikTok", "https://www.tiktok.com/@{}"),
             "youtube": ("YouTube", "https://www.youtube.com/channel/{}"), "facebook": ("Facebook", "https://www.facebook.com/{}"),
             "threads": ("Threads", "https://www.threads.com/@{}"), "bluesky": ("Bluesky", "https://bsky.app/profile/{}"), "pinterest": ("Pinterest", "https://www.pinterest.com/{}/"),
             "truthsocial": ("Truth Social", "https://truthsocial.com/@{}")}
    groups = sorted({r["group"] for r in rows}, key=lambda g: (g == "Other", g))
    out = [f"**{len(rows)} listings.** Jump to: " + " · ".join(f"[{g}](#{g.lower().replace(' ', '-')}) ({sum(r['group'] == g for r in rows)})" for g in groups)]
    for g in groups:
        out += [f"\n## {g}\n", "| Name | " + " | ".join(n for n, _ in SITES.values()) + " |", "|---" * (len(SITES) + 1) + "|"]
        for r in rows:
            if r["group"] == g:
                # YouTube and some Facebook values are ID codes, so show a word instead.
                cells = [f"[{'Channel' if k == 'youtube' else 'Page' if r[k].isdigit() else r[k].replace('_', chr(92) + '_')}]({url.format(r[k])})" if r[k] else "" for k, (_, url) in SITES.items()]
                out.append(f"| {r['name']} | " + " | ".join(cells) + " |")
    readme = open("README.md", encoding="utf-8").read()
    head, rest = readme.split("<!-- list start -->")
    tail = rest.split("<!-- list end -->")[1]
    open("README.md", "w", encoding="utf-8", newline="\n").write(head + "<!-- list start -->\n" + "\n".join(out) + "\n<!-- list end -->" + tail)
    print(len(rows), "listings, no problems, README.md updated")


if __name__ == "__main__":
    main()
