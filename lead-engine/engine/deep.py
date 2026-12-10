"""Company-card research, phase B: go past what a business says on its own website.

desc   one plain line on what each business is, taken from its own page description (fast, no model)
deep   a web-search model looks each business up across the open web (its site, Instagram and Facebook pages and
       bios, Google listing, state business registration, BBB, Yelp, news) and returns: owner / decision-maker and
       where that was seen, whether it is open, the year it started, every profile link, its real website (including a
       link in a social bio), a public email, and one sentence on what it is.
       Runs on Groq's free tier (openai/gpt-oss with browser_search) across every Groq key in the registry.
stats  counts

Results are resumable in enrich/deep.json. /srv/projects/radix/bake.py merges them into the app page.
Usage: deep.py desc | deep [max] | stats"""
import os, sys, re, json, time, html, threading, queue, subprocess, urllib.request, urllib.parse, urllib.error, datetime as dt, concurrent.futures as cf
LE = os.environ.get('LE_HOME', os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); sys.path.insert(0, LE + '/engine')
import enrich
from keys import secret, SB
OUT = LE + '/enrich/deep.json'; LOCK = threading.Lock()
MODELS = ('openai/gpt-oss-20b', 'openai/gpt-oss-120b')

def load(): return json.load(open(OUT)) if os.path.exists(OUT) else {}
def save(d):
    with LOCK:
        tmp = OUT + '.tmp'; json.dump(d, open(tmp, 'w'), ensure_ascii=False); os.replace(tmp, OUT)
def leads():
    out = []
    for off in range(0, 20000, 1000):
        rows = enrich.sb(f'lead_engine_leads?select=id,name,niche,city,address,phone,website,site_kind,tier,score,social&order=id&limit=1000&offset={off}')
        out += rows
        if len(rows) < 1000: break
    out.sort(key=lambda l: ({'A': 0, 'B': 1}.get(l.get('tier'), 2), -(l.get('score') or 0)))
    return out

# ---------- desc ----------
META = re.compile(r'(?is)<meta\s[^>]*>')
JUNK = re.compile(r'(?i)(wix\.com|squarespace|godaddy|just another wordpress|coming soon|under construction|domain (is )?for sale|parked|lorem ipsum|welcome to (my|our) (site|website)|^home$|website builder|404|access denied|enable javascript)')
def page_desc(h):
    best = ''
    for tag in META.findall(h[:200000]):
        if not re.search(r'(?i)(name|property)\s*=\s*["\'](description|og:description|twitter:description)["\']', tag): continue
        m = re.search(r'(?is)content\s*=\s*"([^"]*)"', tag) or re.search(r"(?is)content\s*=\s*'([^']*)'", tag)
        if not m: continue
        t = re.sub(r'\s+', ' ', html.unescape(m.group(1))).strip()
        if len(t) > len(best): best = t
    if len(best) < 40 or JUNK.search(best): return None
    if len(best) > 170:
        cut = best[:170]; i = max(cut.rfind('. '), cut.rfind('! '))
        best = cut[:i + 1] if i > 70 else cut[:cut.rfind(' ')].rstrip(',;:-') + '…'
    return best
def desc():
    E = enrich.load(); D = load(); L = [l for l in leads() if (E.get(l['id']) or {}).get('site') == 'up' and 'ab' not in (D.get(l['id']) or {})]
    enrich.log('desc_start', todo=len(L)); n = 0
    def one(l):
        u = (E[l['id']].get('final') or l.get('website') or '').strip()
        s, f, h = enrich.fetch(u, t=12, cap=250000)
        return l['id'], (page_desc(h) if h else None)
    with cf.ThreadPoolExecutor(24) as ex:
        for i, (lid, ab) in enumerate(ex.map(one, L), 1):
            D.setdefault(lid, {})['ab'] = ab
            if ab: n += 1
            if i % 300 == 0: save(D)
    save(D); enrich.log('desc_done', read=len(L), found=n); print('desc', len(L), 'read', n, 'found')

