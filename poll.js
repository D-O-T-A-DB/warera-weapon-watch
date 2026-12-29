// Browser-side sweep of the WHOLE item market, run inside app.warera.io (signed in).
// Codes: 6 weapons + 5 armour slots x 6 grades (+ tools if listed).
// Parallel chains, hard stop on the first sign the game is pushing back.
const WEAPONS = ['knife', 'gun', 'rifle', 'sniper', 'tank', 'jet'];
const SLOTS = ['helmet', 'chest', 'gloves', 'pants', 'boots'];
const CODES = WEAPONS.concat(...SLOTS.map(s => [1, 2, 3, 4, 5, 6].map(g => s + g)));
const CONCURRENCY = 8;
const PAGE_CAP = 220;              // per code
const URL = 'https://api2.warera.io/trpc/itemOffer.getItemOffers?batch=1';

let STOP = null;                   // set on the first rate signal; every chain checks it
function isRateSignal(st, body) {
  if (st === 429 || st === 403) return 'status ' + st;
  const t = (body || '').toLowerCase();
  if (t.indexOf('too many') >= 0 || t.indexOf('rate limit') >= 0 || t.indexOf('captcha') >= 0 ||
      t.indexOf('challenge') >= 0 || t.indexOf('forbidden') >= 0) return 'body signal';
  return null;
}

async function page(code, cursor) {
  if (STOP) return { stop: true };
  const inp = { itemCode: code, sort: 'cheapest', limit: 50 };
  if (cursor) inp.cursor = cursor;
  const r = await fetch(URL, {
    method: 'POST',
    headers: { 'content-type': 'application/json' },
    credentials: 'include',
    body: JSON.stringify({ '0': inp })
  });
  let txt = '', j = null;
  try { txt = await r.text(); j = JSON.parse(txt); } catch (e) {}
  const sig = isRateSignal(r.status, txt);
  if (sig) { STOP = { code: code, signal: sig, status: r.status }; return { stop: true }; }
  if (r.status !== 200) { STOP = { code: code, signal: 'status ' + r.status, status: r.status }; return { stop: true }; }
  const d = j && j[0] && j[0].result && j[0].result.data;
  return { items: (d && d.items) || [], next: d && d.nextCursor };
}

async function sweep(code) {
  const groups = new Map();
  let cursor = null, pages = 0, total = 0, done = false;
  while (pages < PAGE_CAP) {
    const p = await page(code, cursor);
    if (p.stop) return { code: code, aborted: true };
    for (const o of p.items) {
      const s = (o.item && o.item.skills) || {};
      const a = s.attack != null ? s.attack : null;
      const c = s.criticalChance != null ? s.criticalChance : null;
      if (a == null && c == null) continue;
      const k = a + '|' + c;
      if (!groups.has(k)) groups.set(k, []);
      groups.get(k).push(o.price);
    }
    total += p.items.length;
    pages++;
    cursor = p.next;
    if (!cursor) { done = true; break; }
  }
  const sets = [];
  for (const [k, prices] of groups) {
    const [a, c] = k.split('|').map(x => x === 'null' ? null : Number(x));
    const uniq = [...new Set(prices)].sort((x, y) => x - y);
    const min = uniq[0];
    const next = uniq.length > 1 ? uniq[1] : null;
    if (next === null) continue;                     // no spread: never published
    sets.push([a, c, min, prices.filter(p => p === min).length, next, uniq[uniq.length - 1]]);
  }
  return { code: code, pages: pages, total: total, done: done, sets: sets };
}

const out = { t: new Date().toISOString(), codes: {}, aborted: null, todo: CODES.slice() };
const queue = CODES.slice();
async function worker() {
  while (queue.length && !STOP) {
    const code = queue.shift();
    const r = await sweep(code);
    if (r.aborted) return;
    out.codes[code] = { pages: r.pages, total: r.total, done: r.done, sets: r.sets };
  }
}
await Promise.all(Array.from({ length: CONCURRENCY }, worker));
if (STOP) { out.aborted = STOP; out.todo = queue.slice(); }
return out;
