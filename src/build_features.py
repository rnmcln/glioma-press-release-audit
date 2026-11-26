"""Build the derived datasets from the retrieved texts.

Inputs (in --raw, produced by src/retrieval and not redistributed):
    releases.json, pairs_ft.json, oa_texts.json, ek_pairs_0.json, ek_pairs_135.json
Inputs (in --derived, distributed):
    unpaywall.json, epmc_free_for_closed.json

Outputs (in --derived):
    releases_features.csv   one row per release-article pair
    claims.csv              one row per quantitative claim
    matched_pairs.csv       one row per ScienceDaily-EurekAlert! release pair
    corpus_flow.json        counts for the flow diagram and Table S1
"""
import argparse
import difflib
import json
import os
import re

import numpy as np
import pandas as pd
import pyphen

import textmeasures as tm

SEED = 20260806
R_TYPED = 200
R_UNTYPED = 50

GLIAL_NON_EPENDYMAL = re.compile(r"gliom|glioblastom|\bGBM\b|astrocytom|oligodendrogliom|"
                                 r"diffuse midline|\bDIPG\b|\bDMG\b", re.I)
EPENDYMAL = re.compile(r"ependymom", re.I)

_dic = pyphen.Pyphen(lang="en_US")


def syl_dict(w):
    return max(1, len(_dic.inserted(w).split("-")))


def norm_doi(d):
    if not d:
        return None
    d = d.strip().lower()
    d = re.sub(r"^(https?://(dx\.)?doi\.org/|doi:)", "", d)
    return d.rstrip(").,;").strip() or None


def load(raw, name):
    return json.load(open(os.path.join(raw, name)))


def release_features(recs, unpaywall, epmc_free):
    rows = []
    for r in recs:
        doi = r["doi"].lower()
        u = unpaywall.get(doi, {})
        lead = (r.get("title") or "") + " " + r["release_text"][:4000]
        rows.append(dict(
            path=r["path"], doi=doi, year=r["year"], institution=r.get("institution"),
            journal=r.get("journal"), title=r.get("title", ""),
            unpaywall_oa=bool(u.get("is_oa")), oa_status=u.get("oa_status"),
            epmc_free=bool(epmc_free.get(doi)),
            ependymoma_only=bool(EPENDYMAL.search(lead)) and not GLIAL_NON_EPENDYMAL.search(lead),
            **tm.disclosure(r.get("title", ""), r["release_text"]),
            **tm.scope(r["abstract"]),
            fk_rel=tm.flesch_kincaid(r["release_text"]), fk_abs=tm.flesch_kincaid(r["abstract"]),
            fk_rel_dict=tm.flesch_kincaid(r["release_text"], syl_dict),
            fk_abs_dict=tm.flesch_kincaid(r["abstract"], syl_dict),
            smog_rel=tm.smog(r["release_text"]), smog_abs=tm.smog(r["abstract"]),
            fog_rel=tm.gunning_fog(r["release_text"]), fog_abs=tm.gunning_fog(r["abstract"]),
        ))
    df = pd.DataFrame(rows)
    df["free_fulltext_exists"] = df.unpaywall_oa | df.epmc_free
    return df


def claim_features(recs, oa_texts, df):
    by_doi = {r["doi"].lower(): r for r in recs}
    idxA = {d: tm.source_index(r["abstract"]) for d, r in by_doi.items()}
    idxF = {d: tm.source_index(r["fulltext"]) for d, r in by_doi.items() if r["fulltext"]}
    for d, t in oa_texts.items():
        idxF.setdefault(d, tm.source_index(t))
    no_lh = dict(zip(df.path, df.no_lh))
    dA, dF = sorted(idxA), sorted(idxF)
    rng = np.random.default_rng(SEED)
    rows = []
    for r in recs:
        d = r["doi"].lower()
        for c in tm.extract_claims(r["release_text"]):
            own_abs = tm.traceable_typed(c, idxA[d])
            own_ft = tm.traceable_typed(c, idxF[d]) if d in idxF else None
            # negative control: the same claim tested against other articles' sources
            others_a = [x for x in rng.choice(dA, R_TYPED + 5, replace=False) if x != d][:R_TYPED]
            others_f = [x for x in rng.choice(dF, R_TYPED + 5, replace=False) if x != d][:R_TYPED]
            null_abs = np.mean([tm.traceable_typed(c, idxA[o]) for o in others_a])
            null_ft = np.mean([tm.traceable_typed(c, idxF[o]) for o in others_f])
            ua = [x for x in others_a[:R_UNTYPED]]
            uf = [x for x in others_f[:R_UNTYPED]]
            rows.append(dict(
                path=r["path"], doi=d, institution=r.get("institution"), no_lh=no_lh[r["path"]],
                kind=c["kind"], value=c["value"], decimals=c["decimals"], unit=c["unit"],
                partner=c["partner"], context=c["context"],
                fulltext_held=d in idxF,
                in_abstract=own_abs, in_fulltext=own_ft,
                null_abstract=null_abs, null_fulltext=null_ft,
                in_abstract_untyped=tm.traceable_untyped(c["value"], idxA[d]["all"]),
                in_fulltext_untyped=(tm.traceable_untyped(c["value"], idxF[d]["all"])
                                     if d in idxF else None),
                null_abstract_untyped=np.mean([tm.traceable_untyped(c["value"], idxA[o]["all"]) for o in ua]),
                null_fulltext_untyped=np.mean([tm.traceable_untyped(c["value"], idxF[o]["all"]) for o in uf]),
            ))
    cdf = pd.DataFrame(rows)
    cdf["layer"] = np.where(cdf.in_abstract, "abstract",
                            np.where(cdf.in_fulltext.fillna(False).astype(bool), "fulltext",
                                     np.where(cdf.fulltext_held, "not_located", "not_assessed")))
    return cdf


