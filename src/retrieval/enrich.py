"""Enrich the release/abstract pairs with PMCID, publication type and, where the
article is open access, the full text. Full text is required because a press office
has access to the whole paper, so a numerical claim absent from the abstract is not
necessarily untraceable."""
import json, re, html, urllib.parse, urllib.request, time
from concurrent.futures import ThreadPoolExecutor

UA = {"User-Agent": "Mozilla/5.0 (research; aaron.lawsonmclean@med.uni-jena.de)"}
EPMC = "https://www.ebi.ac.uk/europepmc/webservices/rest"


def _get(url, tries=3, json_=True):
    for k in range(tries):
        try:
            r = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60)
            raw = r.read()
            return json.loads(raw) if json_ else raw.decode("utf-8", "replace")
        except Exception:
            if k == tries - 1:
                return None
            time.sleep(1.2 * (k + 1))


def flatten(xml):
    x = re.sub(r"<(ref-list|back|fn-group)\b.*?</\1>", " ", xml, flags=re.S)
    x = re.sub(r"<[^>]+>", " ", x)
    return re.sub(r"\s+", " ", html.unescape(x)).strip()


def enrich(rec):
    q = urllib.parse.quote(f'DOI:"{rec["doi"]}"')
    d = _get(f"{EPMC}/search?query={q}&resultType=core&format=json&pageSize=1")
    meta = {}
    try:
        r = d["resultList"]["result"][0]
        meta = {"pmcid": r.get("pmcid"),
                "pub_types": ";".join((r.get("pubTypeList") or {}).get("pubType", [])),
                "is_oa": r.get("isOpenAccess") == "Y"}
    except Exception:
        meta = {"pmcid": None, "pub_types": rec.get("pub_types"), "is_oa": False}
    ft = None
    if meta.get("pmcid"):
        xml = _get(f"{EPMC}/{meta['pmcid']}/fullTextXML", json_=False)
        if xml and xml.lstrip().startswith("<"):
            ft = flatten(xml)
            if len(ft.split()) < 500:
                ft = None
    return {**rec, **meta, "fulltext": ft}


if __name__ == "__main__":
    pairs = json.load(open("pairs.json"))
    with ThreadPoolExecutor(max_workers=5) as ex:
        out = list(ex.map(enrich, pairs))
    json.dump(out, open("pairs_ft.json", "w"))
    n_ft = sum(1 for r in out if r["fulltext"])
    print(f"pairs {len(out)}; with PMCID {sum(1 for r in out if r['pmcid'])}; "
          f"with usable full text {n_ft} ({100*n_ft/len(out):.1f}%)")
