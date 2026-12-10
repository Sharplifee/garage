// Free LLM gateway for Scribbly + Amplify jobs (2026-11-23).
// OpenAI-style /v1/chat/completions on 127.0.0.1:4800. Order: Google free models (2 projects x 4 models)
// -> Groq (the model the caller asked for) -> OpenRouter free. No paid providers. Every call is logged.
const http = require('http'), fs = require('fs');
const env = Object.fromEntries(fs.readFileSync(__dirname + '/.env', 'utf8').split('\n').filter(l => l.includes('=')).map(l => [l.slice(0, l.indexOf('=')), l.slice(l.indexOf('=') + 1).trim()]));
const GKEYS = (env.GOOGLE_KEYS || '').split(',').filter(Boolean);
const GMODELS = ['gemini-3.5-flash-lite', 'gemini-3.1-flash-lite', 'gemma-4-31b-it', 'gemma-4-26b-a4b-it'];
const ORMODELS = ['nvidia/nemotron-3-ultra-550b-a55b:free', 'nvidia/nemotron-3.5-super-vl:free'];
const cool = new Map(); // provider|key|model -> until ms
const LOG = __dirname + '/gateway.log';
const log = o => fs.appendFile(LOG, JSON.stringify({ t: new Date().toISOString(), ...o }) + '\n', () => {});
const stats = { google: 0, groq: 0, openrouter: 0, fail: 0, since: new Date().toISOString() };

async function call(url, key, body, ms = 90000) {
  const ac = new AbortController(); const to = setTimeout(() => ac.abort(), ms);
  try {
    const r = await fetch(url, { method: 'POST', signal: ac.signal, headers: { Authorization: 'Bearer ' + key, 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
    return { status: r.status, text: await r.text() };
  } catch (e) { return { status: 599, text: String(e) }; } finally { clearTimeout(to); }
}
const okContent = t => { try { const d = JSON.parse(t); const c = d.choices?.[0]?.message?.content; return typeof c === 'string' && c.trim() ? d : null; } catch { return null; } };
function coolFor(tag, status, text) {
  if (status === 429) cool.set(tag, Date.now() + (/per.?day|PerDay|RPD|TPD|daily/i.test(text) ? 3600e3 : 60e3));
  else if (status >= 500) cool.set(tag, Date.now() + (status === 599 ? 300e3 : 120e3));
}

async function route(req) {
  const errs = [];
  // 1) Google
  for (const m of GMODELS) for (const k of GKEYS) {
    const tag = 'g|' + k.slice(-6) + '|' + m; if ((cool.get(tag) || 0) > Date.now()) continue;
    let msgs = req.messages;
    if (m.startsWith('gemma')) { const sys = msgs.filter(x => x.role === 'system').map(x => x.content).join('\n'); msgs = msgs.filter(x => x.role !== 'system'); if (sys && msgs[0]) msgs = [{ ...msgs[0], content: sys + '\n\n' + msgs[0].content }, ...msgs.slice(1)]; }
    const body = { model: m, messages: msgs, temperature: req.temperature ?? 0.3, max_tokens: Math.max(req.max_tokens || 0, 1024) };
    if (req.response_format && !m.startsWith('gemma')) body.response_format = req.response_format;
    const r = await call('https://generativelanguage.googleapis.com/v1beta/openai/chat/completions', k, body, 25000);
    const d = r.status === 200 && okContent(r.text);
    if (d) { d.model = 'google:' + m; return { d, via: 'google', model: m }; }
    errs.push(`google ${m} ${r.status}`); coolFor(tag, r.status, r.text);
  }
  // 2) Groq with the caller's own model
  if (env.GROQ_API_KEY) {
    const models = [req.model, 'openai/gpt-oss-120b', 'qwen/qwen3.8-27b'].filter((v, i, a) => v && a.indexOf(v) === i);
    for (const m of models) {
      const tag = 'q|' + m; if ((cool.get(tag) || 0) > Date.now()) continue;
      const r = await call('https://api.groq.com/openai/v1/chat/completions', env.GROQ_API_KEY, { ...req, model: m });
      const d = r.status === 200 && okContent(r.text);
      if (d) return { d, via: 'groq', model: m };
      errs.push(`groq ${m} ${r.status}`); coolFor(tag, r.status, r.text);
    }
  }
  // 3) OpenRouter free
  for (const m of ORMODELS) {
    const tag = 'o|' + m; if ((cool.get(tag) || 0) > Date.now()) continue;
    const body = { model: m, messages: req.messages, temperature: req.temperature ?? 0.3, max_tokens: Math.max(req.max_tokens || 0, 1500), reasoning: { effort: 'low', exclude: true } };
    const r = await call('https://openrouter.ai/api/v1/chat/completions', env.OPENROUTER_KEY, body);
    const d = r.status === 200 && okContent(r.text);
    if (d) return { d, via: 'openrouter', model: m };
    errs.push(`openrouter ${m} ${r.status}`); if (/per-day|per day/i.test(r.text)) cool.set(tag, Date.now() + 3600e3); else coolFor(tag, r.status, r.text);
  }
  throw new Error(errs.join('; ') || 'all providers cooling down');
}

http.createServer(async (q, s) => {
  if (q.method === 'GET') { s.writeHead(200, { 'Content-Type': 'application/json' }); return s.end(JSON.stringify({ ok: true, stats, cooling: [...cool].filter(([, u]) => u > Date.now()).map(([k]) => k) })); }
  let raw = ''; for await (const c of q) raw += c;
  const t0 = Date.now(); let req;
  try { req = JSON.parse(raw); } catch { s.writeHead(400); return s.end('{"error":{"message":"bad json"}}'); }
  try {
    const { d, via, model } = await route(req);
    stats[via]++; log({ caller: q.headers['user-agent'] || '', asked: req.model, via, model, ms: Date.now() - t0 });
    s.writeHead(200, { 'Content-Type': 'application/json' }); s.end(JSON.stringify(d));
  } catch (e) {
    stats.fail++; log({ caller: q.headers['user-agent'] || '', asked: req.model, error: e.message, ms: Date.now() - t0 });
    s.writeHead(429, { 'Content-Type': 'application/json' }); s.end(JSON.stringify({ error: { message: 'gateway: all free providers busy: ' + e.message, type: 'rate_limit' } }));
  }
}).listen(4800, '127.0.0.1', () => log({ event: 'start' }));
