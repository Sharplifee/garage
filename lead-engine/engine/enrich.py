"""Company-card enrichment, phase A: everything a business states on its own website.
For every lead: is the site up, every email, every profile link (Instagram, Facebook, LinkedIn, TikTok, YouTube, X, Yelp,
Pinterest), founder / owner as stated in page data or page text, and the year it started. Results are resumable in
enrich/site.json. Usage: enrich.py crawl | owners | push | stats"""
import os,sys,re,json,time,html,threading,urllib.request,urllib.parse,ssl,datetime as dt,concurrent.futures as cf
LE=os.environ.get('LE_HOME',os.path.dirname(os.path.dirname(os.path.abspath(__file__))));sys.path.insert(0,LE+'/engine')
from keys import secret,SB
OUT=LE+'/enrich/site.json';LOG=LE+'/enrich/events.log'
UA={'User-Agent':'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36','Accept-Language':'en-US,en;q=0.9','Accept':'text/html,application/xhtml+xml'}
CTX=ssl.create_default_context();CTX.check_hostname=False;CTX.verify_mode=ssl.CERT_NONE
LOCK=threading.Lock()
def log(ev,**kw):
    with LOCK:open(LOG,'a').write(json.dumps({'at':dt.datetime.utcnow().isoformat()+'Z','ev':ev,**kw})+'\n')
def sb(path,method='GET',body=None,extra=None):
    k=secret();h={'apikey':k,'Authorization':'Bearer '+k,'Content-Type':'application/json',**(extra or {})}
    r=urllib.request.urlopen(urllib.request.Request(SB+'/rest/v1/'+path,method=method,data=json.dumps(body).encode() if body is not None else None,headers=h),timeout=60)
    t=r.read();return json.loads(t) if t else None
def leads():
    out=[]
    for off in range(0,20000,1000):
        rows=sb(f'lead_engine_leads?select=id,name,niche,city,address,phone,website,site_kind,social,alive,profile&order=id&limit=1000&offset={off}')
        out+=rows
        if len(rows)<1000:break
    return out
def fetch(u,t=14,cap=700000):
    try:
        r=urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=t,context=CTX)
        ct=r.headers.get('content-type','')
        if 'html' not in ct and 'text' not in ct:return r.status,r.geturl(),''
        b=r.read(cap);enc=(re.search(r'charset=([\w-]+)',ct) or [None,'utf-8'])[1]
        try:return r.status,r.geturl(),b.decode(enc,'ignore')
        except LookupError:return r.status,r.geturl(),b.decode('utf-8','ignore')
    except urllib.error.HTTPError as e:return e.code,u,''
    except Exception as e:return 0,u,''
