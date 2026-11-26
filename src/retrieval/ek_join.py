"""Stream the open EurekAlert! dataset and join to the ScienceDaily corpus by normalised DOI."""
import json, re, zipfile, io
import ijson

def norm(d):
    if not d: return None
    d = d.strip().lower()
    d = re.sub(r"^(https?://(dx\.)?doi\.org/|doi:)", "", d)
    return d.rstrip(").,;").strip() or None

corpus = json.load(open("pairs_ft.json"))
want = {}
for r in corpus:
    want.setdefault(norm(r["doi"]), []).append(r)
print(f"corpus DOIs: {len(want)} unique across {len(corpus)} release-article pairs", flush=True)

hits, n, with_doi = [], 0, 0
zf = zipfile.ZipFile("ek_ds/ek2025.zip")
with zf.open("EurekAlert_dataset_2025.json") as fh:
    for rec in ijson.items(io.BufferedReader(fh, 1 << 22), "item"):
        n += 1
        d = norm(rec.get("doi"))
        if d: with_doi += 1
        if d and d in want:
            hits.append({k: rec.get(k) for k in
                         ("euid","eurekalert_link","doi","title","description","journal",
                          "type","institution","post_time","original_source")})
        if n % 100000 == 0:
            print(f"  {n} records, {with_doi} with DOI, {len(hits)} matches", flush=True)
print(f"TOTAL {n} records; {with_doi} with DOI ({100*with_doi/n:.1f}%); {len(hits)} matched", flush=True)
json.dump(hits, open("ek_matches.json","w"))
