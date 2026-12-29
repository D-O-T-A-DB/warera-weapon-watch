// Browser-side poll: run inside app.warera.io (signed in). Returns compact snapshot JSON.
// Weapon market = the 6 weapon item codes. Cheapest 50 per code, keep the cheapest 20.
const codes = ['knife', 'gun', 'rifle', 'sniper', 'tank', 'jet'];
const KEEP = 20;
const TRPC = 'https://api2.warera.io/trpc/';
async function post(proc, input) {
  const r = await fetch(TRPC + proc + '?batch=1', {
    method: 'POST',
    headers: { 'content-type': 'application/json' },
    credentials: 'include',
    body: JSON.stringify({ '0': input })
  });
  let j = null;
  try { j = await r.json(); } catch (e) {}
  return { ok: r.status === 200, data: j && j[0] && j[0].result && j[0].result.data, err: j && j[0] && j[0].error && j[0].error.message };
}
const out = { t: new Date().toISOString(), w: {}, u: {} };
const sellers = new Set();
for (const c of codes) {
  const r = await post('itemOffer.getItemOffers', { itemCode: c, sort: 'cheapest', limit: 50 });
  if (!r.ok) { out.w[c] = { err: r.err || 'failed' }; continue; }
  const items = (r.data && r.data.items) || [];
  out.w[c] = {
    low: items.length ? items[0].price : null,
    offers: items.slice(0, KEEP).map(o => [
      o._id,
      o.price,
      (o.item && o.item.skills && o.item.skills.attack != null) ? o.item.skills.attack : null,
      (o.item && o.item.skills && o.item.skills.criticalChance != null) ? o.item.skills.criticalChance : null,
      (o.item && o.item.state != null) ? o.item.state : null,
      o.user
    ])
  };
  items.slice(0, KEEP).forEach(o => sellers.add(o.user));
}
// resolve a few unknown seller names per poll (cache in localStorage to avoid repeats)
let known = [];
try { known = JSON.parse(localStorage.getItem('__wm_known') || '[]'); } catch (e) { known = []; }
const knownSet = new Set(known);
let budget = 14;
for (const id of sellers) {
  if (budget <= 0) break;
  if (!id || knownSet.has(id)) continue;
  const r = await post('user.getUserLite', { userId: id });
  if (r.ok && r.data && r.data.username) { out.u[id] = r.data.username; knownSet.add(id); budget--; }
}
try { localStorage.setItem('__wm_known', JSON.stringify([...knownSet])); } catch (e) {}
return out;