EK_LABEL = re.compile(r"\b(Peer-Reviewed Publication|Reports and Proceedings|Business Announcement|"
                      r"Meeting Announcement|Book Announcement|Grant and Award Announcement|"
                      r"Commentary/Opinion|Feature Story|Public Release)\b")
INST_STOP = {"university", "of", "the", "and", "medical", "center", "centre", "school", "medicine", "hospital",
             "institute", "health", "college", "research", "cancer", "for", "at", "de", "original", "written", "by"}


def _norm(s):
    return re.sub(r"[^a-z0-9 ]", "", re.sub(r"\s+", " ", (s or "").lower()))


def ek_clean_body(e, sd_text):
    """Release body of a EurekAlert! page, comparable with the ScienceDaily body.

    The stored page text begins with site navigation, the release date, the headline, an
    optional subtitle, a publication-type label, the institution and, for some pages, an image
    caption. The body is taken to start where the ScienceDaily body's first 8 words occur
    (method 'aligned'); otherwise everything up to the label, institution and image credit is
    removed (method 'structural').
    """
    t = re.sub(r"^.*?News Release \d{1,2}-[A-Za-z]{3}-\d{4}\s*", "", e["ek_body"], count=1)
    words = t.split()
    probe = _norm(" ".join(sd_text.split()[:8]))
    # locate the probe on word boundaries of the EurekAlert! text
    for i in range(min(len(words), 400)):
        if _norm(" ".join(words[i:i + 12])).startswith(probe):
            return " ".join(words[i:]), "aligned"
    title = e.get("ek_title") or ""
    if title and t.startswith(title):
        t = t[len(title):].strip()
    lab = EK_LABEL.search(t[:800])
    if lab:
        t = t[lab.end():].strip()
    inst = e.get("institution") or ""
    if inst and t.startswith(inst):
        t = t[len(inst):].strip()
    if re.match(r"^(image|video|audio):", t):
        k = t.find("Credit:")
        t = t[k + len("Credit:"):].strip() if k >= 0 else t
    return t, "structural"


def institution_agreement(sd_inst, ek_inst):
    a = {w for w in _norm(re.sub(r"\s\.\s*Original written by.*$", "", sd_inst or "")).split() if w not in INST_STOP}
    b = {w for w in _norm(ek_inst).split() if w not in INST_STOP}
    if not a or not b:
        return None
    return bool(a & b)


