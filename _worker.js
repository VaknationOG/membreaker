// MemBreaker backend (Cloudflare Worker with static assets). Static files come from ./public;
// /api = leaderboards, daily prizes, Stars shop and owner unlock; /tg = Telegram webhook (open /tg?setup=1 once).
// Needs: KV binding named DB, secret BOT_TOKEN, optional ADMIN_ID, optional secret OWNER_PIN.
const MODES = ['normal', 'hard', 'speed', 'swap', 'black', 'marathon', 'echo', 'rush', 'daily'];
// daily trucks: Normal pays its top 3 (the big truck), every other mode pays its 1st place; the Daily mode pays scrap in the game instead
export const TRUCK_MODES = ['normal', 'hard', 'speed', 'swap', 'black', 'marathon', 'echo', 'rush'];
const MAX_SCORE = 500000;
const DAY = 864e5;

/* ---------- shop ---------- */
// Same case list and prices as the game (CT and CASE_STARS in index.html).
const CASES = {cn: ['Countryside', 0], cz: ['Cozy Home', 0], se: ['Seaside', 1], we: ['Wild Earth', 1], nc: ['Night City', 2], sk: ['Sky & Space', 3], ho: ['Holiday', 5], wp: ['Weapons', 4], bs: ['Boss', 3], sf: ['Street Food', 1], gr: ['Garage', 1], st: ['Storm', 2], ar: ['Arcade', 2], su: ['Studio', 3], sa: ['Street Art', 3], fk: ['Folk', 4], ds: ['Deep Sea', 5]};
const CASE_ORDER = ['cn', 'cz', 'se', 'we', 'sf', 'gr', 'nc', 'st', 'ar', 'sk', 'su', 'sa', 'bs', 'wp', 'fk', 'ho', 'ds'];   // same order as the game's CT after its sort by rarity, so the deal of the day matches
const CASE_STARS = [10, 20, 35, 60, 100, 150];
const OLD_PACKS = {
  c10:  {cases: 10,  stars: 13,  title: '10 cases',  desc: 'Ten skin cases for MemBreaker'},
  c50:  {cases: 50,  stars: 63,  title: '50 cases',  desc: 'Fifty skin cases for MemBreaker'},
  c100: {cases: 100, stars: 125, title: '100 cases', desc: 'One hundred skin cases for MemBreaker'}
};
function shSeed(str){ let h = 2166136261; for (let i = 0; i < str.length; i++){ h ^= str.charCodeAt(i); h = Math.imul(h, 16777619); } return function(){ h = Math.imul(h ^ (h >>> 15), 2246822507); h = Math.imul(h ^ (h >>> 13), 3266489909); h ^= h >>> 16; return (h >>> 0) / 4294967296; }; }
const ymd = t => new Date(t).toISOString().slice(0, 10);
// the game's deal of the day uses the player's local date, so accept the deals of yesterday, today and tomorrow (UTC)
function dealCases(now){
  const pool = CASE_ORDER.filter(id => CASES[id][1] >= 1 && id !== 'bs');
  return [-1, 0, 1].map(k => { const r = shSeed('deal' + ymd(now + k * DAY)); return pool[Math.floor(r() * pool.length)]; });
}
export function shopItem(id, now = Date.now()){
  if (OLD_PACKS[id]) return OLD_PACKS[id];
  if (id === 'starter') return {stars: 50, inv: {cn: 1, cz: 1, se: 1}, scrap: 200, rareSkin: true, once: true, title: 'Starter pack', desc: '3 cases, 200 scrap and a Rare box for MemBreaker'};
  let m = /^cs_([a-z]{2})_(1|5)$/.exec(id || '');
  if (m && CASES[m[1]]){
    const n = +m[2], p = CASE_STARS[CASES[m[1]][1]], name = CASES[m[1]][0];
    return {stars: n === 1 ? p : Math.round(p * n * 0.9), inv: {[m[1]]: n}, title: n + ' ' + name + (n === 1 ? ' case' : ' cases'), desc: (n === 1 ? 'One ' : 'Five ') + name + (n === 1 ? ' case' : ' cases') + ' for MemBreaker'};
  }
  m = /^deal_([a-z]{2})_3$/.exec(id || '');
  if (m && CASES[m[1]] && dealCases(now).indexOf(m[1]) >= 0){
    const name = CASES[m[1]][0];
    return {stars: Math.round(CASE_STARS[CASES[m[1]][1]] * 3 * 0.6), inv: {[m[1]]: 3}, title: 'Deal: 3 ' + name + ' cases', desc: 'Deal of the day: three ' + name + ' cases for MemBreaker'};
  }
  return null;
}

