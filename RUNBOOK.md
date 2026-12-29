# Weapon market watcher — runbook for the standing poller

Page (public, no login): https://d-o-t-a-db.github.io/warera-weapon-watch/
Repo: https://github.com/D-O-T-A-DB/warera-weapon-watch
Todo: todo-01MB11CTDJN05YZJQDR3EZ3QFH

## What this is

For every weapon in the WarEra item market (knife, gun, rifle, sniper, tank, jet) the page shows the
market **per exact stat set** — item code plus the exact attack and critical chance, never banded.
Inside each set it shows the price range, the cheapest active price and how many offers sit on it,
the next price up, and the percentage between those two, flagging the ones at or past the margin the
player sets on the page.

The market is big: one weapon code holds several thousand live offers across ~50 stat sets, and the
game only serves 50 offers per request. So one poll fully sweeps **one weapon code** and rotates:
each weapon is refreshed about once an hour.

- Page lives on the `main` branch (GitHub Pages), data lives on the `data` branch (`data.json`).
- Nothing on the page needs a login. All game reading happens on our side.
- Weapons only. Armour and the goods market are out of scope.

## Files (in this repo, no secrets in any of them)

- `poll.js` — runs inside the game tab; sweeps one code and returns the stat-set picture.
- `update.py` — merges that code's picture into `data.json` on the `data` branch and pushes.
- `img/<code>.webp` — the item pictures the page shows.
- `RUNBOOK.md` — this file.

Get them into the tools box at the start of a run (the tools box can fetch URLs, the workspace box
can also `curl` them):

```
tools web_fetch --url https://raw.githubusercontent.com/D-O-T-A-DB/warera-weapon-watch/main/poll.js
```
then write the returned text to `/tmp/poll.js` in the tools box.

## One poll (about 3 minutes)

1. **GitHub token.** `update.py` reads `/workspace/warera-watch/.ghtoken` (chmod 600). Missing or
   401 → mint a new one (see "GitHub access"). Never print it, never put it in a message.
2. **Open the game.**
   ```
   tools cloud_browser_scheduler acquire --config config-b \
     --task-description='weapon market poll' --url 'https://app.warera.io/market' --json
   ```
   Note `lease_id` and `tab_id`, wait a few seconds for the app to load.
3. **Sweep one code.** `poll.js` rotates the code by the clock, so a plain run is fine; to force one,
   prepend `window.__wm_code='rifle';` to the script. A full sweep takes minutes, so run it in the
   background and collect it:
   ```
   tools cloud_browser execute-js --lease-id <L> --tab-id <T> --background \
     --script "$(cat /tmp/poll.js)" --json        # returns a handle
   tools cloud_browser execute-js --lease-id <L> --tab-id <T> --collect-handle <handle> --json
   ```
   Repeat the collect until `status` is `done`, then take `result` as the snapshot
   (`{"t","code","pages","total","done","err","sets":[...]}`) and write it to `/tmp/offers.json`.
   `done:false` means the page cap was hit: still publish it, but the range for that code is a
   lower bound until the next sweep.
4. **Publish.**
   ```
   tools workspace put --path /tmp/offers.json
   ```
   then in the workspace box:
   ```
   cd /workspace/warera-watch && python3 update.py /tmp/offers.json
   ```
   It prints the code, how many stat sets, how many offers, and the widest gap it found.
5. **Close the lease.**
   ```
   tools cloud_browser report --lease-id <L> --website warera.io --outcome success --did found
   tools cloud_browser_scheduler release --lease-id <L>
   ```

## Cadence

Every 10 minutes, 08:00–24:00 Cairo time, one weapon code per poll, so the six rotate through in an
hour. Do not shorten it: each poll is a full sweep of a code (roughly 120 requests) on the player's
account.

## GitHub access for a brand-new agent

Account `D-O-T-A-DB`; its login is in the Vault as **"GitHub D-O-T-A"** (login, site github.com).

1. `tools cloud_browser guidance --url https://github.com` — pick the config marked signed in.
2. Acquire that config with `--save-cookies`, open https://github.com/settings/tokens/new.
3. If the session is gone, sign in with the vault login through the fill flow; the password stays
   in the vault.
4. Note `instinct weapon-watch poller <date>`, 30-day expiry, tick **public_repo** only, generate,
   read the value off the page.
5. Write it to `/workspace/warera-watch/.ghtoken`, `chmod 600`. Never in a message, never in the repo.
6. Rotate by minting a new one and deleting the old from https://github.com/settings/tokens.

## What else a new agent needs

- **The WarEra session.** No password is on file for the game account (`TheRichestGuy`); the only
  credential is the saved login in the cloud browser on the WarEra config. If it dies, stop and
  report — the Vault's "WarEra API key" / "WarEra API token" items do not replace it.
- **Nothing manual per poll** once `.ghtoken` exists.

## Failure modes

- 401 or an empty result from the game: the session died. Report, do not try to sign in.
- `itemOffer.getItemOffers` changes shape: the snapshot comes back with `err`, `update.py` refuses
  and keeps the old data. Report the change.
- Push conflict (422): `update.py` reads the current sha each run; re-run once if it still fails.
- GitHub Pages caches the HTML for about 10 minutes; the data is fetched fresh from the API.
- The page shows each weapon's own last-sweep time, so a code that has not rotated in yet reads as
  old rather than silently stale.
