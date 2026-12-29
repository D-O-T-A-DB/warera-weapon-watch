# Weapon market watcher — runbook for the standing poller

Page (public, no login): https://d-o-t-a-db.github.io/warera-weapon-watch/
Repo: https://github.com/D-O-T-A-DB/warera-weapon-watch
Todo: todo-01MB11CTDJN05YZJQDR3EZ3QFH

## What this is

A watcher for the WarEra weapon market. Every poll reads the live offers for the six weapon codes
(knife, gun, rifle, sniper, tank, jet), keeps the 20 cheapest of each, and publishes them with the
previous poll's lowest price per weapon and per offer. The page compares against those numbers using
the margin the player types, and lists everything that became cheaper by at least that margin.

- Page lives on the `main` branch (GitHub Pages), data lives on the `data` branch (`data.json`).
- Nothing on the page needs a login. All the game reading happens on our side, from the logged-in
  session in the cloud browser.
- Weapons only. Armour and the goods market are deliberately out of scope.

## Files (all in this repo, no secrets in any of them)

- `poll.js` — runs inside the game tab; returns a compact JSON snapshot.
- `update.py` — merges a snapshot into `data.json` and pushes it to the `data` branch.
- `RUNBOOK.md` — this file.

Fetch them into the workspace box at the start of a run:

```
mkdir -p /workspace/warera-watch && cd /workspace/warera-watch
curl -sO https://raw.githubusercontent.com/D-O-T-A-DB/warera-weapon-watch/main/poll.js
curl -sO https://raw.githubusercontent.com/D-O-T-A-DB/warera-weapon-watch/main/update.py
```

## One poll (about 40 seconds)

1. **GitHub token.** `update.py` reads it from `/workspace/warera-watch/.ghtoken` (chmod 600).
   If that file is missing or the push returns 401, mint a new token — see "GitHub access" below.
   Never print the token, never put it in a message.
2. **Open the game.** Acquire a lease on the WarEra config and land on the app:
   ```
   tools cloud_browser_scheduler acquire --config config-b \
     --task-description='weapon market poll' --url 'https://app.warera.io/market' --json
   ```
   Note the `lease_id` and `tab_id`. Wait a few seconds so the app finishes loading.
3. **Read the market.** The poll script has to be in the tools box. If `/tmp/poll.js` is missing,
   write the text of `/workspace/warera-watch/poll.js` (read it with `cat` in the workspace box)
   into `/tmp/poll.js` first. Then:
   ```
   tools cloud_browser execute-js --lease-id <L> --tab-id <T> \
     --script "$(cat /tmp/poll.js)" --json > /tmp/raw.json
   jq -r .content /tmp/raw.json > /tmp/offers.json
   ```
   Check it parses and that `t` is today. A 401 or an empty `w` means the game session died:
   stop and report, do not try to sign in.
4. **Publish.**
   ```
   tools workspace put --path /tmp/offers.json
   ```
   then in the workspace box:
   ```
   cd /workspace/warera-watch && python3 update.py /tmp/offers.json
   ```
   It prints one line per weapon: current lowest price and the change since the last poll.
5. **Close the lease.**
   ```
   tools cloud_browser report --lease-id <L> --website warera.io --outcome success --did found
   tools cloud_browser_scheduler release --lease-id <L>
   ```

## Cadence

Every 10 minutes, 08:00–24:00 Cairo time. Not 5 minutes: each poll is a browser session on the
player's account, and 5-minute polling is roughly 288 sessions a day.

## GitHub access for a brand-new agent

The GitHub account is `D-O-T-A-DB`. Its login is in the Vault as **"GitHub D-O-T-A"** (kind: login,
site: github.com).

1. `tools cloud_browser guidance --url https://github.com` — the config with the saved session is
   listed as signed in. Right now that is the one that shows "signed in, checked just now".
2. Acquire a lease on that config with `--save-cookies` and open
   `https://github.com/settings/tokens/new`.
3. If the session is gone, sign in with the vault login (`tools vault fill` on the sign-in form;
   the password stays in the vault, you never see it).
4. On the token page: note `instinct weapon-watch poller <date>`, keep the 30-day expiry, tick only
   **public_repo**, click Generate token, and read the value from the page.
5. Write it to `/workspace/warera-watch/.ghtoken` with `chmod 600` and use it from there. Never put
   it in a message or in a file in the repo.
6. When a token expires, mint a new one the same way and overwrite the file. Delete the old one from
   https://github.com/settings/tokens.

## What else a new agent needs

- **The WarEra session.** There is no password on file for the game account (`TheRichestGuy`); the
  only credential is the saved login inside the cloud browser on the WarEra config. If that session
  is gone, the poller cannot recover on its own — report it to main. The Vault's "WarEra API key" and
  "WarEra API token" items are **not** used by this poller and cannot replace the browser session.
- **The account level.** The account reads the market fine at level 2; the market page is open to it.
  No in-game purchase or offer creation is ever done by the poller.
- **Nothing manual per poll.** No user action is needed once the token file exists.

## Failure modes

- `itemOffer.getItemOffers` changes shape: the snapshot returns per-code `err` entries, and
  `update.py` keeps the previous snapshot for that code instead of wiping it. Report the change.
- Push conflict (422): `update.py` reads the current sha each run; if it still fails, re-run once.
- GitHub Pages caches the HTML for about 10 minutes, so page-code changes need a reload. The data
  itself is fetched fresh from the API on every page load.
- Seller names resolve 14 per poll (the game answers one name per request); the map fills in over
  the first few polls and is stored in `data.json` under `users`.
