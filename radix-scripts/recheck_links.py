"""Re-check every vetted lead labeled no-website / Facebook-only / Instagram-only for a real website hiding in its
Instagram bio (captured link), link-in-bio pages (Linktree etc.), and free starter addresses (vercel.app, wixsite...).
Updates the lead, logs every change to radix_events (kind link_check). Safe to re-run."""
import json,re,sys,time,urllib.request,urllib.parse,html,datetime
sys.path.insert(0,'/srv/projects/lead-engine/engine');from keys import secret,SB
k=secret();H={"apikey":k,"Authorization":"Bearer "+k,"Content-Type":"application/json"}
LE='/srv/projects/lead-engine/social/'
ig=json.load(open(LE+'ig.json'))
UA={"User-Agent":"Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131 Safari/537.36"}
SOCIAL=re.compile(r'(instagram|facebook|fb\.me|tiktok|twitter|x\.com|youtube|youtu\.be|pinterest|threads\.net|snapchat|wa\.me|whatsapp|t\.me|linkedin|google\.|goo\.gl|apple\.com|spotify|venmo|cash\.app|paypal)',re.I)
LINKPAGE=re.compile(r'(linktr\.ee|beacons\.ai|lnk\.bio|linkin\.bio|campsite\.bio|tap\.bio|msha\.ke|solo\.to|bio\.site|hoo\.be|stan\.store|linkpop|komi\.io|later\.com/|milkshake|bento\.me|carrd\.co/)',re.I)
BOOK=re.compile(r'(gocheckin|groomer\.io|usesession|revfluent|thebeautyconnective|myonlineappointment|mysalononline|hotplate\.com|square\.site/book|vagaro|glossgenius|booksy|styleseat|schedulicity|setmore|fresha|squareup\.com/appointments|book\.squareup|acuityscheduling|calendly|mindbodyonline|boulevard|etsy\.com|amazon\.com|poshmark|depop|toasttab|doordash|ubereats|grubhub|gofundme|clover\.com|square\.link|ordering\.app)',re.I)
STARTER=re.compile(r'\.(vercel\.app|netlify\.app|wixsite\.com|square\.site|godaddysites\.com|weebly\.com|wordpress\.com|carrd\.co|mystrikingly\.com|webflow\.io|github\.io|business\.site|framer\.website|framer\.ai|myshopify\.com|jimdosite\.com|site123\.me|squarespace\.com|my\.canva\.site|canva\.site|webnode\.page|blogspot\.com|ueniweb\.com|wix\.com)(/|$)',re.I)
def get(u,t=20):
  r=urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=t);b=r.read(600000);return r.geturl(),r.status,b.decode('utf-8','ignore')
def kind(u):
  if LINKPAGE.search(u):return 'link page'
  if BOOK.search(u):return 'booking/shop page'
  if SOCIAL.search(u):return 'social'
  if STARTER.search(urllib.parse.urlsplit(u).netloc+'/'):return 'starter'
  return 'own'
def check(u,depth=0):
  if not u.startswith('http'):u='https://'+u
  try:fin,st,body=get(u)
  except Exception as e:return {'url':u,'kind':kind(u),'alive':False,'err':str(e)[:120]}
  kd=kind(fin);res={'url':u,'final':fin,'kind':kd,'alive':st<400}
  if kd=='link page' and depth==0:
    links=[html.unescape(x) for x in re.findall(r'href="(https?://[^"]+)"',body)]
    inner=[]
    for l in links:
      kk=kind(l)
      if kk in('own','starter','booking/shop page') and not LINKPAGE.search(l) and l not in inner:inner.append(l)
    res['inner']=inner[:8]
    for l in inner:
      if kind(l) in('own','starter'):
        sub=check(l,1)
        if sub.get('alive'):res['site']=sub;break
  return res
def rest(path,method='GET',data=None):
  r=urllib.request.urlopen(urllib.request.Request(SB+'/rest/v1/'+path,method=method,data=json.dumps(data).encode() if data is not None else None,headers={**H,"Prefer":"return=minimal"}),timeout=60)
  b=r.read();return json.loads(b) if b else None
leads=[]
off=0
while True:
  q=f"lead_engine_leads?select=id,name,city,website,presence,site_kind,social,signals,profile,tier,alive,phone,vision&tier=in.(A,B)&or=(presence.neq.Website,site_kind.in.(social,none))&order=id&limit=1000&offset={off}"
  b=rest(q);leads+=b;off+=1000
  if len(b)<1000:break
print('leads to re-check',len(leads),flush=True)
stats={}
import os
OVP='/srv/projects/lead-engine/leads/overrides.json'
OV=json.load(open(OVP)) if os.path.exists(OVP) else {}
now=datetime.datetime.utcnow().isoformat()+'Z'
for i,l in enumerate(leads):
  so=l.get('social') or {};cands=[]
  h=((so.get('ig') or {}).get('h') or '').lower()
  w=l.get('website') or ''
  if not h and 'instagram.com/' in w: h=w.split('instagram.com/')[1].strip('/').split('/')[0].split('?')[0].lower()
  if h and ig.get(h,{}).get('bio'):cands.append(('Instagram bio',ig[h]['bio']))
  if w and kind(w) in('own','starter','link page','booking/shop page'):cands.append(('Google listing',w))
  found=None;notes=[]
  for src,u in cands:
    r=check(u);r['source']=src;notes.append(r)
    site=r if r['kind'] in('own','starter') and r.get('alive') else r.get('site')
    if site and site.get('alive'):found=(src,site);break
  if not notes:
    stats['nothing to check']=stats.get('nothing to check',0)+1
    continue
  prof=dict(l.get('profile') or {});prof['link_check']={'at':now,'checked':notes}
  upd={'profile':prof}
  if found:
    src,site=found;fin=site.get('final') or site['url'];sk=kind(fin)
    sig=list(l.get('signals') or [])
    label='Has a website on a free web address' if sk=='starter' else 'Has its own website'
    sig.append([label,f"Found through their {src}: {fin}. Earlier this was missed and the business was labeled {l.get('presence')}."])
    upd.update({'website':fin,'presence':'Starter site on a free web address' if sk=='starter' else 'Website','site_kind':'starter' if sk=='starter' else 'ok','signals':sig})
    if sk!='starter':upd['vision']=None
    key='starter site found' if sk=='starter' else 'own website found'
  else:
    kinds=[n.get('kind') for n in notes];key='booking or shop page only' if 'booking/shop page' in kinds or any(n.get('inner') for n in notes) else 'no website found'
  ov={'link_check':prof['link_check']}
  if found:
    ov.update({k:upd[k] for k in('website','presence','site_kind')});ov['signal']=upd['signals'][-1];ov['vision_clear']=(sk!='starter')
  OV[l['id']]=ov
  stats[key]=stats.get(key,0)+1
  rest(f"lead_engine_leads?id=eq.{urllib.parse.quote(l['id'])}",'PATCH',upd)
  rest("radix_events",'POST',{"lead_id":l['id'],"kind":"link_check","detail":{"result":key,"before":l.get('presence'),"after":upd.get('presence',l.get('presence')),"website":upd.get('website'),"checked":[{k2:v for k2,v in n.items() if k2 in('source','url','final','kind','alive')} for n in notes]}})
  print(i+1,l['name'][:38],'|',l.get('presence'),'->',key,'|',(found[1].get('final') if found else ''),flush=True)
json.dump(OV,open(OVP,'w'))
print('STATS',json.dumps(stats),'overrides saved',len(OV),flush=True)
