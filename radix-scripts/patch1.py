"""Radix page patch, Dec 9 2:30 PM: industry grouping in Leads, an at-a-glance line on every lead,
a 'Site to review' group, queue days ordered by industry, stale-lead guard, tab title.
Usage: patch1.py in.html out.html   (refuses to run twice)"""
import sys
src, dst = sys.argv[1], sys.argv[2]
s = open(src, encoding='utf-8').read()
assert 'const VERTS=' not in s, 'already patched'
n = [0]
def rep(a, b, count=1):
    global s
    assert s.count(a) >= 1, 'missing: ' + a[:70]
    if count == 1:
        assert s.count(a) == 1, 'not unique (%d): %s' % (s.count(a), a[:70])
    s = s.replace(a, b); n[0] += 1

rep('<title>Radix (mockup)</title>', '<title>Radix</title>')

# --- state
rep("leadF:'all',leadSort:'score',", "leadF:'all',leadG:'site',leadV:null,leadSort:'score',")

# --- industries + groups
rep("const LGROUPS=[['ok','Dated site'],['down','Site is down'],",
    "const VERTS=[['Pets',/\\bpet|dog|groom|veterinar|kennel|animal/i],['Auto',/auto|\\bcar\\b|tire|mechanic|detailing|body shop|towing|\\brv\\b|motorcycle|transmission|collision/i],"
    "['Beauty & wellness',/salon|nail|hair|barber|lash|brow|\\bspa\\b|esthet|massage|tattoo|beauty|wax|tanning|makeup|skin|piercing/i],"
    "['Food & drink',/restaurant|bakery|cafe|coffee|food|cater|pizza|ice cream|dessert|juice|\\bbar\\b|grill|taco|deli|donut|candy|butcher|brewery|soda/i],"
    "['Health',/dental|dentist|chiropr|physical therap|medical|clinic|optom|doctor|pharmac|therap|counsel|orthodon|acupunct/i],"
    "['Home & trades',/hvac|plumb|electric|roof|landscap|lawn|clean|pest|paint|contractor|construction|handyman|floor|fenc|garage|concrete|remodel|cabinet|window|carpet|tree|pool|locksmith|moving|appliance|builder|welding|sprinkler|excavat/i],"
    "['Fitness & kids',/gym|fitness|yoga|pilates|dance|martial|daycare|preschool|tutor|school|gymnast|swim/i],"
    "['Professional services',/account|law|attorney|insurance|real estate|financial|tax|photograph|print|marketing|consult|event|wedding|\\bdj\\b|travel|sign|notary|videograph/i],"
    "['Shops',/boutique|store|shop|jewel|florist|thrift|gift|furniture|clothing|bike|sporting|music|book|antique|flower|vape|smoke/i]];\n"
    "const vertOf=l=>l._v||(l._v=(VERTS.find(([,re])=>re.test(l.niche||''))||['Other'])[0]);\n"
    "function vertGroups(all){const by={};all.forEach(l=>(by[vertOf(l)]=by[vertOf(l)]||[]).push(l));return Object.keys(by).sort((a,b)=>(a==='Other')-(b==='Other')||by[b].length-by[a].length).map(v=>[v,by[v]])}\n"
    "const LGROUPS=[['ok','Dated site'],['found','Site to review'],['down','Site is down'],")

rep("f==='starter'?l.sk==='starter':true}", "f==='starter'?l.sk==='starter':f==='found'?l.sk==='found':true}")

rep("function leadsBoard(){const all=allLeadRows().slice().sort((a,b)=>b.score-a.score);\n",
    "function leadsBoard(){const all=allLeadRows().slice().sort((a,b)=>b.score-a.score);\n"
    " if(ui.leadG==='ind')return`<div class=\"board lboard\">${vertGroups(all).map(([v,rows])=>`<div class=\"col\"><h4><span class=\"cd\"></span><span>${esc(v)}</span><span class=\"cn\">${fmtN(rows.length)}</span></h4><div class=\"list\">${rows.slice(0,6).map(l=>leadRow(l,false)).join('')}${rows.length>6?`<button class=\"more\" data-act=\"leadV\" data-v=\"${esc(v)}\">See all ${fmtN(rows.length)}</button>`:''}</div></div>`).join('')}</div>`;\n")

# hide a group column that is empty (the new group starts empty)
rep("return`<div class=\"col\"><h4><span class=\"cd\"></span><span>${t}</span><span class=\"cn\">${fmtN(rows.length)}</span></h4><div class=\"list\">${rows.slice(0,6).map(l=>leadRow(l,false)).join('')}",
    "if(f==='found'&&!rows.length)return'';return`<div class=\"col\"><h4><span class=\"cd\"></span><span>${t}</span><span class=\"cn\">${fmtN(rows.length)}</span></h4><div class=\"list\">${rows.slice(0,6).map(l=>leadRow(l,false)).join('')}")

# --- filtering
rep("if(f==='owner'&&!ownerOf(l))return false;",
    "if(f==='found'&&l.sk!=='found')return false;if(f==='owner'&&!ownerOf(l))return false;if(ui.leadV&&vertOf(l)!==ui.leadV)return false;")
rep("a.sort((x,y)=>ui.leadSort==='rating'?", "a.sort((x,y)=>ui.leadSort==='ind'?vertOf(x).localeCompare(vertOf(y))||(x.niche||'').localeCompare(y.niche||'')||y.score-x.score:ui.leadSort==='rating'?")

