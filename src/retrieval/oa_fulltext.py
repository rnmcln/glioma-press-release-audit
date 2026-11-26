"""Open-access full-text retrieval for articles without a Europe PMC full text.

All open-access locations reported by Unpaywall are ranked (repository and PMC copies,
then publisher PDFs, then publisher HTML). PMC identifiers are resolved through the
Europe PMC REST API. Every attempt is logged with its failure reason.

Usage: python oa_fulltext.py START END   (reads DOIs from need_oa.txt)
"""
import io, json, re, html, time, urllib.parse, urllib.request

UA = {"User-Agent": "Mozilla/5.0 (compatible; GliomaPressReleaseStudy/1.0; "
                    "+mailto:aaron.lawsonmclean@med.uni-jena.de)",
      "Accept": "text/html,application/xhtml+xml,application/pdf,*/*",
      "Accept-Language": "en-GB,en;q=0.9"}
EMAIL = "aaron.lawsonmclean@med.uni-jena.de"
EPMC = "https://www.ebi.ac.uk/europepmc/webservices/rest"


def _get(url, timeout=60):
    req = urllib.request.Request(url, headers=UA)
    r = urllib.request.urlopen(req, timeout=timeout)
    return r.read(), r.headers.get("Content-Type", "")


def flatten_xml(x):
    x = re.sub(r"<(ref-list|back|fn-group)\b.*?</\1>", " ", x, flags=re.S)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", x))).strip()


def from_pmc(pmcid):
    """Europe PMC REST, which serves PMC content without scraping NCBI."""
    raw, _ = _get(f"{EPMC}/{pmcid}/fullTextXML")
    x = raw.decode("utf-8", "replace")
    if not x.lstrip().startswith("<"):
        raise ValueError("not xml")
    return flatten_xml(x)


def pmcid_from(url):
    m = re.search(r"(PMC\d+)", url or "", re.I)
    return m.group(1).upper() if m else None


def rank_locations(d):
    """Repository copies first, then publisher PDFs, then publisher HTML."""
    locs = [l for l in ([d.get("best_oa_location")] + (d.get("oa_locations") or [])) if l]
    scored = []
    for l in locs:
        url = l.get("url_for_pdf") or l.get("url")
        if not url:
            continue
        host = urllib.parse.urlparse(url).netloc.lower()
        is_pmc = "ncbi.nlm.nih.gov" in host or "europepmc.org" in host
        score = (0 if is_pmc else
                 1 if l.get("host_type") == "repository" else
                 2 if l.get("url_for_pdf") else 3)
        scored.append((score, url, l.get("host_type"), bool(l.get("url_for_pdf"))))
    seen, out = set(), []
    for s in sorted(scored, key=lambda x: x[0]):
        if s[1] in seen:
            continue
        seen.add(s[1])
        out.append(s)
    return out


def text_from(url, is_pdf):
    raw, ctype = _get(url)
    if raw[:5] == b"%PDF-" or "pdf" in ctype.lower() or is_pdf:
        from pypdf import PdfReader
        return " ".join((p.extract_text() or "") for p in PdfReader(io.BytesIO(raw)).pages)
    h = raw.decode("utf-8", "replace")
    if re.search(r"<article\b", h):
        m = re.search(r"<article\b.*?</article>", h, re.S)
        h = m.group(0) if m else h
    t = re.sub(r"<script.*?</script>|<style.*?</style>|<nav.*?</nav>|<footer.*?</footer>",
               " ", h, flags=re.S)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", t)))


def retrieve(doi, min_words=800):
    """Return (text, log). log records every attempt and why it failed."""
    log = []
    try:
        d = json.loads(_get(f"https://api.unpaywall.org/v2/{urllib.parse.quote(doi)}"
                            f"?email={EMAIL}", timeout=45)[0])
    except Exception as e:
        return None, [{"stage": "unpaywall", "error": str(e)[:60]}]
    if not d.get("is_oa"):
        return None, [{"stage": "unpaywall", "error": "not open access"}]
    for score, url, host_type, is_pdf in rank_locations(d):
        pmc = pmcid_from(url)
        try:
            if pmc:
                t = from_pmc(pmc)
                src = f"europepmc:{pmc}"
            else:
                t = text_from(url, is_pdf)
                src = url
            n = len(t.split()) if t else 0
            if n >= min_words:
                log.append({"url": url, "host_type": host_type, "result": "ok",
                            "words": n, "source": src})
                return t, log
            log.append({"url": url, "host_type": host_type,
                        "result": "too_short", "words": n})
        except urllib.error.HTTPError as e:
            log.append({"url": url, "host_type": host_type, "result": f"http_{e.code}"})
        except Exception as e:
            log.append({"url": url, "host_type": host_type,
                        "result": "parse_error", "error": type(e).__name__})
        time.sleep(0.4)
    return None, log


if __name__ == "__main__":
    import sys
    from concurrent.futures import ThreadPoolExecutor
    dois = open("need_oa.txt").read().split()[int(sys.argv[1]):int(sys.argv[2])]
    def work(doi):
        try:
            t, log = retrieve(doi)
        except Exception as e:
            t, log = None, [{"stage": "fatal", "error": str(e)[:60]}]
        return {"doi": doi, "oa_text": t, "log": log}
    with ThreadPoolExecutor(max_workers=6) as ex:
        out = list(ex.map(work, dois))
    json.dump(out, open(f"oa_ft2_{sys.argv[1]}.json", "w"))
    ok = sum(1 for r in out if r["oa_text"])
    print(f"retrieved {ok}/{len(out)} ({100*ok/len(out):.0f}%)")
