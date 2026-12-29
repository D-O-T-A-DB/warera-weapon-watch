#!/usr/bin/env python3
"""Publish one weapon code's price picture to the data branch of the public repo.

usage: update.py /tmp/offers.json
The snapshot is for a single code (poll.js rotates codes). Other codes keep their last sweep.
The GitHub token is read from .ghtoken next to this script (never printed).
"""
import json, os, sys, base64, urllib.request, urllib.error

REPO = "D-O-T-A-DB/warera-weapon-watch"
HERE = os.path.dirname(os.path.abspath(__file__))
API = "https://api.github.com"


def gh(path, method="GET", body=None):
    tok = open(os.path.join(HERE, ".ghtoken")).read().strip()
    req = urllib.request.Request(API + path, method=method)
    req.add_header("Authorization", "Bearer " + tok)
    req.add_header("Accept", "application/vnd.github+json")
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, data, timeout=45) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        return {"__error": e.code, "body": e.read().decode()[:400]}


def main():
    snap = json.load(open(sys.argv[1]))
    code = snap.get("code")
    if not code:
        print("snapshot has no code")
        return 1
    if snap.get("err") or not snap.get("sets"):
        print("no sets in snapshot for", code, "-", snap.get("err"))
        return 1

    cur, sha = {}, None
    r = gh(f"/repos/{REPO}/contents/data.json?ref=data")
    if "__error" not in r:
        sha = r.get("sha")
        try:
            cur = json.loads(base64.b64decode(r["content"]).decode())
        except Exception:
            cur = {}

    out = {"updated": snap.get("t"), "weapons": dict(cur.get("weapons") or {})}
    sets = [s for s in (snap.get("sets") or []) if s.get("next") is not None and s["next"] > s["min"]]
    out["weapons"][code] = {
        "t": snap.get("t"),
        "total": snap.get("total"),
        "done": bool(snap.get("done")),
        "sets": sets,
    }

    body = {
        "message": f"levels {code} {out['updated']}",
        "content": base64.b64encode(json.dumps(out, ensure_ascii=False, separators=(",", ":")).encode()).decode(),
        "branch": "data",
    }
    if sha:
        body["sha"] = sha
    res = gh(f"/repos/{REPO}/contents/data.json", "PUT", body)
    if "__error" in res:
        print("PUSH FAILED", res["__error"], res["body"])
        return 1

    sets = out["weapons"][code]["sets"] or [{"a":0,"c":0,"min":0,"n":0,"next":None,"max":0,"cnt":0}]
    best = max(sets, key=lambda s: ((s["next"] - s["min"]) / s["next"] * 100) if s.get("next") else -1)
    gap = ((best["next"] - best["min"]) / best["next"] * 100) if best.get("next") else 0
    print(f"pushed {code} {out['updated']} | {len(sets)} stat sets, {snap.get('total')} offers, "
          f"full={bool(snap.get('done'))} | widest gap a{best['a']} c{best['c']}: {best['min']} x{best['n']} vs {best['next']} = {gap:.1f}%")
    return 0


if __name__ == "__main__":
    sys.exit(main())