SOC={'ig':r'instagram\.com','fb':r'(?:facebook|fb)\.com','li':r'linkedin\.com','tt':r'tiktok\.com','yt':r'youtube\.com','x':r'(?:twitter|x)\.com','yelp':r'yelp\.com','pin':r'pinterest\.com'}
BAD=re.compile(r'/(sharer|share|intent|plugins|dialog|tr|hashtag|explore|p|reel|reels|watch|embed|login|signup|policy|policies|privacy|legal|help|about|home\.php|photo\.php|events|groups|pages/create|shareArticle|pin/create|search|results|playlist|feed|company/(?:wix|squarespace|godaddy|weebly|shopify))(?:[/?#.]|$)',re.I)
PLAT=re.compile(r'^(wix|wixcom|squarespace|godaddy|weebly|shopify|wordpress|wordpressdotcom|vagaro|glossgenius|booksy|square|yelp|google|facebook|instagram|linktree|mindbody|schedulicity|styleseat|fresha|toast|toasttab|doordash|grubhub|ubereats|canva|mailchimp|constantcontact|bbb|nextdoor)$',re.I)
PLATSUB=re.compile(r'(vagaro|glossgenius|booksy|squareup|squarespace|wix|godaddy|weebly|shopify|wordpress|mindbody|schedulicity|styleseat|fresha|toasttab|doordash|grubhub|ubereats|linktree|canva|mailchimp|nextdoor|setmore|acuity|calendly|janeapp|zenoti|joinblvd|mangomint|phorest|dripos|clover|opentable|resy|tripadvisor|thumbtack|angi|houzz|yellowpages|mapquest|eventbrite|google|yelp|facebook|instagram|tiktok|youtube|twitter|pinterest|linkedin|daysmart|salonbiz|gettimely|square|shopkeep|lightspeed|kajabi|thinkific|bigcartel|etsy|amazon|paypal|venmo|stripe|duda|jimdo|site123|webflow|hibu|thryv|yext|birdeye|podium|housecallpro|jobber|servicetitan)',re.I)
def norm_soc(k,u):
    u=html.unescape(u).split('#')[0].strip().rstrip('/\\').replace('\\/','/')
    m=re.match(r'https?://(?:[\w-]+\.)?(?:'+SOC[k]+r')/(.*)$',u,re.I)
    if not m:return None
    path=m.group(1);
    if not path or BAD.search('/'+path):return None
    path=path.split('?')[0] if k not in('fb','yt') or 'profile.php' not in path else path
    path=re.sub(r'/(featured|videos|about|posts|reviews|photos)/?$','',path);seg=path.strip('/').split('/')
    if re.fullmatch(r'\d{1,5}|fbml|fb-answers',seg[0]) or (seg[0] in('pages','people') and len(seg)<3):return None
    if k=='li' and seg[0] not in('company','in','showcase'):return None
    if k=='yt' and not(seg[0].startswith('@') or seg[0] in('channel','c','user')):return None
    if k=='yelp' and seg[0]!='biz':return None
    if k=='tt' and not seg[0].startswith('@'):return None
    handle=seg[1] if k in('li','yelp') or (k=='yt' and not seg[0].startswith('@')) else seg[0]
    if PLAT.match(handle.lstrip('@')) or PLATSUB.search(handle):return None
    host={'ig':'instagram.com','fb':'facebook.com','li':'linkedin.com','tt':'tiktok.com','yt':'youtube.com','x':'x.com','yelp':'yelp.com','pin':'pinterest.com'}[k]
    keep=path.strip('/') if ('profile.php' in path or k in('li','yelp','yt')) else seg[0]
    if k=='fb' and seg[0] in('people','pages') and len(seg)>2:keep='/'.join(seg[:3])
    return 'https://www.'+host+'/'+keep
EMAIL=re.compile(r'[A-Za-z0-9._%+-]{1,40}@[A-Za-z0-9-]{1,40}(?:\.[A-Za-z0-9-]{1,30})*\.[A-Za-z]{2,10}')
EBAD=re.compile(r'(example|domain|email|yourname|sentry|wixpress|godaddy|squarespace|schema|w3|png|jpg|jpeg|gif|webp|svg|\.js|\.css|placeholder|mailservice\.com|test@|user@|name@|noreply|no-reply|donotreply|@2x|core-js|lodash|jquery|bootstrap|filler@|mysite|address\.com|website\.com|company\.com|latofonts|fontawesome|typekit|shopify\.com|sample|@(?:[\w-]+\.)*(?:vagaro|glossgenius|booksy|squareup|squarespace|wix|godaddy|weebly|mindbodyonline|schedulicity|styleseat|fresha|toasttab|linktr|setmore|acuityscheduling|calendly|zenoti|joinblvd|mangomint|phorest|opentable|resy|yelp|google|facebook|instagram|daysmart|gettimely|kajabi|webflow|hibu|thryv|birdeye|podium|housecallpro|getjobber|duda|jimdo|sentry|cloudflare|apple|microsoft)\.)',re.I)
def emails(t):
    t=html.unescape(urllib.parse.unquote(t));out=[]
    for e in EMAIL.findall(t):
        e=e.strip('.').lower()
        if EBAD.search(e) or e.split('.')[-1] in('png','jpg','gif','js','css','webp','svg') or len(e)>60:continue
        if e not in out:out.append(e)
    return out[:6]
