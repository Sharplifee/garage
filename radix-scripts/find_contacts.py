"""Find the owner/manager to ask for, for every business on upcoming send days (public business sources only).
Calls the radix-desk backend's find_contact action one business at a time. Safe to re-run: skips ones already checked."""
import json,sys,time,urllib.request
sys.path.insert(0,'/srv/projects/lead-engine/engine');from keys import secret,SB
k=secret();H={"apikey":k,"Authorization":"Bearer "+k}
limit=int(sys.argv[1]) if len(sys.argv)>1 else 60
rows=json.load(urllib.request.urlopen(urllib.request.Request(SB+f"/rest/v1/radix_pipeline?select=lead_id,send_date&contact_checked_at=is.null&send_date=not.is.null&order=send_date.asc,p_close.desc&limit={limit}",headers=H)))
found=0
for i,r in enumerate(rows):
  try:
    j=json.load(urllib.request.urlopen(urllib.request.Request(SB+"/functions/v1/radix-desk",data=json.dumps({"action":"find_contact","id":r["lead_id"]}).encode(),headers={"Content-Type":"application/json"}),timeout=120))
    f=j.get("found") or {};ok=bool(f.get("name")) and (f.get("confidence") or 0)>=0.6;found+=ok
    print(i+1,r["send_date"],j["deal"]["name"][:40],"->",f.get("name") if ok else "-",f.get("role") if ok else "",flush=True)
  except Exception as e: print(i+1,"ERR",e,flush=True)
  time.sleep(1.5)
print("done",found,"of",len(rows))