/* ---------- Telegram sign-in check ---------- */
const enc = new TextEncoder();
const hex = b => [...new Uint8Array(b)].map(x => x.toString(16).padStart(2, '0')).join('');
async function hmac(key, msg){ const k = await crypto.subtle.importKey('raw', typeof key === 'string' ? enc.encode(key) : key, {name: 'HMAC', hash: 'SHA-256'}, false, ['sign']); return crypto.subtle.sign('HMAC', k, enc.encode(msg)); }
async function sha256hex(s){ return hex(await crypto.subtle.digest('SHA-256', enc.encode(s))); }
function same(a, b){ a = String(a); b = String(b); let d = a.length ^ b.length; for (let i = 0; i < Math.max(a.length, b.length); i++) d |= (a.charCodeAt(i) || 0) ^ (b.charCodeAt(i) || 0); return d === 0; }

export async function verifyInit(initData, botToken, maxAgeSec = 3 * 86400, now = Date.now()){
  try {
    if (!initData || !botToken) return null;
    const p = new URLSearchParams(initData), hash = p.get('hash');
    if (!hash) return null;
    p.delete('hash');
    const str = [...p.entries()].map(([k, v]) => k + '=' + v).sort().join('\n');
    const secret = await hmac('WebAppData', botToken);
    const calc = hex(await hmac(secret, str));
    if (!same(calc, hash)) return null;
    const ad = parseInt(p.get('auth_date') || '0', 10);
    if (!ad || now / 1000 - ad > maxAgeSec) return null;
    const u = JSON.parse(p.get('user') || 'null');
    if (!u || !u.id) return null;
    const ph = typeof u.photo_url === 'string' && u.photo_url.length < 600 && /^https:\/\/[^"'\s()\\<>]+$/.test(u.photo_url) ? u.photo_url : '';
    return {id: String(u.id), name: String(u.first_name || u.username || 'Player').slice(0, 20), photo: ph};
  } catch (e) { return null; }
}

/* ---------- storage helpers ---------- */
async function getJ(kv, key){ return (await kv.get(key, 'json')) || {}; }
async function rmw(kv, key, fn){ const d = await getJ(kv, key); const out = fn(d); if (out.write !== false) await kv.put(key, JSON.stringify(out.data)); return out; }
function ranked(data){ return Object.entries(data).map(([id, v]) => ({id, n: v.n, s: v.s, t: v.t || 0, f: v.f, p: v.p})).sort((a, b) => b.s - a.s || a.t - b.t || a.id.localeCompare(b.id)); }
function view(data, uid){
  const all = ranked(data), idx = all.findIndex(r => r.id === uid);
  return {top: all.slice(0, 100).map((r, i) => ({rank: i + 1, name: r.n, score: r.s, me: r.id === uid, ft: r.f || undefined, pf: r.p || undefined})), total: all.length, me: idx < 0 ? null : {rank: idx + 1, score: all[idx].s}};
}
// which boards exist: the fixed modes, one daily board per UTC day, one weekly-event board per week
export function modeOk(m, now = Date.now()){
  if (MODES.indexOf(m) >= 0) return true;
  let r = /^daily_(\d{4}-\d{2}-\d{2})$/.exec(m || '');
  if (r) return r[1] === ymd(now) || r[1] === ymd(now - DAY) || r[1] === ymd(now + DAY);
  // one board per mode per UTC day: the day's best scores win the delivery trucks
  r = /^day_([a-z]+)_(\d{4}-\d{2}-\d{2})$/.exec(m || '');
  if (r) return TRUCK_MODES.indexOf(r[1]) >= 0 && (r[2] === ymd(now) || r[2] === ymd(now - DAY) || r[2] === ymd(now + DAY));
  r = /^week_(\d{4}-\d{2}-\d{2})$/.exec(m || '');
  if (r){ const t = Date.parse(r[1] + 'T00:00:00Z'); return !isNaN(t) && t <= now + DAY && t >= now - 8 * DAY; }
  return false;
}
function cleanFt(ft){
  if (!Array.isArray(ft)) return undefined;
  const out = ft.slice(0, 3).map(x => (typeof x === 'string' && /^[a-z0-9_]{1,24}:[a-z0-9_]{1,16}$/.test(x)) ? x : '');
  return out.some(Boolean) ? out : undefined;
}
// the player's look on the ranks: flag, picture (their Telegram photo, a built-in avatar, or a picture they uploaded), and the box they play with
function cleanPf(pf, user, pk){
  if (!pf || typeof pf !== 'object') return undefined;
  const o = {};
  if (typeof pf.cc === 'string' && /^[A-Z]{2}$/.test(pf.cc)) o.cc = pf.cc;
  if (typeof pf.sk === 'string' && /^[a-z0-9_]{1,24}$/.test(pf.sk)) o.sk = pf.sk;
  if (typeof pf.fn === 'string' && /^[a-z0-9_]{1,16}$/.test(pf.fn)) o.fn = pf.fn;
  if (Number.isInteger(pf.tr) && pf.tr >= 0 && pf.tr <= 99999) o.tr = pf.tr;   // Versus trophies, for the league title
  if (pf.tg && user.photo) o.ph = user.photo;                                    // the photo comes from Telegram's signed sign-in, never from the page
  else if (Number.isInteger(pf.av) && pf.av >= 0 && pf.av < 200) o.av = pf.av;
  else if (typeof pf.pv === 'string' && /^[a-z0-9]{1,16}$/.test(pf.pv)){ o.pk = pk; o.pv = pf.pv; }
  return Object.keys(o).length ? o : undefined;
}
const PIC_RE = /^data:image\/(jpeg|png|webp);base64,([A-Za-z0-9+\/]+=*)$/;
async function picKey(uid){ return (await sha256hex('pic:' + uid)).slice(0, 16); }
// a new name, picture or flag reaches every current board the player is on, not only the one they open
const ID_KEYS = ['cc', 'ph', 'av', 'pk', 'pv'];
async function syncId(kv, user, pf, now){
  const idf = {n: user.name}; for (const k of ID_KEYS) if (pf && pf[k] !== undefined) idf[k] = pf[k];
  const sig = JSON.stringify(idf), ik = 'idn-' + user.id;
  if ((await kv.get(ik)) === sig) return;
  const keys = MODES.map(m => 'lb-' + m);
  for (const d of [ymd(now), ymd(now - DAY)]){ keys.push('lb-daily_' + d); for (const m of TRUCK_MODES) keys.push('lb-day_' + m + '_' + d); }
  for (let k = -1; k <= 8; k++) keys.push('lb-week_' + ymd(now - k * DAY));
  await Promise.all(keys.map(async key => {
    const data = await kv.get(key, 'json'), row = data && data[user.id];
    if (!row) return;
    const p = {}; for (const k in (row.p || {})) if (ID_KEYS.indexOf(k) < 0) p[k] = row.p[k];
    for (const k of ID_KEYS) if (idf[k] !== undefined) p[k] = idf[k];
    const np = !pf ? row.p : Object.keys(p).length ? p : undefined;
    if (row.n === user.name && JSON.stringify(row.p || null) === JSON.stringify(np || null)) return;
    row.n = user.name; if (np) row.p = np; else delete row.p;
    await kv.put(key, JSON.stringify(data));
  }));
  await kv.put(ik, sig);
}
async function tgApi(token, method, body){
  const r = await fetch('https://api.telegram.org/bot' + token + '/' + method, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)});
  return r.json();
}
function parsePayload(p, now){ try { const o = JSON.parse(p); if (o && o.u && shopItem(o.i, now)) return o; } catch (e) {} return null; }
const J = (o, status = 200) => new Response(JSON.stringify(o), {status, headers: {'Content-Type': 'application/json'}});