def text_of(h):
    h=re.sub(r'(?is)<(script|style|noscript|svg|head)[^>]*>.*?</\1>',' ',h);h=re.sub(r'(?s)<[^>]+>',' ',h);return re.sub(r'\s+',' ',html.unescape(h)).strip()
def ld(h):
    out={}
    for m in re.finditer(r'(?is)<script[^>]*application/ld\+json[^>]*>(.*?)</script>',h):
        try:j=json.loads(m.group(1).strip())
        except Exception:continue
        st=[j]
        while st:
            o=st.pop()
            if isinstance(o,list):st+=o;continue
            if not isinstance(o,dict):continue
            st+=[v for v in o.values() if isinstance(v,(dict,list))]
            for key in('founder','founders','owner'):
                f=o.get(key)
                for x in (f if isinstance(f,list) else [f]):
                    n=x.get('name') if isinstance(x,dict) else x if isinstance(x,str) else None
                    if n and 3<len(n)<50 and ' ' in n.strip():out.setdefault('founder',n.strip())
            if o.get('foundingDate'):
                y=re.search(r'(19|20)\d\d',str(o['foundingDate']))
                if y:out.setdefault('year',int(y.group(0)))
            if isinstance(o.get('email'),str):out.setdefault('email',o['email'].replace('mailto:','').lower())
            sa=o.get('sameAs');
            if sa:out.setdefault('sameAs',[]).extend(sa if isinstance(sa,list) else [sa])
    return out
