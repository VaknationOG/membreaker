// MemBreaker backend for Cloudflare Pages (advanced mode). Static files are served as-is;
// /api = leaderboard + Stars shop, /tg = Telegram webhook (open /tg?setup=1 once).
// Needs: KV binding named DB, secret BOT_TOKEN, optional ADMIN_ID.
const MODES = ['normal','hard','speed','swap','marathon','echo','rush'];
const MAX_SCORE = 500000;
const SHOP = {
  c10:  { cases: 10,  stars: 13,  title: '10 cases',  desc: 'Ten skin cases for MemBreaker' },
  c50:  { cases: 50,  stars: 63,  title: '50 cases',  desc: 'Fifty skin cases for MemBreaker' },
  c100: { cases: 100, stars: 125, title: '100 cases', desc: 'One hundred skin cases for MemBreaker' }
};
const enc = new TextEncoder();
const hex = b => [...new Uint8Array(b)].map(x => x.toString(16).padStart(2, '0')).join('');
async function hmac(key, msg){ const k = await crypto.subtle.importKey('raw', typeof key === 'string' ? enc.encode(key) : key, {name: 'HMAC', hash: 'SHA-256'}, false, ['sign']); return crypto.subtle.sign('HMAC', k, enc.encode(msg)); }
async function sha256hex(s){ return hex(await crypto.subtle.digest('SHA-256', enc.encode(s))); }

export async function verifyInit(initData, botToken, maxAgeSec = 3 * 86400, now = Date.now()){
  try {
    if (!initData || !botToken) return null;
    const p = new URLSearchParams(initData), hash = p.get('hash');
    if (!hash) return null;
    p.delete('hash');
    const str = [...p.entries()].map(([k, v]) => k + '=' + v).sort().join('\n');
    const secret = await hmac('WebAppData', botToken);
    const calc = hex(await hmac(secret, str));
    if (calc.length !== hash.length) return null;
    let diff = 0; for (let i = 0; i < calc.length; i++) diff |= calc.charCodeAt(i) ^ hash.charCodeAt(i);
    if (diff) return null;
    const ad = parseInt(p.get('auth_date') || '0', 10);
    if (!ad || now / 1000 - ad > maxAgeSec) return null;
    const u = JSON.parse(p.get('user') || 'null');
    if (!u || !u.id) return null;
    return { id: String(u.id), name: String(u.first_name || u.username || 'Player').slice(0, 20) };
  } catch (e) { return null; }
}
async function getJ(kv, key){ return (await kv.get(key, 'json')) || {}; }
async function rmw(kv, key, fn){ const d = await getJ(kv, key); const out = fn(d); await kv.put(key, JSON.stringify(out.data)); return out; }
function view(data, uid){
  const all = Object.entries(data).map(([id, v]) => ({id, n: v.n, s: v.s})).sort((a, b) => b.s - a.s || a.id.localeCompare(b.id));
  const idx = all.findIndex(r => r.id === uid);
  return { top: all.slice(0, 100).map((r, i) => ({rank: i + 1, name: r.n, score: r.s, me: r.id === uid})), total: all.length, me: idx < 0 ? null : {rank: idx + 1, score: all[idx].s} };
}
async function tgApi(token, method, body){
  const r = await fetch('https://api.telegram.org/bot' + token + '/' + method, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)});
  return r.json();
}
function parsePayload(p){ try { const o = JSON.parse(p); if (o && o.u && SHOP[o.i]) return o; } catch (e) {} return null; }
const J = (o, status = 200) => new Response(JSON.stringify(o), {status, headers: {'Content-Type': 'application/json'}});

export async function api(body, env, now = Date.now()){
  const token = env.BOT_TOKEN, kv = env.DB;
  const user = await verifyInit(body && body.initData, token, undefined, now);
  if (!user) return J({error: 'auth'}, 401);
  const a = body.action;
  if (a === 'whoami') return J({id: user.id, admin: !!env.ADMIN_ID && String(env.ADMIN_ID).trim() === user.id});
  if (a === 'invoice'){
    const item = SHOP[body.item]; if (!item) return J({error: 'item'}, 400);
    const res = await tgApi(token, 'createInvoiceLink', {title: item.title, description: item.desc, payload: JSON.stringify({u: user.id, i: body.item}), currency: 'XTR', provider_token: '', prices: [{label: item.title, amount: item.stars}]});
    return res && res.ok ? J({link: res.result}) : J({error: 'invoice'}, 502);
  }
  if (a === 'claim'){
    const out = await rmw(kv, 'shop-' + user.id, d => {
      d.paid = d.paid || {}; let cases = 0, n = 0;
      for (const id of Object.keys(d.paid)){ const p = d.paid[id]; if (!p.claimed && SHOP[p.i]){ p.claimed = true; cases += SHOP[p.i].cases; n++; } }
      return {data: d, cases, n};
    });
    return J({cases: out.cases, orders: out.n});
  }
  if (MODES.indexOf(body.mode) < 0) return J({error: 'mode'}, 400);
  const key = 'lb-' + body.mode;
  if (a === 'submit'){
    const s = body.score;
    if (!Number.isInteger(s) || s < 1 || s > MAX_SCORE) return J({error: 'score'}, 400);
    const data = await getJ(kv, key), old = data[user.id];
    if (!old || s > old.s || old.n !== user.name){
      data[user.id] = (!old || s > old.s) ? {n: user.name, s, t: now} : {n: user.name, s: old.s, t: old.t};
      await kv.put(key, JSON.stringify(data));
    }
    return J(view(data, user.id));
  }
  if (a === 'top') return J(view(await getJ(kv, key), user.id));
  return J({error: 'action'}, 400);
}