/* ---------- owner unlock: a PIN checked on the server, 5 tries per 10 minutes per address ---------- */
async function unlock(body, env, ip, now){
  if (!env.OWNER_PIN) return J({ok: false, error: 'not set'}, 503);
  const key = 'pin-' + (ip || 'x'), rec = (await env.DB.get(key, 'json')) || {n: 0, t: now};
  if (now - rec.t > 600e3){ rec.n = 0; rec.t = now; }
  if (rec.n >= 5) return J({ok: false, error: 'wait'}, 429);
  const pin = String((body && body.pin) || '').slice(0, 64);
  if (pin && same(pin, String(env.OWNER_PIN).trim())) return J({ok: true});
  rec.n++; await env.DB.put(key, JSON.stringify(rec), {expirationTtl: 900});
  return J({ok: false}, 403);
}

/* ---------- gift codes: only each code's hash is kept here; a player can use each code once; gives cases only ---------- */
const GIFTS = {
  '89c43453b64558719e7147c62cc1c0fa7f5abf450f9b71066da6be47cd9b920d': {inv: {cn: 10, cz: 10, se: 10, we: 10, nc: 10, sk: 10, ho: 10, wp: 10, bs: 10}},
  '62f0f67683a43736f753e945201902346b52d18bf1f5d4b6cbceb7b06909f392': {inv: {cn: 1, cz: 1, se: 1}}
};
// the test copy only (env.TEST): one extra code so cases can be tried there; the live worker never reads this
const TEST_GIFTS = {
  'eb8a351f02b125ac48c766b7d50d679377099cae1f5a8c1160a824e3e8da1e23': {inv: {cn: 20, cz: 20, se: 20, we: 20, nc: 20, sk: 20, ho: 20, wp: 20, bs: 20}}
};
async function redeem(body, user, kv, now, test){
  const tk = 'gtry-' + user.id, tr = (await kv.get(tk, 'json')) || {n: 0, t: now};
  if (now - tr.t > 600e3){ tr.n = 0; tr.t = now; }
  if (tr.n >= 8) return J({error: 'wait'}, 429);
  const code = String((body && body.code) || '').replace(/\s+/g, '').toUpperCase().slice(0, 32);
  const h = code ? await sha256hex('mbgift:' + code) : '', g = (!user.guest && Object.prototype.hasOwnProperty.call(GIFTS, h)) ? GIFTS[h] : (test && Object.prototype.hasOwnProperty.call(TEST_GIFTS, h) ? TEST_GIFTS[h] : null);
  if (!g){ tr.n++; await kv.put(tk, JSON.stringify(tr), {expirationTtl: 900}); return J({error: 'code'}, 404); }
  const id = h.slice(0, 16);
  const out = await rmw(kv, 'gift-' + user.id, d => {
    d.u = d.u || [];
    if (d.u.indexOf(id) >= 0) return {data: d, write: false, used: true};
    d.u.push(id); d.t = now; return {data: d, used: false};
  });
  if (out.used) return J({error: 'used'}, 409);
  return J({inv: g.inv});
}

