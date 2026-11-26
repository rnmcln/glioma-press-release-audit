"""Retrieve the DOI-matched EurekAlert! release pages. Identified agent, serial, 1.5 s, cached."""
import json, os, re, html, time, urllib.request
UA={"User-Agent":"GliomaPressReleaseStudy/1.0 (non-commercial research; aaron.lawsonmclean@med.uni-jena.de)"}
os.makedirs("ek_pages", exist_ok=True)
def body_of(h):
    t=re.sub(r"<script.*?</script>|<style.*?</style>"," ",h,flags=re.S)
    t=re.sub(r"\s+"," ",html.unescape(re.sub(r"<[^>]+>"," ",t)))
    i=t.find("News Release")
    t=t[i:] if i>0 else t
    t=re.sub(r"^News Release \d{1,2}-\w{3}-\d{4}\s*","",t)
    for stop in ("Journal ","DOI ","Disclaimer:","Media Contact","Article Title","Article Publication Date"):
        j=t.find(stop,400)
        if j>400: return t[:j].strip()
    return t.strip()
import sys
m=json.load(open("ek_matches.json"))[int(sys.argv[1]):int(sys.argv[2])]; out=[]
for i,r in enumerate(m,1):
    p=f"ek_pages/{r['euid']}.html"
    if os.path.exists(p): h=open(p,encoding="utf-8").read()
    else:
        url=f"https://www.eurekalert.org/news-releases/{r['euid']}"
        try:
            h=urllib.request.urlopen(urllib.request.Request(url,headers=UA),timeout=30).read().decode("utf-8","replace")
        except Exception: h=""
        open(p,"w",encoding="utf-8").write(h); time.sleep(1.0)
    b=body_of(h) if h else ""
    ttl=re.search(r"<title>(.*?)</title>",h,re.S)
    out.append({**r,"ek_title":html.unescape(re.sub(r"\s*\|\s*EurekAlert!.*$","",ttl.group(1))).strip() if ttl else None,
                "ek_body":b,"ek_words":len(b.split())})
    if i%50==0: print(f"  {i}/{len(m)}",flush=True); json.dump(out,open(f"ek_pairs_{sys.argv[1]}.json","w"))
json.dump(out,open(f"ek_pairs_{sys.argv[1]}.json","w"))
ok=sum(1 for r in out if r["ek_words"]>=100)
print(f"fetched {len(out)}; usable body (>=100 words) {ok}",flush=True)