# ---------- deep ----------
PROMPT = '''Research one local business with web search and report only what you can confirm for THIS business at THIS location.

Business: "{name}" - {niche} in {city}, Utah{addr}. Phone: {phone}. Website on its listing: {web}. Profiles already known: {known}.

Look at its own site, its Instagram and Facebook business pages and their bios, its Google listing, Utah business registration records, BBB, Yelp, local news and directories. Find:
1. owner: the owner or decision-maker's full name, their role, and the exact URL where you saw it. People who run a small business's Instagram or Facebook page count. If only a first name is public, give the first name.
2. still_open: is it operating right now? true, false, or null if unclear. Put the evidence in open_evidence (recent posts, recent reviews, "permanently closed", etc.).
3. since_year: the year it started.
4. Exact URLs of its Instagram, Facebook, LinkedIn, TikTok and Yelp pages.
5. website: its real website, including a link placed in its Instagram or Facebook bio. Not a directory or social page.
6. email: a public contact email.
7. about: one plain sentence, 16 words or fewer, on what this business is and does.

Use null for anything you cannot confirm. Never guess and never invent a name or a URL.
Reply with JSON only:
{{"owner":null,"role":null,"owner_source":null,"still_open":null,"open_evidence":null,"since_year":null,"instagram":null,"facebook":null,"linkedin":null,"tiktok":null,"yelp":null,"website":null,"email":null,"about":null}}'''

def groq_keys():
    k = secret(); H = {'apikey': k, 'Authorization': 'Bearer ' + k}; out = []
    rows = json.load(urllib.request.urlopen(urllib.request.Request(SB + '/rest/v1/credentials_registry?select=id,value&service=ilike.groq*', headers=H)))
    for r in rows:
        m = re.search(r'gsk_[A-Za-z0-9]+', r.get('value') or '')
        if m and m.group(0) not in out: out.append(m.group(0))
    return out
def call(key, model, prompt):
    b = json.dumps({'model': model, 'messages': [{'role': 'user', 'content': prompt}], 'temperature': 0, 'tools': [{'type': 'browser_search'}],
                    'tool_choice': 'required', 'reasoning_effort': 'low', 'max_completion_tokens': 1200}).encode()
    r = urllib.request.urlopen(urllib.request.Request('https://api.groq.com/openai/v1/chat/completions', data=b,
        headers={'Content-Type': 'application/json', 'Authorization': 'Bearer ' + key, 'User-Agent': 'radix-research/1.0'}), timeout=150)
    return json.load(r)['choices'][0]['message'].get('content') or ''
def parse(t):
    m = re.search(r'\{.*\}', t, re.S)
    if not m: return None
    try: j = json.loads(m.group(0))
    except Exception:
        try: j = json.loads(re.sub(r',\s*}', '}', m.group(0)))
        except Exception: return None
    return {k: (None if v in ('', 'null', 'None', 'unknown', 'Unknown', 'N/A') else v) for k, v in j.items()} if isinstance(j, dict) else None