export async function api(body, env, now = Date.now(), ip = ''){
  const token = env.BOT_TOKEN, kv = env.DB;
  if (body && body.action === 'unlock') return unlock(body, env, ip, now);
  let user = await verifyInit(body && body.initData, token, undefined, now);
  // the test copy only (env.TEST): someone opening it in a plain browser can still try the test gift code, as a guest with a random id from that browser
  if (!user && env.TEST && body && body.action === 'redeem' && typeof body.guest === 'string' && /^[a-z0-9]{20}$/.test(body.guest)) user = {id: 'guest-' + body.guest, guest: true};
  if (!user) return J({error: 'auth'}, 401);
  const a = body.action;
  if (a === 'whoami') return J({id: user.id, admin: !!env.ADMIN_ID && String(env.ADMIN_ID).trim() === user.id});
  if (a === 'invoice' && env.TEST) return J({error: 'test'}, 403);   // the test copy never sells anything
  if (a === 'invoice'){
    const item = shopItem(body.item, now); if (!item) return J({error: 'item'}, 400);
    if (item.once){
      const d = await getJ(kv, 'shop-' + user.id);
      if (Object.values(d.paid || {}).some(p => p.i === body.item)) return J({error: 'owned'}, 409);
    }
    const res = await tgApi(token, 'createInvoiceLink', {title: item.title, description: item.desc, payload: JSON.stringify({u: user.id, i: body.item}), currency: 'XTR', provider_token: '', prices: [{label: item.title, amount: item.stars}]});
    return res && res.ok ? J({link: res.result}) : J({error: 'invoice'}, 502);
  }
  if (a === 'claim'){
    const out = await rmw(kv, 'shop-' + user.id, d => {
      d.paid = d.paid || {}; let cases = 0, scrap = 0, rareSkin = false, n = 0; const inv = {};
      for (const id of Object.keys(d.paid)){
        const p = d.paid[id]; if (p.claimed) continue;
        const it = p.st ? {stars: p.st, inv: p.inv, cases: p.cases, scrap: p.scrap, rareSkin: p.rs} : shopItem(p.i, p.t || now);
        if (!it) continue;
        p.claimed = true; n++;
        cases += it.cases || 0; scrap += it.scrap || 0; if (it.rareSkin) rareSkin = true;
        for (const k in (it.inv || {})) inv[k] = (inv[k] || 0) + it.inv[k];
      }
      return {data: d, write: n > 0, cases, scrap, rareSkin, inv, n};
    });
    return J({cases: out.cases, inv: Object.keys(out.inv).length ? out.inv : undefined, scrap: out.scrap, rareSkin: out.rareSkin, orders: out.n});
  }
  if (a === 'prize'){
    // each past day (last 7): Normal's top 3 and every other mode's 1st place get a delivery, once
    const today = ymd(now), mine = [], jobs = [];
    const pk = 'prz-' + user.id, got = (await kv.get(pk, 'json')) || {d: []};
    for (let k = 1; k <= 7; k++){
      const day = ymd(now - k * DAY);
      if (day >= today) continue;
      for (const m of TRUCK_MODES){
        const id = day + ':' + m;
        if (got.d.indexOf(id) >= 0) continue;
        jobs.push(kv.get('lb-day_' + m + '_' + day, 'json').then(data => {
          if (!data) return;
          const pos = ranked(data).slice(0, m === 'normal' ? 3 : 1).findIndex(r => r.id === user.id);
          if (pos >= 0){ mine.push({day, mode: m, rank: pos + 1}); got.d.push(id); }
        }));
      }
    }
    await Promise.all(jobs);
    if (mine.length){ got.d = got.d.slice(-120); await kv.put(pk, JSON.stringify(got)); }
    mine.sort((a, b) => a.day < b.day ? -1 : a.day > b.day ? 1 : a.mode === 'normal' ? -1 : 1);
    return J({prizes: mine});
  }
  if (a === 'welcome'){
    // the welcome delivery: given once per account, new and existing players alike
    const wk = 'wel-' + user.id;
    if (await kv.get(wk)) return J({welcome: false});
    await kv.put(wk, String(now));
    return J({welcome: true});
  }
  if (a === 'daily'){
    // daily rewards: one claim per UTC day, 7 days; a missed day pauses the streak (the next claim carries on where it stopped)
    const dk = 'dly-' + user.id, day = new Date(now).toISOString().slice(0, 10), yest = new Date(now - 864e5).toISOString().slice(0, 10);
    let s = null; try { s = JSON.parse(await kv.get(dk) || 'null'); } catch(e){ s = null; }
    if (!s || typeof s.i !== 'number') s = {i: -1, last: '', streak: 0};
    const done = s.last === day, cont = !!s.last;
    const i = done ? s.i : cont ? (s.i + 1) % 7 : 0, streak = done || cont ? s.streak : 0;
    const next = Date.parse(day + 'T00:00:00Z') + 864e5 - now;
    // day 7 skin: 1st full week Seventh Seal, 2nd Streak Flame, 3rd Gold Crate, then round again (wk = full weeks done)
    const D7 = ['cal_seal', 'cal_flame', 'cal_crate'], wk = Number.isInteger(s.wk) && s.wk >= 0 ? s.wk : 0;
    if (body.claim && !done){
      const nwk = i === 6 ? wk + 1 : wk;
      await kv.put(dk, JSON.stringify({i, last: day, streak: streak + 1, wk: nwk}));
      const out = {claimed: true, i, streak: streak + 1, next, ready: false, d7: D7[wk % 3]};
      if (i === 6) out.skin = D7[wk % 3];
      return J(out);
    }
    return J({ready: !done, i, streak, next, d7: done && i === 6 ? D7[(wk + 2) % 3] : D7[wk % 3]});
  }
  if (a === 'redeem') return redeem(body, user, kv, now, !!env.TEST);
  if (a === 'pic'){   // a picture the player uploaded, kept once and shown on the ranks at /pic/<key>
    const pu = String(body.pu || ''), pv = String(body.pv || '');
    if (pu.length > 40000 || !PIC_RE.test(pu) || !/^[a-z0-9]{1,16}$/.test(pv)) return J({error: 'pic'}, 400);
    const pk = await picKey(user.id);
    await kv.put('pic-' + pk, JSON.stringify({pu, pv, t: now}));
    return J({ok: true, pk});
  }
  { const nk = String(body.nick == null ? '' : body.nick).replace(/[\u0000-\u001f<>]/g, '').replace(/\s+/g, ' ').trim().slice(0, 12); if (nk && nk !== 'Player') user = {id: user.id, name: nk, photo: user.photo}; }   // the name set in the game, if any
  if (!modeOk(body.mode, now)) return J({error: 'mode'}, 400);
  const key = 'lb-' + body.mode;
  const pf = (a === 'submit' || a === 'top') ? cleanPf(body.pf, user, await picKey(user.id)) : undefined;
  let needPic = false;
  if (pf && pf.pk){ const cur = await kv.get('pic-' + pf.pk, 'json'); if (!cur || cur.pv !== pf.pv) needPic = true; }
  const same2 = (x, y) => JSON.stringify(x || null) === JSON.stringify(y || null);
  if (a === 'submit'){
    const s = body.score;
    if (!Number.isInteger(s) || s < 1 || s > MAX_SCORE) return J({error: 'score'}, 400);
    const ft = cleanFt(body.ft);
    const data = await getJ(kv, key), old = data[user.id];
    const better = !old || s > old.s, ftChanged = ft !== undefined && JSON.stringify(ft) !== JSON.stringify(old && old.f);
    if (better || old.n !== user.name || ftChanged || (pf && !same2(pf, old.p))){
      const row = better ? {n: user.name, s, t: now} : {n: user.name, s: old.s, t: old.t};
      const f = ft !== undefined ? ft : (old && old.f); if (f) row.f = f;
      const pp = pf || (old && old.p); if (pp) row.p = pp;
      data[user.id] = row;
      await kv.put(key, JSON.stringify(data));
    }
    return J(Object.assign(view(data, user.id), needPic ? {needPic: true} : {}));
  }
  if (a === 'top'){
    try { await syncId(kv, user, pf, now); } catch (e) {}
    const data = await getJ(kv, key), old = data[user.id];
    if (old && (old.n !== user.name || (pf && !same2(pf, old.p)))){ old.n = user.name; if (pf) old.p = pf; await kv.put(key, JSON.stringify(data)); }   // a renamed player, or a new picture or flag, shows right away
    return J(Object.assign(view(data, user.id), needPic ? {needPic: true} : {}));
  }
  return J({error: 'action'}, 400);
}

