// Browser-side poll: run inside app.warera.io (signed in).
// Sweeps ONE weapon code completely (all active offers, cursor paging) and returns the
// price picture per exact stat set (attack + critical chance).
// The code rotates by clock so every code gets refreshed in turn; set window.__wm_code to force one.
const codes = ['knife', 'gun', 'rifle', 'sniper', 'tank', 'jet'];
const code = window.__wm_code || codes[Math.floor(Date.now() / 600000) % codes.length];
const TRPC = 'https://api2.warera.io/trpc/';
async function post(proc, input) {
  const r = await fetch(TRPC + proc + '?batch=1', {
    method: 'POST',
    headers: { 'content-type': 'application/json' },
    credentials: 'include',
    body: JSON.stringify({ '0': input })
  });
  let j = null; try { j = await r.json(); } catch (e) {}
  return { ok: r.status === 200, data: j && j[0] && j[0].result && j[0].result.data, err: j && j[0] && j[0].error && j[0].error.message };
}

const groups = new Map(); // "attack|crit" -> array of prices
let cursor = null, pages = 0, total = 0, err = null, done = false;
while (pages < 260) {
  const inp = { itemCode: code, sort: 'cheapest', limit: 50 };
  if (cursor) inp.cursor = cursor;
  const r = await post('itemOffer.getItemOffers', inp);
  if (!r.ok) { err = r.err || 'failed'; break; }
  const items = (r.data && r.data.items) || [];
  for (const o of items) {
    const s = (o.item && o.item.skills) || {};
    const a = s.attack != null ? s.attack : null;
    const c = s.criticalChance != null ? s.criticalChance : null;
    if (a == null && c == null) continue;
    const k = a + '|' + c;
    if (!groups.has(k)) groups.set(k, []);
    groups.get(k).push(o.price);
  }
  total += items.length;
  pages++;
  cursor = r.data && r.data.nextCursor;
  if (!cursor) { done = true; break; }
}

const sets = [];
for (const [k, prices] of groups) {
  const [a, c] = k.split('|').map(x => x === 'null' ? null : Number(x));
  const uniq = [...new Set(prices)].sort((x, y) => x - y);
  const min = uniq[0];
  const n = prices.filter(p => p === min).length;
  const next = uniq.length > 1 ? uniq[1] : null;
  sets.push({
    a: a, c: c,
    min: min,
    n: n,
    next: next,
    max: uniq[uniq.length - 1],
    cnt: prices.length
  });
}
sets.sort((x, y) => (y.next ? (y.next - y.min) / y.next : -1) - (x.next ? (x.next - x.min) / x.next : -1));
return { t: new Date().toISOString(), code: code, pages: pages, total: total, done: done, err: err, sets: sets };
