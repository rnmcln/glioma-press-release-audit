"""Harvest brain-tumour press releases from ScienceDaily and link to source DOIs."""
import re, json, time, gzip, html, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor

UA = {"User-Agent": "Mozilla/5.0 (research crawler; contact: aaron.lawsonmclean@med.uni-jena.de)"}
BASE = "https://www.sciencedaily.com"


def get(url, tries=3):
    for k in range(tries):
        try:
            req = urllib.request.Request(url, headers=UA)
            return urllib.request.urlopen(req, timeout=45).read().decode("utf-8", "replace")
        except Exception:
            if k == tries - 1:
                return None
            time.sleep(1.5 * (k + 1))


def harvest_index(topic="health_medicine/brain_tumor"):
    urls = {}
    for src in (f"{BASE}/news/{topic}/headlines.xml", f"{BASE}/news/{topic}/"):
        h = get(src) or ""
        for m in re.finditer(r'href="(/releases/\d{4}/\d{2}/\d+\.htm)"[^>]*>(.*?)</a>', h, re.S):
            urls[m.group(1)] = html.unescape(re.sub(r"<[^>]+>", "", m.group(2))).strip()
    return urls


def parse_release(path):
    # year and month are parsed from the release URL
    _m = re.match(r"/releases/(\d{4})/(\d{2})/", path)
    h = get(BASE + path)
    if not h:
        return None
    # main body text
    body = re.search(r'<div id="story_text".*?</div>\s*</div>', h, re.S)
    raw = body.group(0) if body else h
    txt = re.sub(r"<script.*?</script>|<style.*?</style>", " ", raw, flags=re.S)
    txt = html.unescape(re.sub(r"<[^>]+>", " ", txt))
    txt = re.sub(r"\s+", " ", txt).strip()
    # cut boilerplate tail
    for marker in ("Story Source:", "Journal Reference", "Cite This Page"):
        i = txt.find(marker)
        if i > 400:
            txt = txt[:i]
            break
    full = html.unescape(re.sub(r"<[^>]+>", " ", h))
    doi = re.findall(r"10\.\d{4,9}/[^\s\"<>,;)]+", h)
    doi = [d.rstrip(".").rstrip(")") for d in doi]
    src_m = re.search(r"Materials provided by\s*([^.]{3,120})\.", full)
    jr = re.search(r"Journal Reference[s]?\s*:(.{0,900})", full, re.S)
    return {
        "path": path,
        "date": f"{_m.group(1)}-{_m.group(2)}" if _m else None,
        "year": int(_m.group(1)) if _m else None,
        "release_text": txt,
        "doi": doi[0].lower() if doi else None,
        "institution": re.sub(r"\s+", " ", src_m.group(1)).strip() if src_m else None,
        "journal_ref": re.sub(r"\s+", " ", jr.group(1)).strip()[:500] if jr else None,
    }


GLIOMA = re.compile(
    r"gliom|glioblastom|\bGBM\b|astrocytom|oligodendrogliom|"
    r"diffuse midline|\bDIPG\b|\bDMG\b|ependymom", re.I)


def main():
    idx = harvest_index()
    print(f"index: {len(idx)} releases")
    json.dump(idx, open("index.json", "w"))
    with ThreadPoolExecutor(max_workers=8) as ex:
        recs = [r for r in ex.map(parse_release, list(idx)) if r]
    for r in recs:
        r["title"] = idx.get(r["path"], "")
        r["glioma"] = bool(GLIOMA.search(r["title"] + " " + r["release_text"][:4000]))
    json.dump(recs, open("releases.json", "w"))
    n_g = sum(r["glioma"] for r in recs)
    print(f"fetched {len(recs)}; glioma-related {n_g}; "
          f"glioma with DOI {sum(r['glioma'] and r['doi'] for r in recs)}")


if __name__ == "__main__":
    main()