def matched_pairs(recs, ek, df):
    """One-to-one pairing of ScienceDaily and EurekAlert! releases about the same article.

    Within each DOI, every (ScienceDaily, EurekAlert!) combination is scored by headline
    similarity, with similarity of the first 150 words as a tie-break, and pairs are
    assigned greedily so that no release is used twice. This prevents a release from one
    institution being compared with a different institution's release about the same
    article.
    """
    sd_by_doi = {}
    for r in recs:
        sd_by_doi.setdefault(r["doi"].lower(), []).append(r)
    cand = []
    for e in ek:
        d = norm_doi(e.get("doi"))
        if d not in sd_by_doi or e["ek_words"] < 100:
            continue
        for s in sd_by_doi[d]:
            ts = difflib.SequenceMatcher(None, (s.get("title") or "").lower(),
                                         (e.get("ek_title") or "").lower()).ratio()
            bs = difflib.SequenceMatcher(None, " ".join(s["release_text"].split()[:150]).lower(),
                                         " ".join(e["ek_body"].split()[:150]).lower()).ratio()
            cand.append((ts, bs, s["path"], e["euid"], s, e))
    cand.sort(key=lambda x: (-x[0], -x[1], x[2], str(x[3])))
    used_s, used_e, rows = set(), set(), []
    no_lh = dict(zip(df.path, df.no_lh))
    for ts, bs, sp, eu, s, e in cand:
        if sp in used_s or eu in used_e:
            continue
        used_s.add(sp)
        used_e.add(eu)
        ek_body, method = ek_clean_body(e, s["release_text"])
        ds = tm.disclosure(s.get("title", ""), s["release_text"])
        de = tm.disclosure(e.get("ek_title") or "", ek_body)
        rows.append(dict(
            path=sp, doi=s["doi"].lower(), euid=eu, no_lh=no_lh[sp],
            title_sim=round(ts, 3), body_sim=round(bs, 3), ek_body_method=method,
            institution_agree=institution_agreement(s.get("institution"), e.get("institution")),
            doi_releases_sd=len(sd_by_doi[s["doi"].lower()]),
            doi_releases_ek=sum(1 for x in ek if norm_doi(x.get("doi")) == s["doi"].lower() and x["ek_words"] >= 100),
            sd_words=len(s["release_text"].split()), ek_words=len(ek_body.split()),
            sd_fk=tm.flesch_kincaid(s["release_text"]), ek_fk=tm.flesch_kincaid(ek_body),
            **{f"sd_{k}": v for k, v in ds.items() if isinstance(v, bool)},
            **{f"ek_{k}": v for k, v in de.items() if isinstance(v, bool)},
            sd_first=ds["spec_first_word"], ek_first=de["spec_first_word"]))
    return pd.DataFrame(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", default="data/raw")
    ap.add_argument("--derived", default="data/derived")
    a = ap.parse_args()

    releases = load(a.raw, "releases.json")
    recs = load(a.raw, "pairs_ft.json")
    oa_texts = load(a.raw, "oa_texts.json")
    ek = load(a.raw, "ek_pairs_0.json") + load(a.raw, "ek_pairs_135.json")
    unpaywall = {u["doi"].lower(): u for u in json.load(open(os.path.join(a.derived, "unpaywall.json")))}
    epmc_free = json.load(open(os.path.join(a.derived, "epmc_free_for_closed.json")))

    df = release_features(recs, unpaywall, epmc_free)
    analysed = set(df.path)
    df["fulltext_held"] = df.doi.isin({r["doi"].lower() for r in recs if r["fulltext"]} | set(oa_texts))
    cdf = claim_features(recs, oa_texts, df)
    m = matched_pairs(recs, ek, df)

    glioma = [r for r in releases if r["glioma"]]
    flow = {
        "brain_tumour_releases": len(releases),
        "glioma_related": len(glioma),
        "glioma_with_doi": sum(1 for r in glioma if r["doi"]),
        "analysed_pairs": len(df),
        "unique_articles": int(df.doi.nunique()),
        "excluded_glioma": [{"year": r["year"], "words": len(r["release_text"].split())}
                            for r in glioma if r["path"] not in analysed],
        "included_glioma": [{"year": r["year"], "words": len(r["release_text"].split())}
                            for r in glioma if r["path"] in analysed],
        "partial_year": int(df.year.max()), "partial_year_releases": int((df.year == df.year.max()).sum()),
        "harvest_date": "2026-08-06",
        "ek_metadata_matches": len(ek),
        "ek_usable": sum(1 for e in ek if e["ek_words"] >= 100),
    }
    # failure taxonomy of the second-pass open-access retrieval
    r3 = [x for f in ("oa_ft3_0.json", "oa_ft3_40.json", "oa_ft3_85.json") for x in load(a.raw, f)]
    fail = {"blocked_or_unavailable_http": 0, "redirect_unresolved": 0, "landing_page_only": 0,
            "parse_failure": 0}
    for x in r3:
        if x["oa_text"]:
            continue
        res = {str(z.get("result", z.get("stage", "?"))) for z in x["log"]}
        if any(z.startswith("http_4") or z.startswith("http_5") for z in res):
            fail["blocked_or_unavailable_http"] += 1
        elif "http_302" in res:
            fail["redirect_unresolved"] += 1
        elif "too_short" in res:
            fail["landing_page_only"] += 1
        else:
            fail["parse_failure"] += 1
    flow["second_pass_retrieval"] = {"attempted": len(r3),
                                     "parsed": sum(1 for x in r3 if x["oa_text"]),
                                     "free_rendition_exists": sum(1 for x in r3 if x.get("reader_accessible")),
                                     "failures": fail}
    flow["articles_fulltext_held"] = int(df.drop_duplicates("doi").fulltext_held.sum())
    ft_texts = {r["doi"].lower(): r["fulltext"] for r in recs if r["fulltext"]}
    for d, t in oa_texts.items():
        ft_texts.setdefault(d, t)
    flow["distinct_numbers_per_fulltext_median"] = float(np.median(
        [len(tm.source_index(t)["all"]) for t in ft_texts.values()]))
    flow["distinct_numbers_per_abstract_median"] = float(np.median(
        [len(tm.source_index(r["abstract"])["all"]) for r in {r["doi"].lower(): r for r in recs}.values()]))
    os.makedirs(a.derived, exist_ok=True)
    df.to_csv(os.path.join(a.derived, "releases_features.csv"), index=False)
    cdf.to_csv(os.path.join(a.derived, "claims.csv"), index=False)
    m.to_csv(os.path.join(a.derived, "matched_pairs.csv"), index=False)
    json.dump(flow, open(os.path.join(a.derived, "corpus_flow.json"), "w"), indent=1)
    print(f"releases {len(df)}; cohort {int(df.no_lh.sum())}; claims {len(cdf)}; matched pairs {len(m)}")


if __name__ == "__main__":
    main()
