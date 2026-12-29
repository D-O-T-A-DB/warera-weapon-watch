#!/usr/bin/env python3
"""Publish a full-market sweep to the data branch of the public repo.

usage: update.py /tmp/sweep.json
Snapshot shape: {"t","codes":{code:{"pages","total","done","sets":[[a,c,min,n,next,max],...]}},"aborted","todo"}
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
        with urllib.request.urlopen(req, data, timeout=60) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        return {"__error": e.code, "body": e.read().decode()[:400]}


def main():
    snap = json.load(open(sys.argv[1]))
    codes_in = snap.get("codes") or {}
    if not codes_in:
        print("empty sweep, nothing pushed")
        return 1

    cur, sha = {}, None
    r = gh(f"/repos/{REPO}/contents/data.json?ref=data")
    if "__error" not in r:
        sha = r.get("sha")
        try:
            cur = json.loads(base64.b64decode(r["content"]).decode())
        except Exception:
            cur = {}

    out = {
        "updated": snap.get("t"),
        "codes": dict(cur.get("codes") or {}),
        "log": list(cur.get("log") or []),
    }
    requests = 0
    for code, w in codes_in.items():
        sets = [s for s in (w.get("sets") or []) if len(s) >= 6 and s[4] is not None and s[4] > s[2]]
        out["codes"][code] = {
            "t": snap.get("t"),
            "pages": w.get("pages"),
            "total": w.get("total"),
            "done": bool(w.get("done")),
            "sets": sets,
        }
        requests += int(w.get("pages") or 0)

    entry = {
        "t": snap.get("t"),
        "codes": len(codes_in),
        "requests": requests,
        "offers": sum(int((w.get("total") or 0)) for w in codes_in.values()),
        "aborted": snap.get("aborted"),
        "todo": len(snap.get("todo") or []),
    }
    out["log"] = (out["log"] + [entry])[-60:]

    body = {
        "message": "sweep " + str(out["updated"]),
        "content": base64.b64encode(json.dumps(out, ensure_ascii=False, separators=(",", ":")).encode()).decode(),
        "branch": "data",
    }
    if sha:
        body["sha"] = sha
    res = gh(f"/repos/{REPO}/contents/data.json", "PUT", body)
    if "__error" in res:
        print("PUSH FAILED", res["__error"], res["body"])
        return 1

    print(f"pushed {entry['codes']} codes, {entry['offers']} offers, {entry['requests']} requests, "
          f"aborted={entry['aborted']}, leftover={entry['todo']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
