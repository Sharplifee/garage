"""Find the owner / decision maker for every lead in the pipeline from the business's OWN public pages
(home, about, team, contact). Grok only reads the page text; a name is kept only if it appears word-for-word on the page.
Writes contact_name/role/source on radix_pipeline and logs radix_events kind contact_found. Leaves misses unchecked
so the search-based finder can try them later. Safe to re-run."""
import json,re,sys,time,urllib.request,urllib.parse,html,datetime
sys.path.insert(0,'/srv/projects/lead-engine/engine');from keys import secret,SB
k=secret();H={"apikey":k,"Authorization":"Bearer "+k,"Content-Type":"application/json"}
UA={"User-Agent":"Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131 Safari/537.36"}
def rest(path,method='GET',data=None):
  r=urllib.request.urlopen(urllib.request.Request(SB+'/rest/v1/'+path,method=method,data=json.dumps(data).encode() if data is not None else None,headers={**H,"Prefer":"return=minimal"}),timeout=60);b=r.read();return json.loads(b) if b else None
X=rest("credentials_registry?select=value&id=eq.439")[0]["value"].strip()
SKIP=re.compile(r'(instagram|facebook|tiktok|twitter|youtube|google|linktr\.ee|vagaro|glossgenius|booksy|styleseat|etsy|amazon|yelp)',re.I)
def get(u):
  r=urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=20);return r.geturl(),r.read(800000).decode('utf-8','ignore')
def text(b):
  b=re.sub(r'(?is)<(script|style|noscript|svg)[^>]*>.*?</\1>',' ',b);t=html.unescape(re.sub(r'<[^>]+>',' ',b));return re.sub(r'\s+',' ',t).strip()
def pages(site):
  out=[]
  try:fin,b=get(site)
  except Exception as e:return out
  out.append((fin,text(b)[:6000]))
  links=[]
  for href,lab in re.findall(r'(?is)<a[^>]+href="([^"#]+)"[^>]*>(.*?)</a>',b):
    full=urllib.parse.urljoin(fin,html.unescape(href))
    if urllib.parse.urlsplit(full).netloc!=urllib.parse.urlsplit(fin).netloc:continue
    s=(href+' '+text(lab)).lower()
    if re.search(r'about|team|meet|our-story|story|owner|staff|who-we|founder|contact|bio',s) and full not in links:links.append(full)
  for u in links[:3]:
    try:f2,b2=get(u);out.append((f2,text(b2)[:6000]))
    except Exception:pass
  return out
def grok(name,city,pg):
  doc="\n\n".join(f"PAGE {u}\n{t}" for u,t in pg)[:16000]
  body={"model":"grok-4-fast-non-reasoning","temperature":0,"response_format":{"type":"json_object"},"messages":[
   {"role":"system","content":"You read a small business's own website text and name the person a salesperson should ask for: the owner, founder, or the manager who decides. Only use a person's name that appears word-for-word in the text. Never guess. Reply JSON {\"name\":string|null,\"role\":string|null,\"page\":url|null,\"quote\":short exact phrase from the text naming them|null,\"confidence\":0-1}."},
   {"role":"user","content":f"Business: {name} ({city})\n\n{doc}"}]}
  r=json.load(urllib.request.urlopen(urllib.request.Request("https://api.x.ai/v1/chat/completions",data=json.dumps(body).encode(),headers={"Authorization":"Bearer "+X,"Content-Type":"application/json"}),timeout=90))
  return json.loads(r["choices"][0]["message"]["content"])
rows=[];off=0
while True:
  b=rest(f"radix_pipeline?select=lead_id,contact_name,owner_name,send_date&stage=in.(queued,building,ready,sent,contacted,talking,negotiating)&order=send_date.asc.nullslast&limit=1000&offset={off}");rows+=b;off+=1000
  if len(b)<1000:break
rows=[r for r in rows if not (r.get('contact_name') or r.get('owner_name'))]
ids=[r['lead_id'] for r in rows];L={}
for i in range(0,len(ids),150):
  chunk=",".join('"'+x.replace('"','')+'"' for x in ids[i:i+150])
  for l in rest(f"lead_engine_leads?select=id,name,city,website&id=in.({urllib.parse.quote(chunk)})"):L[l['id']]=l
print('pipeline leads without a contact',len(rows),flush=True)
found=tried=0;now=datetime.datetime.utcnow().isoformat()+'Z'
for i,r in enumerate(rows):
  l=L.get(r['lead_id']);w=(l or {}).get('website') or ''
  if not w or SKIP.search(w):continue
  tried+=1
  try:
    pg=pages(w)
    if not pg:print(i+1,l['name'][:40],'site did not load',flush=True);continue
    j=grok(l['name'],l.get('city'),pg);nm=(j.get('name') or '').strip()
    alltext=" ".join(t for _,t in pg)
    ok=bool(nm) and nm.split()[0] in alltext and (j.get('confidence') or 0)>=0.6
    if ok:
      found+=1
      rest(f"radix_pipeline?lead_id=eq.{urllib.parse.quote(r['lead_id'])}",'PATCH',{"contact_name":nm,"contact_role":j.get('role'),"contact_source":(j.get('page') or pg[0][0]),"contact_checked_at":now})
      rest("radix_events",'POST',{"lead_id":r['lead_id'],"kind":"contact_found","detail":{"name":nm,"role":j.get('role'),"source":j.get('page') or pg[0][0],"quote":j.get('quote'),"via":"own website"}})
    print(i+1,l['name'][:40],'->',nm if ok else '-',j.get('role') if ok else '',flush=True)
  except Exception as e:print(i+1,'ERR',str(e)[:120],flush=True)
  time.sleep(0.5)
print('DONE tried',tried,'found',found,flush=True)
