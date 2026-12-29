#!/usr/bin/env python3
"""Merge a browser snapshot into the published data.json and push it to GitHub.

usage: update.py /tmp/offers.json
Reads the token from .ghtoken next to this script (never printed).
"""
import json, os, sys, base64, urllib.request, urllib.error, datetime

REPO = "D-O-T-A-DB/warera-weapon-watch"
HERE = os.path.dirname(os.path.abspath(__file__))
TOK = open(os.path.join(HERE, ".ghtoken")).read().strip()
API = "https://api.github.com"


def gh(path, method="GET", body=None):
    req = urllib.request.Request(API + path, method=method)
    req.add_header("Authorization", "Bearer " + TOK)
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


def load_current():
    r = gh(f"/repos/{REPO}/contents/data.json?ref=data")
    if "__error" in r:
        return {}, None
    try:
        raw = base64.b64decode(r["content"]).decode()
        return json.loads(raw), r.get("sha")
    except Exception:
        return {}, r.get("sha")


def main():
    snap_path = sys.argv[1]
    snap = json.load(open(snap_path))
    cur, sha = load_current()

    old_w = (cur or {}).get("weapons", {}) or {}
    users = dict((cur or {}).get("users", {}) or {})
    users.update(snap.get("u", {}) or {})

    weapons = {}
    for code, w in (snap.get("w") or {}).items():
        if "err" in w:
            # keep the previous snapshot for this code rather than losing it
            if code in old_w:
                weapons[code] = old_w[code]
            continue
        offers = []
        for row in w.get("offers", []):
            oid, price, atk, crit, state, uid = row
            offers.append({"id": oid, "p": price, "a": atk, "c": crit, "s": state, "uid": uid})
        old = old_w.get(code) or {}
        # previous price per offer, from the last published snapshot
        prev_prices = {o["id"]: o["p"] for o in old.get("offers", []) if isinstance(o, dict)}
        for o in offers:
            if o["id"] in prev_prices and prev_prices[o["id"]] is not None:
                o["pp"] = prev_prices[o["id"]]
        weapons[code] = {
            "low": w.get("low"),
            "plow": old.get("low"),
            "offers": offers,
        }

    out = {
        "updated": snap.get("t") or datetime.datetime.utcnow().isoformat() + "Z",
        "prev": (cur or {}).get("updated"),
        "weapons": weapons,
        "users": users,
    }

    payload = json.dumps(out, ensure_ascii=False, separators=(",", ":")).encode()
    body = {
        "message": "poll " + out["updated"],
        "content": base64.b64encode(payload).decode(),
        "branch": "data",
    }
    if sha:
        body["sha"] = sha
    res = gh(f"/repos/{REPO}/contents/data.json", "PUT", body)
    if "__error" in res:
        print("PUSH FAILED", res["__error"], res["body"])
        return 1

    lines = []
    for code in ["knife", "gun", "rifle", "sniper", "tank", "jet"]:
        w = weapons.get(code) or {}
        low, plow = w.get("low"), w.get("plow")
        d = ""
        if low is not None and plow:
            pct = (plow - low) / plow * 100
            d = f" ({pct:+.2f}%)"
        lines.append(f"{code}={low}{d}")
    print("pushed", out["updated"], "|", ", ".join(lines), "| bytes", len(payload))
    return 0


if __name__ == "__main__":
    sys.exit(main())