DIRS = re.compile(r'(?i)(facebook|instagram|yelp|google|linkedin|tiktok|bbb\.org|mapquest|yellowpages|manta|bizapedia|opencorporates|nextdoor|linktr\.ee|chamberofcommerce|birdeye|tabflows|youtube|x\.com|twitter)\.')
def deep(maxn=None):
    E = enrich.load(); D = load()
    todo = [l for l in leads() if 'deep_at' not in (D.get(l['id']) or {})]
    if maxn: todo = todo[:maxn]
    keys = groq_keys(); lanes = [(k, m) for k in keys for m in MODELS]
    enrich.log('deep_start', todo=len(todo), lanes=len(lanes)); print('deep', len(todo), 'to do,', len(lanes), 'lanes', flush=True)
    q = queue.Queue(); [q.put((l, 0)) for l in todo]; done = [0, 0, 0]; alive = [len(lanes)]
    def bake():
        try: subprocess.run(['python3', 'bake.py', 'radix-mockup', 'radix-review'], cwd='/srv/projects/radix', timeout=600, capture_output=True)
        except Exception as e: enrich.log('deep_bake_fail', err=str(e)[:200])
    def work(key, model):
        while True:
            try: l, tries = q.get_nowait()
            except queue.Empty: break
            e = E.get(l['id']) or {}; known = ', '.join(v[0] for v in (e.get('soc') or {}).values()) or 'none'
            p = PROMPT.format(name=l['name'], niche=l.get('niche') or 'business', city=l.get('city') or '', addr=(', ' + l['address']) if l.get('address') else '',
                              phone=l.get('phone') or 'unknown', web=l.get('website') or 'none', known=known)
            try: txt = call(key, model, p)
            except urllib.error.HTTPError as ex:
                body = ex.read().decode('utf-8', 'ignore')[:400]
                if ex.code == 429:
                    q.put((l, tries))
                    if re.search(r'(?i)per day|\(RPD\)|\(TPD\)', body):
                        enrich.log('deep_lane_done_for_today', model=model); break
                    m = re.search(r'try again in (?:(\d+)m)?([\d.]+)s', body); w = (int(m.group(1) or 0) * 60 + float(m.group(2))) if m else 30
                    time.sleep(min(w + 1, 150)); continue
                if tries < 2: q.put((l, tries + 1))
                else:
                    with LOCK: D.setdefault(l['id'], {}).update(deep_at=dt.datetime.utcnow().isoformat() + 'Z', err=f'{ex.code}')
                    done[2] += 1
                time.sleep(6); continue
            except Exception as ex:
                if tries < 2: q.put((l, tries + 1))
                time.sleep(6); continue
            r = parse(txt) or {}
            w = r.get('website')
            if isinstance(w, str) and w.startswith('http') and not DIRS.search(urllib.parse.urlparse(w).netloc + '.'):
                s, f, h = enrich.fetch(w, t=12, cap=120000); r['web_ok'] = bool(h) and s == 200
            with LOCK:
                D.setdefault(l['id'], {}).update(deep_at=dt.datetime.utcnow().isoformat() + 'Z', lane=model, r=r)
                done[0] += 1; done[1] += 1 if r.get('owner') else 0; n = done[0]
            if n % 10 == 0: save(D)
            if n % 50 == 0: enrich.log('deep_progress', done=n, of=len(todo), owners=done[1], errors=done[2])
            if n % 200 == 0: bake()
            time.sleep(14)
        with LOCK: alive[0] -= 1
    ts = [threading.Thread(target=work, args=ln, daemon=True) for ln in lanes]
    for i, t in enumerate(ts): t.start(); time.sleep(3)
    for t in ts: t.join()
    save(D); bake(); enrich.log('deep_done', done=done[0], owners=done[1], errors=done[2], left=q.qsize()); print('deep done', done, 'left', q.qsize())

def stats():
    D = load(); R = [d.get('r') or {} for d in D.values() if 'deep_at' in d]
    c = lambda k: sum(1 for r in R if r.get(k))
    print(json.dumps({'about_from_site': sum(1 for d in D.values() if d.get('ab')), 'researched': len(R), 'owner': c('owner'), 'closed': sum(1 for r in R if r.get('still_open') is False),
                      'open_confirmed': sum(1 for r in R if r.get('still_open') is True), 'year': c('since_year'), 'instagram': c('instagram'), 'facebook': c('facebook'),
                      'linkedin': c('linkedin'), 'website': c('website'), 'website_loads': c('web_ok'), 'email': c('email'), 'about': c('about')}))

if __name__ == '__main__':
    a = sys.argv[1] if len(sys.argv) > 1 else 'stats'
    if a == 'desc': desc()
    elif a == 'deep': deep(int(sys.argv[2]) if len(sys.argv) > 2 else None)
    else: stats()
