"""Access status of each source article from the Unpaywall API."""
import json, urllib.request, urllib.parse, time
from concurrent.futures import ThreadPoolExecutor
UA={"User-Agent":"research (aaron.lawsonmclean@med.uni-jena.de)"}
EMAIL="aaron.lawsonmclean@med.uni-jena.de"
def up(doi):
    u=f"https://api.unpaywall.org/v2/{urllib.parse.quote(doi)}?email={EMAIL}"
    for k in range(3):
        try:
            d=json.loads(urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=45).read())
            loc=d.get("best_oa_location") or {}
            return {"doi":doi,"is_oa":bool(d.get("is_oa")),"oa_status":d.get("oa_status"),
                    "host_type":loc.get("host_type"),"has_oa_fulltext_url":bool(loc.get("url_for_pdf") or loc.get("url")),
                    "journal_is_oa":bool(d.get("journal_is_oa"))}
        except Exception:
            time.sleep(1.5*(k+1))
    return {"doi":doi,"is_oa":None,"oa_status":None,"host_type":None,"has_oa_fulltext_url":None,"journal_is_oa":None}
if __name__=="__main__":
    dois=sorted({r["doi"].lower() for r in json.load(open("pairs_ft.json"))})
    print("unique DOIs:",len(dois),flush=True)
    with ThreadPoolExecutor(max_workers=6) as ex:
        res=list(ex.map(up,dois))
    json.dump(res,open("unpaywall.json","w"))
    ok=[r for r in res if r["is_oa"] is not None]
    print(f"resolved {len(ok)}/{len(res)}; OA {sum(r['is_oa'] for r in ok)} ({100*sum(r['is_oa'] for r in ok)/len(ok):.1f}%)",flush=True)