/* ---------- bot texts: the welcome with big buttons, the profile texts, and how to play ---------- */
const BOT_TXT = {
  en: {
    short: 'Remember the numbers, smash the boxes. Bosses, Versus and cases. Tap ▶ Play.',
    about: '🧠 MemBreaker is a memory game.\n\nNumbers flash on the boxes, then hide. Smash them in order from memory. Beat the bosses, race friends in Versus, open cases for new box skins and climb the daily leaderboard.\n\nTap START, then ▶ Play.',
    hello: '🧠 Welcome to MemBreaker!\n\nNumbers flash on the boxes, then hide. Smash them 1, 2, 3… from memory before they get you.\n\nTap ▶ Play to start.',
    howto: '📖 How to play\n\n1. Watch the numbers on the boxes.\n2. They hide. Tap the boxes in order: 1, 2, 3…\n3. Each level adds boxes. A wrong tap costs a life.\n\nWin cases for new box skins, beat the bosses and take on a friend in Versus.',
    play: '▶ Play MemBreaker', how: '📖 How to play', invite: '👥 Invite a friend', share: 'Can you remember more boxes than me? 🧠'
  },
  uk: {
    short: 'Запам’ятай числа, розбий коробки. Боси, Версус і кейси. Тисни ▶ Грати.',
    about: '🧠 MemBreaker — гра на пам’ять.\n\nНа коробках з’являються числа, а потім ховаються. Розбивай їх по порядку з пам’яті. Перемагай босів, змагайся з друзями у Версусі, відкривай кейси з новими скінами й піднімайся в щоденному рейтингу.\n\nНатисни START, а потім ▶ Грати.',
    hello: '🧠 Вітаємо в MemBreaker!\n\nНа коробках з’являються числа, а потім ховаються. Розбий їх по порядку 1, 2, 3… з пам’яті.\n\nНатисни ▶ Грати, щоб почати.',
    howto: '📖 Як грати\n\n1. Запам’ятай числа на коробках.\n2. Вони ховаються. Тисни на коробки по порядку: 1, 2, 3…\n3. Кожен рівень додає коробки. Помилка коштує життя.\n\nВигравай кейси з новими скінами, перемагай босів і викликай друга у Версус.',
    play: '▶ Грати в MemBreaker', how: '📖 Як грати', invite: '👥 Запросити друга', share: 'Зможеш запам’ятати більше коробок, ніж я? 🧠'
  }
};
function botLang(from){ return /^(uk|ru)/.test((from && from.language_code) || '') ? BOT_TXT.uk : BOT_TXT.en; }
function botKeys(t, origin, withHow){
  const rows = [[{text: t.play, web_app: {url: origin + '/'}}]], row2 = [];
  if (withHow) row2.push({text: t.how, callback_data: 'howto'});
  row2.push({text: t.invite, url: 'https://t.me/share/url?url=' + encodeURIComponent('https://t.me/Membreakerbot/Membreaker') + '&text=' + encodeURIComponent(t.share)});
  rows.push(row2);
  return {inline_keyboard: rows};
}

