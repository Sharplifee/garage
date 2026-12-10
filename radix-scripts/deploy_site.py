"""Publish the Radix app/website to Vercel (project radix-desk, production).
Reads the staged bundle from Supabase Storage lead-engine/deploy/radix-vdeploy.json and the Vercel token from credentials_registry row 37.
Runs from this server because Vercel's API challenges some cloud sandboxes."""
import json,sys,urllib.request
sys.path.insert(0,'/srv/projects/lead-engine/engine');from keys import secret,SB
k=secret();H={"apikey":k,"Authorization":"Bearer "+k}
body=urllib.request.urlopen(urllib.request.Request(SB+"/storage/v1/object/lead-engine/deploy/radix-vdeploy.json",headers=H)).read()
vt=json.load(urllib.request.urlopen(urllib.request.Request(SB+"/rest/v1/credentials_registry?select=value&id=eq.37",headers=H)))[0]["value"].strip()
r=urllib.request.urlopen(urllib.request.Request("https://api.vercel.com/v13/deployments?teamId=team_q46WuBLlBmUi7goBwmqTPZpI&skipAutoDetectionConfirmation=1",data=body,headers={"Authorization":"Bearer "+vt,"Content-Type":"application/json"}),timeout=120)
j=json.load(r);print(j.get("id"),j.get("readyState"))
