"""Merge the latest company-card research into the staged Radix page and publish it.
Reads Supabase Storage lead-engine/deploy/radix-review.html (the page as built) and lead-engine/enrich/site.json,
fills each lead's email, profile links, owner and start year, then deploys to the Vercel projects named on the command line."""
import json,re,sys,base64,hashlib,time,urllib.request
sys.path.insert(0,'/srv/projects/lead-engine/engine');from keys import secret,SB
k=secret();H={'apikey':k,'Authorization':'Bearer '+k}
html=urllib.request.urlopen(urllib.request.Request(SB+'/storage/v1/object/lead-engine/deploy/radix-review.html',headers=H)).read().decode()
E=json.load(open('/srv/projects/lead-engine/enrich/site.json'))
i=html.index('const DATA=JSON.parse(');j=html.index('\n',i);line=html[i:j];tail=''
if line.rstrip().endswith('</script>'):tail='</script>';line=line.rstrip()[:-9]
assert line.endswith(');'),line[-30:]
lit=line[len('const DATA=JSON.parse('):-2];D=json.loads(json.loads(lit))
n=dict(email=0,links=0,owner=0,year=0)
for l in D['leads']:
    r=E.get(l['id'])
    if not r:continue
    em=[e for e in r.get('emails',[]) if not re.search(r'mailservice\.com|@hsc\.utah\.edu',e)]
    if em:l['email']=em[0];l['emails']=em;n['email']+=1
    lk={k2:v[0] for k2,v in (r.get('soc') or {}).items() if not re.search(r"\{|%7B|/(?:\d{4}|pages|people|fbml|fb-answers)/?$",v[0])}
    for k2 in lk:lk[k2]=re.sub(r'/(featured|videos|about|posts|reviews)/?$','',lk[k2])
    if lk:l['lk']=lk;n['links']+=1
    if r.get('year'):l['yr']=r['year'];n['year']+=1
    if r.get('owner') and not (l.get('cname') or l.get('owner')):
        l['cname']=r['owner'][0];l['crole']=r['owner'][1];l['csrc']=r['owner'][2];l['cconf']='High';n['owner']+=1

# ---- phase B research (enrich/deep.json): what the business is, owner, open/closed, year, profiles, real website, email
import os
sys.path.insert(0,'/srv/projects/lead-engine/engine')
DPATH='/srv/projects/lead-engine/enrich/deep.json'
m2=dict(about=0,owner=0,links=0,year=0,email=0,site_found=0,back_up=0,closed=0)
if os.path.exists(DPATH):
    import enrich as _en
    DP=json.load(open(DPATH));keep=[]
    BADN=re.compile(r"(?i)^(owner|unknown|n/?a|none|null|not (found|available|listed)|the owner|manager|staff|team)$")
    def okname(nm,biz):
        if not isinstance(nm,str):return None
        nm=re.sub(r'\s+',' ',nm).strip(' .,-')
        if not (2<len(nm)<45) or BADN.match(nm) or re.search(r'\d|@|http|llc|inc\b',nm,re.I):return None
        if re.sub(r'[^a-z]','',nm.lower())==re.sub(r'[^a-z]','',biz.lower()):return None
        if len(nm.split())>5:return None
        return nm
    def clean(t,n=170):
        t=re.sub(r'\s+',' ',str(t)).strip()
        return t if len(t)<=n else t[:n].rsplit(' ',1)[0]+'…'
    for l in D['leads']:
        d=DP.get(l['id']) or {};r=d.get('r') or {}
        if r.get('still_open') is False and r.get('open_evidence'):
            m2['closed']+=1;continue
        ab=r.get('about') or d.get('ab')
        if ab and len(str(ab))>20:l['ab']=clean(ab);m2['about']+=1
        nm=okname(r.get('owner'),l['name'])
        if nm and not (l.get('cname') or l.get('owner')):
            first=len(nm.split())==1
            l['cname']=nm;l['crole']=(clean(r.get('role') or 'Owner',40))+(' · first name only' if first else '');l['csrc']=r.get('owner_source') if isinstance(r.get('owner_source'),str) and r['owner_source'].startswith('http') else None;l['cconf']='Medium';m2['owner']+=1
        lk=dict(l.get('lk') or {});added=False
        for k,f in (('ig','instagram'),('fb','facebook'),('li','linkedin'),('tt','tiktok'),('yelp','yelp')):
            u=r.get(f)
            if k in lk or not isinstance(u,str) or not u.startswith('http'):continue
            nu=_en.norm_soc(k,u)
            if nu:lk[k]=nu;added=True
        if added:l['lk']=lk;m2['links']+=1
        y=r.get('since_year')
        try:y=int(y)
        except Exception:y=None
        if y and 1850<=y<=2026 and not l.get('yr'):l['yr']=y;m2['year']+=1
        em=r.get('email')
        if isinstance(em,str) and re.fullmatch(r'[A-Za-z0-9._%+-]{1,40}@[A-Za-z0-9.-]{3,60}\.[A-Za-z]{2,10}',em) and not l.get('email'):
            l['email']=em.lower();l['emails']=[em.lower()];m2['email']+=1
        w=r.get('website')
        if r.get('web_ok') and isinstance(w,str) and (l.get('sk') in ('none','social') or not l.get('web') or re.search(r'instagram\.com|facebook\.com',l.get('web') or '',re.I)):
            l['web']=w;l['sk']='found';l['pres']='Website';m2['site_found']+=1
        elif l.get('sk') in ('down','dead') and (E.get(l['id']) or {}).get('site')=='up':
            l['sk']='found';m2['back_up']+=1
        keep.append(l)
    D['leads']=keep
print('research merged',m2,'leads on the page',len(D['leads']))
out=html[:i]+'const DATA=JSON.parse('+json.dumps(json.dumps(D,ensure_ascii=False,separators=(',',':')),ensure_ascii=False).replace('</','<\\/').replace('\u2028','\\u2028').replace('\u2029','\\u2029')+');'+tail+html[j:]
print('merged',n,'of',len(D['leads']),'leads; page md5',hashlib.md5(out.encode()).hexdigest(),len(out))
vt=json.load(urllib.request.urlopen(urllib.request.Request(SB+'/rest/v1/credentials_registry?select=value&id=eq.37',headers=H)))[0]['value'].strip()
T='?teamId=team_q46WuBLlBmUi7goBwmqTPZpI';ids=[]
for name in sys.argv[1:]:
    body=json.dumps({'name':name,'target':'production','projectSettings':{'framework':None},'files':[{'file':'index.html','data':base64.b64encode(out.encode()).decode(),'encoding':'base64'}]}).encode()
    jj=json.load(urllib.request.urlopen(urllib.request.Request('https://api.vercel.com/v13/deployments'+T+'&skipAutoDetectionConfirmation=1',data=body,headers={'Authorization':'Bearer '+vt,'Content-Type':'application/json'}),timeout=180));ids.append((name,jj['id']))
for name,did in ids:
    for _ in range(30):
        d=json.load(urllib.request.urlopen(urllib.request.Request('https://api.vercel.com/v13/deployments/'+did+T,headers={'Authorization':'Bearer '+vt})))
        if d['readyState'] in ('READY','ERROR'):break
        time.sleep(4)
    print(name,d['readyState'])