# --- Leads screen: group switch, industry chips
rep("const F=[['all','All groups'],['ok','Dated site'],['down','Site is down'],",
    "const VG=ui.leadG==='ind'?vertGroups(allLeadRows()):[];\n const F=[['all','All groups'],['ok','Dated site'],['found','Site to review'],['down','Site is down'],")
rep("<div class=\"seg\" role=\"group\" aria-label=\"Sort\">${[['score','Score'],['rating','Rating'],['name','A-Z']].map(([v,t])=>`<button class=\"${ui.leadSort===v?'on':''}\" data-act=\"leadSort\" data-v=\"${v}\">${t}</button>`).join('')}</div></div>",
    "<div class=\"segs\"><div class=\"seg\" role=\"group\" aria-label=\"Group leads by\">${[['site','By website'],['ind','By industry']].map(([v,t])=>`<button class=\"${ui.leadG===v?'on':''}\" data-act=\"leadG\" data-v=\"${v}\">${t}</button>`).join('')}</div>"
    "<div class=\"seg\" role=\"group\" aria-label=\"Sort\">${[['score','Score'],['rating','Rating'],['name','A-Z']].map(([v,t])=>`<button class=\"${ui.leadSort===v?'on':''}\" data-act=\"leadSort\" data-v=\"${v}\">${t}</button>`).join('')}</div></div></div>")
rep("<div class=\"chips scrollx\">${F.map(([v,t])=>`<button class=\"chip ${ui.leadF===v?'on':''}\" data-act=\"leadF\" data-v=\"${v}\">${t}</button>`).join('')}</div>",
    "<div class=\"chips scrollx\">${ui.leadG==='ind'?`<button class=\"chip ${!ui.leadV?'on':''}\" data-act=\"leadV\" data-v=\"\">All industries</button>`+VG.map(([v,rows])=>`<button class=\"chip ${ui.leadV===v?'on':''}\" data-act=\"leadV\" data-v=\"${esc(v)}\">${esc(v)} <span class=\"num\" style=\"opacity:.6\">${fmtN(rows.length)}</span></button>`).join(''):F.map(([v,t])=>`<button class=\"chip ${ui.leadF===v?'on':''}\" data-act=\"leadF\" data-v=\"${v}\">${t}</button>`).join('')}</div>")
rep("ui.leadF==='all'&&!ui.leadQ&&!sel", "ui.leadF==='all'&&!ui.leadV&&!ui.leadQ&&!sel", count=2)
rep("leadF(d){ui.leadF=d.v;render()},", "leadF(d){ui.leadF=d.v;render()},leadG(d){ui.leadG=d.v;ui.leadF='all';ui.leadV=null;render()},leadV(d){ui.leadV=d.v||null;render()},")

# --- the at-a-glance line
rep("<div class=\"m\">${esc(l.niche)} · ${esc(l.city)}${l.rating?` · ★ ${l.rating} (${l.rev})`:''}</div><div class=\"f\">${siteChip(l)}",
    "<div class=\"m\">${esc(l.niche)} · ${esc(l.city)}${l.rating?` · ★ ${l.rating} (${l.rev})`:''}</div>${l.ab?`<div class=\"ab\">${esc(l.ab)}</div>`:''}<div class=\"f\">${siteChip(l)}")
rep("<div class=\"ttl\">${esc(l.name)}</div><div class=\"dpills\" style=\"margin-top:10px\">${siteChip(l,true)}</div>\n <div class=\"meta\"><div><small>Owner</small>",
    "<div class=\"ttl\">${esc(l.name)}</div>${l.ab?`<p class=\"ab2\">${esc(l.ab)}</p>`:''}<div class=\"dpills\" style=\"margin-top:10px\">${siteChip(l,true)}</div>\n <div class=\"meta\"><div><small>Owner</small>")

# --- website found / back up
rep("function siteBadge(l){const so=socialOf(l);\n",
    "function siteBadge(l){const so=socialOf(l);\n if(l.sk==='found')return['Website to review','','A working website turned up for this business. Open it and judge it.',l.web||null];\n")

# --- queue days ordered by industry
rep("ids.filter(id=>S.q[id]===iso)]).filter(g=>g[1].length)]",
    "ids.filter(id=>S.q[id]===iso).sort((a,b)=>vertOf(LMAP[a]).localeCompare(vertOf(LMAP[b]))||LMAP[b].score-LMAP[a].score)]).filter(g=>g[1].length)]")

# --- a lead dropped from the list (out of business) must not break a saved queue
rep("function boot(){S=load()||seed();qState();S.claims.forEach(regClaim);",
    "function boot(){S=load()||seed();qState();S.claims.forEach(regClaim);{let gone=0;for(const id in S.deals)if(!LMAP[id]){delete S.deals[id];if(S.q)delete S.q[id];gone++}if(S.q)for(const id in S.q)if(!LMAP[id])delete S.q[id];if(gone)save()}")

# --- styles
rep("</style>",
    "\n/* Dec 9: at-a-glance line, group switch */\n"
    ".row .ab{font-size:12.5px;line-height:1.38;color:var(--ink);opacity:.8;margin-top:7px;text-align:left;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}\n"
    ".pane .ab2{margin:10px 0 0;font-size:15px;line-height:1.45;color:var(--ink);opacity:.88;max-width:62ch}\n"
    ".segs{display:flex;gap:8px;flex-wrap:wrap;justify-content:flex-end}\n"
    "@media (max-width:600px){.segs{justify-content:flex-start;width:100%}.segs .seg button{padding-left:10px;padding-right:10px}}\n"
    "</style>", count=1) if s.count("</style>") == 1 else None
open(dst, 'w', encoding='utf-8').write(s)
print('patched', n[0], 'edits;', len(s), 'chars')
