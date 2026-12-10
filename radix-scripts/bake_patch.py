"""One-time edit of /srv/projects/radix/bake.py: merge enrich/deep.json (phase B research) into the page.
Keeps a backup as bake.py.bak-20261209."""
import shutil
P = '/srv/projects/radix/bake.py'
s = open(P).read()
assert 'deep.json' not in s, 'already patched'
shutil.copy(P, P + '.bak-20261209')
anchor = "out=html[:i]+'const DATA=JSON.parse('"
assert s.count(anchor) == 1
block = r'''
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
'''
s = s.replace(anchor, block + anchor)
open(P, 'w').write(s)
print('bake.py patched')