export async function tg(req, env, now = Date.now()){
  const token = env.BOT_TOKEN, secret = (await sha256hex('wh:' + token)).slice(0, 48), url = new URL(req.url);
  if (req.method === 'GET'){
    if (url.searchParams.get('setup') !== '1') return new Response('ok');
    const j = await tgApi(token, 'setWebhook', {url: url.origin + '/tg', secret_token: secret, allowed_updates: ['pre_checkout_query', 'message', 'callback_query']});
    // bot profile: a Play button next to the message box, a command menu and the texts people see before tapping Start (English + Ukrainian)
    const app = {url: url.origin + '/'};
    await tgApi(token, 'setChatMenuButton', {menu_button: {type: 'web_app', text: '▶ Play', web_app: app}});
    await tgApi(token, 'setMyCommands', {commands: [{command: 'play', description: 'Play MemBreaker'}, {command: 'help', description: 'How to play'}]});
    await tgApi(token, 'setMyCommands', {language_code: 'uk', commands: [{command: 'play', description: 'Грати в MemBreaker'}, {command: 'help', description: 'Як грати'}]});
    for (const lc of ['', 'uk']){
      const t = BOT_TXT[lc || 'en'], o = lc ? {language_code: lc} : {};
      await tgApi(token, 'setMyShortDescription', {...o, short_description: t.short});
      await tgApi(token, 'setMyDescription', {...o, description: t.about});
    }
    return new Response(j.ok ? 'Webhook set. You can close this page.' : 'Failed: ' + (j.description || 'unknown'), {status: j.ok ? 200 : 500});
  }
  if (!same(req.headers.get('x-telegram-bot-api-secret-token') || '', secret)) return new Response('forbidden', {status: 403});
  const update = await req.json();
  if (update.pre_checkout_query){
    const q = update.pre_checkout_query, o = parsePayload(q.invoice_payload, now), it = o && shopItem(o.i, now);
    const ok = !!it && q.currency === 'XTR' && String(q.from.id) === String(o.u) && q.total_amount === it.stars;
    await tgApi(token, 'answerPreCheckoutQuery', ok ? {pre_checkout_query_id: q.id, ok: true} : {pre_checkout_query_id: q.id, ok: false, error_message: 'Item not available'});
    return new Response('ok');
  }
  if (update.callback_query){
    const q = update.callback_query, t = botLang(q.from);
    await tgApi(token, 'answerCallbackQuery', {callback_query_id: q.id});
    if (q.data === 'howto' && q.message) await tgApi(token, 'sendMessage', {chat_id: q.message.chat.id, text: t.howto, reply_markup: {inline_keyboard: [[{text: t.play, web_app: {url: url.origin + '/'}}]]}});
    return new Response('ok');
  }
  const m = update.message;
  if (m && typeof m.text === 'string' && /^\/(start|play|help)\b/.test(m.text)){
    const t = botLang(m.from), help = /^\/help\b/.test(m.text);
    await tgApi(token, 'sendMessage', {chat_id: m.chat.id, text: help ? t.howto : t.hello, reply_markup: botKeys(t, url.origin, !help)});
    return new Response('ok');
  }
  const sp = m && m.successful_payment;
  if (sp){
    // paid: store the order with what it gives, so a later price or deal change can't take it away
    let o = null; try { o = JSON.parse(sp.invoice_payload); } catch (e) {}
    const it = o && o.u && (shopItem(o.i, now) || shopItem(o.i, now - DAY));
    if (o && it && sp.currency === 'XTR' && sp.total_amount === it.stars && String(m.from.id) === String(o.u)){
      const cid = sp.telegram_payment_charge_id;
      await rmw(env.DB, 'shop-' + o.u, d => { d.paid = d.paid || {}; if (!d.paid[cid]) d.paid[cid] = {i: o.i, t: now, claimed: false, st: it.stars, inv: it.inv, cases: it.cases, scrap: it.scrap, rs: it.rareSkin}; return {data: d}; });
    }
  }
  return new Response('ok');
}