export async function tg(req, env){
  const token = env.BOT_TOKEN, secret = (await sha256hex('wh:' + token)).slice(0, 48), url = new URL(req.url);
  if (req.method === 'GET'){
    if (url.searchParams.get('setup') !== '1') return new Response('ok');
    const j = await tgApi(token, 'setWebhook', {url: url.origin + '/tg', secret_token: secret, allowed_updates: ['pre_checkout_query', 'message']});
    // bot profile: a Play button next to the message box, a command menu and the text new users see before tapping Start
    const app = {url: url.origin + '/'};
    await tgApi(token, 'setChatMenuButton', {menu_button: {type: 'web_app', text: '▶ Play', web_app: app}});
    await tgApi(token, 'setMyCommands', {commands: [{command: 'play', description: 'Play MemBreaker'}, {command: 'start', description: 'Show the Play button'}]});
    await tgApi(token, 'setMyShortDescription', {short_description: 'Memory game: remember the numbers, smash the boxes, beat the bosses.'});
    await tgApi(token, 'setMyDescription', {description: '🧠 MemBreaker — numbers flash, then hide. Smash the boxes in order from memory, beat 8 bosses, open cases for skins and climb the leaderboard.\n\nTap START, then ▶ Play.'});
    return new Response(j.ok ? 'Webhook set. You can close this page.' : 'Failed: ' + (j.description || 'unknown'), {status: j.ok ? 200 : 500});
  }
  if (req.headers.get('x-telegram-bot-api-secret-token') !== secret) return new Response('forbidden', {status: 403});
  const update = await req.json();
  if (update.pre_checkout_query){
    const q = update.pre_checkout_query, o = parsePayload(q.invoice_payload);
    const ok = !!o && q.currency === 'XTR' && String(q.from.id) === String(o.u) && q.total_amount === SHOP[o.i].stars;
    await tgApi(token, 'answerPreCheckoutQuery', ok ? {pre_checkout_query_id: q.id, ok: true} : {pre_checkout_query_id: q.id, ok: false, error_message: 'Item not available'});
    return new Response('ok');
  }
  const m = update.message;
  if (m && typeof m.text === 'string' && /^\/(start|play)\b/.test(m.text)){
    await tgApi(token, 'sendMessage', {chat_id: m.chat.id, text: '🧠 MemBreaker — remember the numbers, smash the boxes, beat the bosses!\n\nTap Play to start.',
      reply_markup: {inline_keyboard: [[{text: '▶ Play MemBreaker', web_app: {url: url.origin + '/'}}]]}});
    return new Response('ok');
  }
  const sp = update.message && update.message.successful_payment;
  if (sp){
    const o = parsePayload(sp.invoice_payload);
    if (o && sp.currency === 'XTR' && sp.total_amount === SHOP[o.i].stars && String(update.message.from.id) === String(o.u)){
      const cid = sp.telegram_payment_charge_id;
      await rmw(env.DB, 'shop-' + o.u, d => { d.paid = d.paid || {}; if (!d.paid[cid]) d.paid[cid] = {i: o.i, t: Date.now(), claimed: false}; return {data: d}; });
    }
  }
  return new Response('ok');
}

export default {
  async fetch(req, env){
    const p = new URL(req.url).pathname;
    try {
      if (p === '/api' || p === '/.netlify/functions/api'){
        if (req.method !== 'POST') return new Response('POST only', {status: 405});
        if (!env.BOT_TOKEN) return J({error: 'server: BOT_TOKEN not set'}, 500);
        if (!env.DB) return J({error: 'server: KV binding DB not set'}, 500);
        let body; try { body = await req.json(); } catch (e) { return J({error: 'json'}, 400); }
        return await api(body, env);
      }
      if (p === '/tg'){
        if (!env.BOT_TOKEN) return new Response('BOT_TOKEN not set', {status: 500});
        if (!env.DB) return new Response('KV binding DB not set', {status: 500});
        return await tg(req, env);
      }
    } catch (e) { return J({error: 'server'}, 500); }
    return env.ASSETS.fetch(req);
  }
};
