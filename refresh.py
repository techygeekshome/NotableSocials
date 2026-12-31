"""Updates people.csv from Wikidata, then rebuilds README.md. GitHub runs it every week; by hand: python refresh.py

Anyone can edit Wikidata, so a change waits in pending.json and is only used if Wikidata still says the same at
least WAIT_DAYS later. Handles with an instagram_source were checked by hand and are never touched."""
import csv, datetime, json, re, time, urllib.parse, urllib.request
import build

PROPS = {"instagram": "P2003", "x": "P2002", "tiktok": "P7085", "youtube": "P2397", "facebook": "P2013",
         "threads": "P11892", "bluesky": "P12361", "pinterest": "P3836", "truthsocial": "P10858"}
WAIT_DAYS = 6
LEAVE_OUT = {"izone.official12", "audi_f1stars",  # not the official account of the entry Wikidata puts it on
             "ucewtp2ohp1qgd0mdxzon8xw", "ucdtl5zqzu2bp_cff_gjpx-q", "uc0gpunoyhu44as3-nxys7rg"}  # YouTube's automatic "Topic" channels
MAX_CHANGES = 60  # more than this in one week means something is wrong, so publish nothing


def claims_for(ids):
    out = {}
    for i in range(0, len(ids), 50):
        url = "https://www.wikidata.org/w/api.php?" + urllib.parse.urlencode(
            {"action": "wbgetentities", "props": "claims", "ids": "|".join(ids[i:i+50]), "format": "json", "formatversion": 2})
        for attempt in range(6):
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "social-accounts-refresh/1.0"})
                data = json.load(urllib.request.urlopen(req, timeout=60))
                if "error" not in data:
                    break
                err = data["error"]
            except OSError as e:
                err = e
            time.sleep(10 * (attempt + 1))
        else:
            raise SystemExit(f"Wikidata did not answer, nothing changed: {err}")
        for key, e in data["entities"].items():
            if "claims" in e:
                out[e.get("redirects", {}).get("from", key)] = e["claims"]
        time.sleep(0.5)
    return out


def values(claims, prop):
    """Current values only: skip deprecated or ended ones, preferred rank first."""
    out = [c for c in claims.get(prop, []) if c["rank"] != "deprecated" and "P582" not in c.get("qualifiers", {})
           and c["mainsnak"]["snaktype"] == "value"]
    return [c["mainsnak"]["datavalue"]["value"] for c in sorted(out, key=lambda c: c["rank"] != "preferred")]


def differences(row, claims):
    """What Wikidata now says differently about one person. An empty value means take the account out."""
    if any(c["rank"] != "deprecated" for c in claims.get("P570", [])):
        return {"died": "yes"}
    out = {}
    for k, prop in PROPS.items():
        if k == "instagram" and row["instagram_source"]:
            continue
        found = list({v.lower(): v for v in values(claims, prop) if re.fullmatch(build.PATTERNS[k], v) and v.lower() not in LEAVE_OUT}.values())
        if k == "threads" and row["instagram"]:  # Threads uses the Instagram username, so a different one is out of date
            found = [v for v in found if v.lower() == row["instagram"].lower()]
        if row[k].lower() in [v.lower() for v in found]:
            continue
        new = found[0] if len(found) == 1 or found and k == "youtube" else ""  # several and no way to tell: leave it out
        if new != row[k]:
            out[k] = new
    return out


def drop_shared(diffs, rows):
    """Leave out an account that more than one person points to: it belongs to their band or team, not to them."""
    users = {}
    for r in rows:
        for k in PROPS:
            for v in (r[k], diffs.get(f"{r['wikidata']} {k}")):
                if v:
                    users.setdefault((k, v.lower()), set()).add(r["wikidata"])
    return {key: v for key, v in diffs.items() if len(users.get((key.split()[1], v.lower()), ())) < 2}