/* ---------- Versus relay: both phones talk through this server instead of straight to each other,
   so a match connects on any network. One Relay object per player id: the player who owns the id
   listens on it ("host"), others dial in ("dial"), and messages are passed along both ways. ---------- */
const RELAY_ID = /^[A-Za-z0-9_-]{1,64}$/, RELAY_MAX = 200000;
export class Relay {
  constructor(state, env){ this.host = null; this.dial = new Map(); this.n = 0; }
  async fetch(req){
    const u = new URL(req.url), role = u.searchParams.get('r'), from = String(u.searchParams.get('from') || '').slice(0, 64);
    const pair = new WebSocketPair(), cli = pair[0], ws = pair[1];
    ws.accept();
    const say = (s, o) => { try { s.send(JSON.stringify(o)); } catch (e) {} };
    const shut = s => { try { s.close(1000, 'bye'); } catch (e) {} };
    const read = ev => { if (typeof ev.data !== 'string' || ev.data.length > RELAY_MAX) return null; try { return JSON.parse(ev.data); } catch (e) { return null; } };
    if (role === 'host'){
      if (this.host){ say(ws, {e: 'error', type: 'unavailable-id'}); shut(ws); return new Response(null, {status: 101, webSocket: cli}); }
      this.host = ws; say(ws, {e: 'open'});
      ws.addEventListener('message', ev => {
        const m = read(ev); if (!m) return;
        const d = this.dial.get(m.c); if (!d) return;
        if (m.x){ this.dial.delete(m.c); say(d, {e: 'close'}); shut(d); return; }
        if ('d' in m) say(d, {e: 'data', d: m.d});
      });
      const gone = () => {
        if (this.host !== ws) return;
        this.host = null;
        for (const d of this.dial.values()){ say(d, {e: 'close'}); shut(d); }
        this.dial.clear();
      };
      ws.addEventListener('close', gone); ws.addEventListener('error', gone);
    } else {
      if (!this.host){ say(ws, {e: 'error', type: 'peer-unavailable'}); shut(ws); return new Response(null, {status: 101, webSocket: cli}); }
      const c = ++this.n; this.dial.set(c, ws);
      say(this.host, {e: 'conn', c, from});
      say(ws, {e: 'open'});
      ws.addEventListener('message', ev => {
        const m = read(ev); if (!m || !this.host || !this.dial.has(c)) return;
        if (m.x){ this.dial.delete(c); say(this.host, {e: 'close', c}); shut(ws); return; }
        if ('d' in m) say(this.host, {e: 'data', c, d: m.d});
      });
      const gone = () => { if (!this.dial.has(c)) return; this.dial.delete(c); if (this.host) say(this.host, {e: 'close', c}); };
      ws.addEventListener('close', gone); ws.addEventListener('error', gone);
    }
    return new Response(null, {status: 101, webSocket: cli});
  }
}

