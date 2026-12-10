"""Runs once after Apify's monthly reset (Dec 14): reads Instagram profiles never read before for vetted leads still marked
no-website/Instagram/Facebook, saves their bio links, then re-runs the link re-check and the owner finder. Capped at $3 of plan credit."""
import json,sys,time,urllib.request,subprocess,os
sys.path.insert(0,'/srv/projects/lead-engine/engine');from keys import secret,SB
os.chdir('/srv/projects/lead-engine')
k=secret();H={"apikey":k,"Authorization":"Bearer "+k}
T=open('leads/.tok').read().strip();ig=json.load(open('social/ig.json'))
rows=json.load(urllib.request.urlopen(urllib.request.Request(SB+"/rest/v1/lead_engine_leads?select=social,website&tier=in.(A,B)&presence=in.(%22Instagram%20is%20their%20website%22,%22Facebook%20is%20their%20website%22,%22No%20real%20home%20online%22)&limit=2000",headers=H)))
hs=set()
for r in rows:
  h=((r.get('social') or {}).get('ig') or {}).get('h') or ''
  w=r.get('website') or ''
  if not h and 'instagram.com/' in w:h=w.split('instagram.com/')[1].strip('/').split('/')[0].split('?')[0]
  h=h.lower()
  if h and not ig.get(h,{}).get('bio') and not ig.get(h,{}).get('last'):hs.add(h)
print('profiles to read',len(hs),flush=True)
if hs:
  run=json.load(urllib.request.urlopen(urllib.request.Request("https://api.apify.com/v2/acts/apify~instagram-profile-scraper/runs?maxTotalChargeUsd=3",data=json.dumps({"usernames":sorted(hs)}).encode(),headers={"Authorization":"Bearer "+T,"Content-Type":"application/json"})))["data"]
  for _ in range(120):
    time.sleep(30);st=json.load(urllib.request.urlopen(urllib.request.Request(f"https://api.apify.com/v2/actor-runs/{run['id']}",headers={"Authorization":"Bearer "+T})))["data"]["status"]
    if st not in("READY","RUNNING"):break
  items=json.load(urllib.request.urlopen(urllib.request.Request(f"https://api.apify.com/v2/datasets/{run['defaultDatasetId']}/items?clean=true&format=json",headers={"Authorization":"Bearer "+T}),timeout=180))
  for it in items:
    u=(it.get('username') or '').lower()
    if not u:continue
    ts=[p.get('timestamp') for p in it.get('latestPosts') or [] if p.get('timestamp')]
    ig[u]={'f':it.get('followersCount'),'n':it.get('postsCount'),'last':max(ts) if ts else None,'bio':it.get('externalUrl') or None,'biz':it.get('isBusinessAccount'),'priv':it.get('private'),'name':it.get('fullName')}
  json.dump(ig,open('social/ig.json','w'));print('read',len(items),'with bio link',sum(1 for i in items if i.get('externalUrl')),flush=True)
subprocess.run(["python3","/srv/projects/radix/recheck_links.py"],cwd="/srv/projects/radix")
subprocess.run(["python3","/srv/projects/radix/find_owners_sites.py"],cwd="/srv/projects/radix")
