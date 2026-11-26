"""Second-pass retrieval: adds Europe PMC's fullTextUrlList, which lists free HTML and PDF
renditions for articles outside the PMC open-access subset that fullTextXML does not serve.
Also records, separately, whether a free full-text rendition exists at all, which is the
measure relevant to a human reader as distinct from a parser."""
import io,json,re,html,sys,time,urllib.parse,urllib.request
from concurrent.futures import ThreadPoolExecutor
from oa_fulltext import UA,EMAIL,_get,flatten_xml,rank_locations,text_from,pmcid_from,from_pmc
EPMC="https://www.ebi.ac.uk/europepmc/webservices/rest"

def epmc_record(doi):
    q=urllib.parse.quote(f'DOI:"{doi}"')
    try:
        d=json.loads(_get(f"{EPMC}/search?query={q}&resultType=core&format=json&pageSize=1",timeout=40)[0])
        return d["resultList"]["result"][0]
    except Exception: return {}

def free_urls(rec):
    out=[]
    for u in (rec.get("fullTextUrlList") or {}).get("fullTextUrl",[]):
        if u.get("availability") in ("Free","Open access") and u.get("documentStyle") in ("pdf","html"):
            out.append((0 if u.get("site")=="Europe_PMC" else 1,
                        0 if u.get("documentStyle")=="pdf" else 1, u.get("url")))
    return [u for _,_,u in sorted(out)]

def retrieve3(doi,min_words=800):
    log=[]; rec=epmc_record(doi)
    free=free_urls(rec)
    reader_accessible=bool(free)
    pmcid=rec.get("pmcid")
    cands=[]
    if pmcid: cands.append(("epmc_xml",pmcid))
    cands += [("url",u) for u in free]
    try:
        d=json.loads(_get(f"https://api.unpaywall.org/v2/{urllib.parse.quote(doi)}?email={EMAIL}",timeout=40)[0])
        if d.get("is_oa"): reader_accessible=True
        cands += [("url",u) for _,u,_,_ in rank_locations(d)]
    except Exception: pass
    seen=set()
    for kind,ref in cands:
        if ref in seen: continue
        seen.add(ref)
        try:
            t=from_pmc(ref) if kind=="epmc_xml" else text_from(ref,ref.lower().endswith(".pdf") or "pdf" in ref.lower())
            n=len(t.split()) if t else 0
            if n>=min_words:
                log.append({"ref":str(ref)[:90],"result":"ok","words":n})
                return t,log,reader_accessible
            log.append({"ref":str(ref)[:90],"result":"too_short","words":n})
        except urllib.error.HTTPError as e: log.append({"ref":str(ref)[:90],"result":f"http_{e.code}"})
        except Exception as e: log.append({"ref":str(ref)[:90],"result":type(e).__name__})
        time.sleep(0.3)
    return None,log,reader_accessible

def work(doi):
    try: t,log,acc=retrieve3(doi)
    except Exception as e: t,log,acc=None,[{"result":"fatal","error":str(e)[:60]}],None
    return {"doi":doi,"oa_text":t,"log":log,"reader_accessible":acc}

if __name__=="__main__":
    dois=open(sys.argv[3]).read().split()[int(sys.argv[1]):int(sys.argv[2])]
    with ThreadPoolExecutor(max_workers=5) as ex: out=list(ex.map(work,dois))
    json.dump(out,open(f"oa_ft3_{sys.argv[1]}.json","w"))
    ok=sum(1 for r in out if r["oa_text"]); acc=sum(1 for r in out if r["reader_accessible"])
    print(f"parsed {ok}/{len(out)} ({100*ok/len(out):.0f}%); free rendition exists for {acc}/{len(out)} ({100*acc/len(out):.0f}%)")