export default {
  async fetch(req, env){
    const p = new URL(req.url).pathname;
    if (p.startsWith('/pic/')){   // uploaded pictures for the ranks
      const pk = p.slice(5);
      if (!/^[0-9a-f]{16}$/.test(pk) || !env.DB) return new Response('not found', {status: 404});
      const rec = await env.DB.get('pic-' + pk, 'json'), m = rec && PIC_RE.exec(rec.pu || '');
      if (!m) return new Response('not found', {status: 404});
      const bin = Uint8Array.from(atob(m[2]), c => c.charCodeAt(0));
      return new Response(bin, {headers: {'Content-Type': 'image/' + m[1], 'Cache-Control': 'public, max-age=86400', 'X-Content-Type-Options': 'nosniff'}});
    }
    if (p === '/ws'){
      if ((req.headers.get('Upgrade') || '').toLowerCase() !== 'websocket') return new Response('websocket only', {status: 426});
      if (!env.RELAY) return new Response('relay not set up', {status: 503});
      const id = new URL(req.url).searchParams.get('id') || '';
      if (!RELAY_ID.test(id)) return new Response('bad id', {status: 400});
      return env.RELAY.get(env.RELAY.idFromName(id)).fetch(req);
    }
    try {
      if (p === '/api'){
        if (req.method !== 'POST') return new Response('POST only', {status: 405});
        if (!env.BOT_TOKEN) return J({error: 'server: BOT_TOKEN not set'}, 500);
        if (!env.DB) return J({error: 'server: KV binding DB not set'}, 500);
        let body; try { body = await req.json(); } catch (e) { return J({error: 'json'}, 400); }
        return await api(body, env, Date.now(), req.headers.get('cf-connecting-ip') || '');
      }
      if (p === '/tg' && env.TEST) return new Response('test copy: no bot webhook here', {status: 404});   // never take over the live bot
      if (p === '/tg'){
        if (!env.BOT_TOKEN) return new Response('BOT_TOKEN not set', {status: 500});
        if (!env.DB) return new Response('KV binding DB not set', {status: 500});
        return await tg(req, env);
      }
    } catch (e) { return J({error: 'server'}, 500); }
    return env.ASSETS.fetch(req);
  }
};
