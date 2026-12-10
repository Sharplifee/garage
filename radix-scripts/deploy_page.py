"""Publish the staged Radix page (Supabase Storage lead-engine/deploy/radix-review.html) to the review and live Vercel projects."""
import json,urllib.request,base64,hashlib,time,sys
sys.path.insert(0,'/srv/projects/lead-engine/engine');from keys import secret,SB
k=secret();H={'apikey':k,'Authorization':'Bearer '+k}
html=urllib.request.urlopen(urllib.request.Request(SB+'/storage/v1/object/lead-engine/deploy/radix-review.html',headers=H)).read()
print('md5',hashlib.md5(html).hexdigest())
vt=json.load(urllib.request.urlopen(urllib.request.Request(SB+'/rest/v1/credentials_registry?select=value&id=eq.37',headers=H)))[0]['value'].strip()
T='?teamId=team_q46WuBLlBmUi7goBwmqTPZpI'
ids=[]
for name in sys.argv[1:]:
    body=json.dumps({'name':name,'target':'production','projectSettings':{'framework':None},'files':[{'file':'index.html','data':base64.b64encode(html).decode(),'encoding':'base64'}]}).encode()
    j=json.load(urllib.request.urlopen(urllib.request.Request('https://api.vercel.com/v13/deployments'+T+'&skipAutoDetectionConfirmation=1',data=body,headers={'Authorization':'Bearer '+vt,'Content-Type':'application/json'}),timeout=180));ids.append((name,j['id']))
for name,did in ids:
    for i in range(30):
        d=json.load(urllib.request.urlopen(urllib.request.Request('https://api.vercel.com/v13/deployments/'+did+T,headers={'Authorization':'Bearer '+vt})))
        if d['readyState'] in ('READY','ERROR'):break
        time.sleep(4)
    print(name,d['readyState'],d.get('alias'))