def settle(diffs, waiting, today):
    """Split differences into those seen long enough ago to use, and those still waiting."""
    ready, still = {}, {}
    for key, value in diffs.items():
        old = waiting.get(key)
        since = old["since"] if old and old["value"] == value else today.isoformat()
        if (today - datetime.date.fromisoformat(since)).days >= WAIT_DAYS:
            ready[key] = value
        else:
            still[key] = {"value": value, "since": since}
    return ready, still


def main():
    today = datetime.date.today()
    rows = list(csv.DictReader(open("people.csv", encoding="utf-8")))
    fields = list(rows[0])
    waiting = json.load(open("pending.json", encoding="utf-8"))["waiting"]
    claims = claims_for([r["wikidata"] for r in rows])
    diffs = {}
    for r in rows:
        if r["wikidata"] not in claims:
            print("no longer on Wikidata, left as it is:", r["name"])
            continue
        diffs.update({f"{r['wikidata']} {k}": v for k, v in differences(r, claims[r["wikidata"]]).items()})
    ready, still = settle(drop_shared(diffs, rows), waiting, today)
    if len(ready) > MAX_CHANGES:
        raise SystemExit(f"{len(ready)} changes at once looks wrong, nothing changed")

    keep = []
    for r in rows:
        for k in PROPS:
            key = f"{r['wikidata']} {k}"
            if key in ready:
                print(f"{r['name']}: {k} {r[k] or '(none)'} -> {ready[key] or '(none)'}")
                r[k] = ready[key]
        if f"{r['wikidata']} died" in ready or not any(r[k] for k in PROPS):
            print("removed:", r["name"])
        else:
            keep.append(r)
    with open("people.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fields, lineterminator="\n")
        w.writeheader()
        w.writerows(keep)
    with open("pending.json", "w", newline="\n", encoding="utf-8") as f:
        json.dump({"last_checked": today.isoformat(), "waiting": still}, f, indent=1, ensure_ascii=False)
        f.write("\n")
    print(len(ready), "changes made,", len(still), "waiting for a second look")
    build.main()


def self_check():
    claim = lambda v, rank="normal", **q: {"rank": rank, "qualifiers": q, "mainsnak": {"snaktype": "value", "datavalue": {"value": v}}}
    row = {**dict.fromkeys(PROPS, ""), "instagram": "a", "instagram_source": ""}
    assert differences(row, {"P2003": [claim("A")]}) == {}
    assert differences(row, {"P2003": [claim("b")], "P2002": [claim("bad handle!")]}) == {"instagram": "b"}
    assert differences(row, {"P2003": [claim("b"), claim("c")]}) == {"instagram": ""}
    assert differences(row, {"P2003": [claim("a", P582=[1]), claim("b")]}) == {"instagram": "b"}
    assert differences({**row, "instagram_source": "https://example.com"}, {"P2003": [claim("b")]}) == {}
    assert differences(row, {"P2003": [claim("a")], "P11892": [claim("a")]}) == {"threads": "a"}
    assert differences(row, {"P2003": [claim("a")], "P11892": [claim("old")]}) == {}
    assert differences(row, {"P2003": [claim("a")], "P2002": [claim("izone.official12")]}) == {}
    assert differences(row, {"P570": [claim("x")]}) == {"died": "yes"}
    two = [{**row, "wikidata": "Q1"}, {**row, "wikidata": "Q2", "instagram": "b", "x": "band"}]
    assert drop_shared({"Q1 x": "Band", "Q1 tiktok": "me", "Q2 instagram": "", "Q1 died": "yes"}, two) == {"Q1 tiktok": "me", "Q2 instagram": "", "Q1 died": "yes"}
    day = datetime.date(2026, 1, 8)
    assert settle({"k": "b"}, {}, day) == ({}, {"k": {"value": "b", "since": "2026-01-08"}})
    assert settle({"k": "b"}, {"k": {"value": "b", "since": "2026-01-01"}}, day) == ({"k": "b"}, {})
    assert settle({"k": "c"}, {"k": {"value": "b", "since": "2026-01-01"}}, day)[0] == {}


if __name__ == "__main__":
    self_check()
    main()
