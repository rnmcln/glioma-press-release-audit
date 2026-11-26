"""Retrieve source abstracts for harvested releases via Europe PMC, then Crossref."""
import json, re, time, html, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor

UA = {"User-Agent": "Mozilla/5.0 (research; aaron.lawsonmclean@med.uni-jena.de)"}


def jget(url, tries=3):
    for k in range(tries):
        try:
            req = urllib.request.Request(url, headers=UA)
            return json.loads(urllib.request.urlopen(req, timeout=45).read())
        except Exception:
            if k == tries - 1:
                return None
            time.sleep(1.0 * (k + 1))


def strip(x):
    x = re.sub(r"<[^>]+>", " ", x or "")
    x = html.unescape(x)
    return re.sub(r"\s+", " ", x).strip()


def epmc(doi):
    q = urllib.parse.quote(f'DOI:"{doi}"')
    d = jget(f"https://www.ebi.ac.uk/europepmc/webservices/rest/search?query={q}"
             f"&resultType=core&format=json&pageSize=1")
    try:
        r = d["resultList"]["result"][0]
    except Exception:
        return None
    if not r.get("abstractText"):
        return None
    return {"abstract": strip(r["abstractText"]), "journal":
            (r.get("journalInfo") or {}).get("journal", {}).get("title"),
            "pub_year": r.get("pubYear"), "pmid": r.get("pmid"),
            "pub_types": ";".join((r.get("pubTypeList") or {}).get("pubType", [])),
            "abs_source": "europepmc"}


def crossref(doi):
    d = jget(f"https://api.crossref.org/works/{urllib.parse.quote(doi)}")
    try:
        m = d["message"]
    except Exception:
        return None
    a = strip(m.get("abstract", ""))
    a = re.sub(r"^(Abstract|Summary)\s*", "", a)
    if len(a.split()) < 40:
        return None
    return {"abstract": a, "journal": (m.get("container-title") or [None])[0],
            "pub_year": str((m.get("issued", {}).get("date-parts") or [[None]])[0][0]),
            "pmid": None, "pub_types": m.get("type", ""), "abs_source": "crossref"}


def fetch(rec):
    out = epmc(rec["doi"]) or crossref(rec["doi"])
    return {**rec, **(out or {"abstract": None, "abs_source": None})}


if __name__ == "__main__":
    recs = [r for r in json.load(open("releases.json")) if r["glioma"] and r["doi"]]
    with ThreadPoolExecutor(max_workers=6) as ex:
        out = list(ex.map(fetch, recs))
    paired = [r for r in out if r["abstract"] and len(r["abstract"].split()) >= 60]
    json.dump(paired, open("pairs.json", "w"))
    print(f"DOIs attempted {len(out)}; abstracts retrieved {sum(1 for r in out if r['abstract'])}; "
          f"usable pairs (abstract >=60 words) {len(paired)}")
