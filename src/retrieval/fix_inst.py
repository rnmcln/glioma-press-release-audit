"""Resolve the issuing institution from the ScienceDaily 'Materials provided by' line."""
import json,re,html,urllib.request
from concurrent.futures import ThreadPoolExecutor
UA={"User-Agent":"Mozilla/5.0 (research)"}
PAT=re.compile(r"Materials provided by\s+(.{3,140}?)\s*\.?\s*Note:",re.S)
def inst(p):
    try:
        h=urllib.request.urlopen(urllib.request.Request("https://www.sciencedaily.com"+p,headers=UA),timeout=45).read().decode("utf-8","replace")
    except Exception: return None
    t=re.sub(r"\s+"," ",html.unescape(re.sub(r"<[^>]+>"," ",h)))
    m=PAT.search(t)
    return re.sub(r"\s*\.\s*$","",m.group(1)).strip() if m else None
recs=json.load(open("pairs_ft.json"))
with ThreadPoolExecutor(max_workers=8) as ex:
    names=list(ex.map(inst,[r["path"] for r in recs]))
for r,n in zip(recs,names): r["institution"]=n
json.dump(recs,open("pairs_ft.json","w"))
import collections
c=collections.Counter(n for n in names if n)
print("institutions resolved:",sum(1 for n in names if n),"/",len(names),"| unique:",len(c))
print(c.most_common(8))