YEAR=re.compile(r'(?i)\b(?:since|est\.?|established(?: in)?|founded(?: in)?|opened(?: in| its doors in)?|serving [\w ,]{0,40} since|in business since)\s*:?\s*((?:19|20)\d\d)\b')
OWN=re.compile(r'(?i)\b(owner|co-owner|founder|co-founder|founded by|owned by|owned and operated|proprietor|my name is|meet the|about me|i\'m |i am |our story|family[- ]owned)\b')
def is_social(u):return bool(re.search(r'(instagram|facebook|fb|linktr|tiktok)\.(com|ee)',u or '',re.I))
def one(l):
    r={'at':dt.datetime.utcnow().isoformat()+'Z','soc':{},'emails':[]}
    for k,v in (l.get('social') or {}).items():
        if isinstance(v,dict):v=v.get('h')
        if k in('ig','fb','tt') and v and str(v) not in('pages','people','fb-answers','profile.php'):
            u=v if str(v).startswith('http') else 'https://www.'+{'ig':'instagram.com','fb':'facebook.com','tt':'tiktok.com'}[k]+'/'+str(v).lstrip('@' if k!='tt' else '')
            r['soc'][k]=[u,'listing']
    w=(l.get('website') or '').strip()
    if w and is_social(w):
        for k in SOC:
            n=norm_soc(k,w)
            if n:r['soc'].setdefault(k,[n,'listing'])
        r['site']='social';return l['id'],r
    if not w:r['site']='none';return l['id'],r
    if not w.startswith('http'):w='http://'+w
    s,final,h=fetch(w)
    if not h and w.startswith('https://'):s,final,h=fetch('http://'+w[8:])
    r['http']=s;r['final']=final
    if not h:r['site']='dead';return l['id'],r
    host=urllib.parse.urlparse(final).netloc;dom=lambda x:'.'.join(x.lower().split(':')[0].split('.')[-2:])
    if dom(host)!=dom(urllib.parse.urlparse(w).netloc):
        toks=[t for t in re.findall(r'[a-z]{3,}',l['name'].lower()) if t not in('salon','studio','shop','with','llc','the','and','company','design','beauty','hair','nails','store','inc')]
        tl=re.sub(r'[^a-z]','',text_of(h).lower()[:6000])
        if not toks or sum(t in tl for t in toks)<max(1,(len(toks)+1)//2):r['site']='redirected';return l['id'],r
    r['site']='up';pages=[h]
    cand=[]
    for m in re.finditer(r'(?is)<a\s[^>]*href=["\']([^"\'#]+)["\'][^>]*>(.*?)</a>',h):
        href,txt=m.group(1),re.sub('<[^>]+>','',m.group(2))[:40]
        if re.search(r'(?i)(contact|about|our-story|story|team|meet|owner|who-we-are|bio)',href+' '+txt):
            u=urllib.parse.urljoin(final,href)
            if urllib.parse.urlparse(u).netloc==host and u.rstrip('/')!=final.rstrip('/') and u not in cand and not re.search(r'\.(pdf|jpg|png)$',u,re.I):cand.append(u)
    cand.sort(key=lambda u:0 if re.search(r'(?i)about|story|owner|team|meet',u) else 1)
    for u in cand[:3]:
        s2,f2,h2=fetch(u,t=10,cap=400000)
        if h2:pages.append(h2)
    allh='\n'.join(pages)
    for k in SOC:
        for m in re.finditer(r'https?:(?://|\\/\\/)(?:[\w-]+\.)?(?:'+SOC[k]+r')(?:/|\\/)[^\s"\'<>)]+',allh,re.I):
            n=norm_soc(k,m.group(0))
            if n:r['soc'].setdefault(k,[n,'their site']);break
    j=ld(allh)
    for u in j.get('sameAs',[]):
        for k in SOC:
            n=norm_soc(k,str(u))
            if n:r['soc'].setdefault(k,[n,'their site'])
    em=[]
    for m in re.finditer(r'(?i)mailto:([^"\'?>\s]+)',allh):em+=emails(m.group(1))
    if j.get('email'):em+=emails(j['email'])
    em+=emails(text_of(allh))
    r['emails']=list(dict.fromkeys(em))[:5]
    txt=text_of(allh);y=YEAR.search(txt)
    if j.get('year'):r['year']=j['year']
    elif y and 1900<int(y.group(1))<=dt.date.today().year:r['year']=int(y.group(1))
    if j.get('founder'):r['owner']=[j['founder'],'Owner / founder','their site (page data)']
    sn=[]
    for m in OWN.finditer(txt):
        a=max(0,m.start()-260);b=min(len(txt),m.end()+340)
        if not sn or a>sn[-1][1]:sn.append([a,b])
        else:sn[-1][1]=b
        if sum(y-x for x,y in sn)>3200:break
    if sn:r['otext']=' … '.join(txt[a:b] for a,b in sn)[:3600]
    cp=re.search(r'(?i)(?:©|&copy;|copyright)\s*(?:\d{4}\s*[-–]\s*)?((?:19|20)\d\d)',allh)
    if cp:r['copy']=int(cp.group(1))
    return l['id'],r
def load():return json.load(open(OUT)) if os.path.exists(OUT) else {}
def save(d):
    with LOCK:
        json.dump(d,open(OUT+'.tmp','w'));os.replace(OUT+'.tmp',OUT)
def crawl():
    L=leads();D=load();todo=[l for l in L if l['id'] not in D];log('crawl_start',total=len(L),todo=len(todo));n=0
    with cf.ThreadPoolExecutor(8) as ex:
        for i,(lid,r) in enumerate(ex.map(lambda l:one(l) if True else None,todo)):
            D[lid]=r;n+=1
            if n%50==0:save(D);log('crawl_progress',done=n,of=len(todo))
    save(D);log('crawl_done',done=n)
# ---- owner names from page text, free models in rotation ----
def llm_lanes():
    lanes=[]
    try:
        g=open(LE+'/leads/.groq').read().strip()
        for m in('qwen/qwen3.8-27b','openai/gpt-oss-120b','openai/gpt-oss-20b'):lanes.append(('https://api.groq.com/openai/v1/chat/completions',g,m,{'reasoning_effort':'none'} if 'qwen' in m else {'reasoning_effort':'low'}))
    except Exception:pass
    try:
        o=open(LE+'/leads/.or').read().strip()
        for m in('google/gemma-4-31b-it:free','google/gemma-4-26b-a4b-it:free'):lanes.append(('https://openrouter.ai/api/v1/chat/completions',o,m,{}))
    except Exception:pass
    return [dict(url=u,key=k,model=m,extra=x,until=0,fails=0) for u,k,m,x in lanes]
def ask(lanes,prompt):
    for _ in range(12):
        now=time.time();ok=[l for l in lanes if l['until']<=now]
        if not ok:
            w=min(l['until'] for l in lanes)-now
            if w>900:return None,'all lanes resting'
            time.sleep(min(60,max(1,w)));continue
        l=min(ok,key=lambda x:x['fails']);body={'model':l['model'],'messages':[{'role':'user','content':prompt}],'temperature':0,'max_tokens':300,**l['extra']}
        try:
            r=urllib.request.urlopen(urllib.request.Request(l['url'],data=json.dumps(body).encode(),headers={'Authorization':'Bearer '+l['key'],'Content-Type':'application/json','User-Agent':'radix-enrich/1.0'}),timeout=60)
            c=json.load(r)['choices'][0]['message'].get('content') or '';l['fails']=0;time.sleep(2.2);return c,l['model']
        except urllib.error.HTTPError as e:
            b=e.read().decode('utf-8','ignore');m=re.search(r'try again in (?:(\d+)h)?(?:(\d+)m)?([\d.]+)s',b);w=(int(m.group(1) or 0)*3600+int(m.group(2) or 0)*60+float(m.group(3))) if m else (60 if e.code==429 else 20)
            l['until']=time.time()+min(w+1,3600*6);l['fails']+=1;log('llm_wait',model=l['model'],code=e.code,wait=round(w))
        except Exception as e:
            l['until']=time.time()+20;l['fails']+=1
    return None,'gave up'
PROMPT="""Text from the website of "{n}", a {t} in {c}, Utah:
\"\"\"{x}\"\"\"
Who owns or founded this business? Answer ONLY if the text states it outright. Reply with JSON only:
{{"name": full name or null, "role": "Owner"|"Founder"|"Co-owner"|other or null, "quote": the exact words from the text that show it, or null}}
Use null for everything if the text does not clearly name the owner or founder. A staff member, stylist, reviewer or customer is not the owner. Never guess."""
def owners():
    L={l['id']:l for l in leads()};D=load();lanes=llm_lanes();todo=[i for i,r in D.items() if r.get('otext') and not r.get('owner') and 'ochk' not in r and i in L]
    log('owners_start',todo=len(todo),lanes=[l['model'] for l in lanes]);n=f=0
    for i in todo:
        l=L[i];r=D[i];c,by=ask(lanes,PROMPT.format(n=l['name'],t=l.get('niche') or 'business',c=l.get('city') or '',x=r['otext'][:3000]))
        if c is None:log('owners_pause',why=by,done=n);break
        r['ochk']=by;m=re.search(r'\{.*\}',c,re.S)
        try:
            j=json.loads(m.group(0)) if m else {};nm=(j.get('name') or '').strip();q=(j.get('quote') or '').strip()
            parts=[p for p in re.split(r'\s+',nm) if len(p)>1]
            if nm and 1<len(parts)<5 and all(p.lower().strip('.,') in r['otext'].lower() for p in parts) and not re.search(r'(?i)\b(llc|inc|salon|studio|team|staff|company)\b',nm):
                r['owner']=[nm,(j.get('role') or 'Owner')[:30],'their site'];r['oquote']=q[:200];f+=1
        except Exception:pass
        n+=1
        if n%20==0:save(D);log('owners_progress',done=n,of=len(todo),found=f)
    save(D);log('owners_done',done=n,found=f)
def stats():
    D=load();n=len(D);c=lambda f:sum(1 for r in D.values() if f(r))
    s=dict(checked=n,site_up=c(lambda r:r.get('site')=='up'),site_dead=c(lambda r:r.get('site')=='dead'),email=c(lambda r:r.get('emails')),owner=c(lambda r:r.get('owner')),year=c(lambda r:r.get('year')),otext=c(lambda r:r.get('otext')),ochk=c(lambda r:'ochk' in r),**{k:c(lambda r,k=k:k in r.get('soc',{})) for k in SOC},any_profile=c(lambda r:r.get('soc')))
    print(json.dumps(s));return s
def push():
    """Write the findings onto each lead (social + profile.card) so the app and every other tool reads one place."""
    L={l['id']:l for l in leads()};D=load();n=0
    def up(i):
        l=L.get(i);r=D[i]
        if not l:return 0
        soc=dict(l.get('social') or {});prof=dict(l.get('profile') or {})
        card={'checked_at':r['at'],'site':r.get('site'),'links':{k:{'url':v[0],'from':v[1]} for k,v in r.get('soc',{}).items()},'emails':r.get('emails',[])}
        if r.get('year'):card['year_started']=r['year']
        if r.get('owner'):card['owner']={'name':r['owner'][0],'role':r['owner'][1],'from':r['owner'][2],'quote':r.get('oquote')}
        if prof.get('card')==card:return 0
        prof['card']=card
        try:sb('lead_engine_leads?id=eq.'+urllib.parse.quote(i),'PATCH',{'profile':prof},{'Prefer':'return=minimal'});return 1
        except Exception as e:log('push_fail',id=i,err=str(e)[:120]);return 0
    with cf.ThreadPoolExecutor(6) as ex:n=sum(ex.map(up,list(D)))
    log('push_done',rows=n);print('pushed',n)
def fix():
    """Re-crawl entries whose links were mis-read (namespace links, bare /pages, listing handles stored as objects)."""
    D=load();bad=[i for i,r in D.items() if any(re.search(r"\{|/(?:\d{4}|pages|people|fbml|fb-answers)/?$|/(featured|videos)$",v[0]) for v in r.get('soc',{}).values()) or any('mailservice' in e for e in r.get('emails',[]))]
    keep={i:{k:D[i][k] for k in('owner','oquote','ochk') if k in D[i]} for i in bad}
    L={l['id']:l for l in leads()}
    with cf.ThreadPoolExecutor(8) as ex:
        for lid,r in ex.map(one,[L[i] for i in bad if i in L]):
            r.update({k:v for k,v in keep[lid].items() if k not in r});D[lid]=r
    save(D);log('fix_done',recrawled=len(bad));print('fix',len(bad))
def clean():
    """Drop platform-owned links and emails that slipped in, and re-check sites that land on a different domain."""
    D=load();L={l['id']:l for l in leads()};a=b=c=0
    for i,r in D.items():
        for k in list(r.get('soc',{})):
            u=r['soc'][k][0];h=u.rstrip('/').split('/')[-1] if k not in('li','yelp') else u
            if r['soc'][k][1]!='listing' and (PLATSUB.search(u.split('.com/',1)[-1]) ):del r['soc'][k];a+=1
        e2=[e for e in r.get('emails',[]) if not EBAD.search(e)];b+=len(r.get('emails',[]))-len(e2);r['emails']=e2
    dom=lambda x:'.'.join(urllib.parse.urlparse(x).netloc.lower().split(':')[0].split('.')[-2:])
    redo=[L[i] for i,r in D.items() if i in L and r.get('final') and L[i].get('website') and dom(r['final'])!=dom(L[i]['website'] if L[i]['website'].startswith('http') else 'http://'+L[i]['website'])]
    with cf.ThreadPoolExecutor(8) as ex:
        for lid,r in ex.map(one,redo):D[lid]=r;c+=1
    save(D);log('clean_done',links_dropped=a,emails_dropped=b,rechecked=c);print('clean',a,b,c)
if __name__=='__main__':
    {'fix':fix,'clean':clean,'crawl':crawl,'owners':owners,'push':push,'stats':stats}[sys.argv[1]]()
