"""Compute every reported statistic from the derived datasets.

Writes results/statistics.json (machine-readable, cited by the manuscript tables) and
results/supplementary_tables.txt. Deterministic: all resampling uses fixed seeds.
"""
import argparse
import json
import os

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats

B = 2000
SEED = 1
WINDOWS = [("headline", "Headline"), ("sent1", "First sentence"), ("w60", "First 60 words"),
           ("w100", "First 100 words"), ("w120", "First 120 words"), ("any", "Anywhere")]


def jeffreys(k, n):
    lo, hi = stats.beta.ppf([0.025, 0.975], k + 0.5, n - k + 0.5)
    return {"k": int(k), "n": int(n), "pct": 100 * k / n, "lo": 100 * lo, "hi": 100 * hi}


def clusters(d, col):
    """Cluster labels; missing labels are treated as singleton clusters."""
    lab = d[col].astype(object).copy()
    miss = lab.isna()
    lab[miss] = [f"__single_{i}" for i in range(int(miss.sum()))]
    return lab


def cluster_boot(d, stat, col, seed=SEED):
    """Percentile interval for stat(d) resampling whole clusters."""
    lab = clusters(d, col)
    groups = [g.index.values for _, g in d.groupby(lab)]
    rng = np.random.default_rng(seed)
    est = []
    for _ in range(B):
        pick = rng.integers(0, len(groups), len(groups))
        est.append(stat(d.loc[np.concatenate([groups[i] for i in pick])]))
    return float(np.percentile(est, 2.5)), float(np.percentile(est, 97.5))


def mcnemar_exact(a, b):
    b01 = int(((~a) & b).sum())
    b10 = int((a & (~b)).sum())
    p = 1.0 if b01 + b10 == 0 else stats.binomtest(min(b01, b10), b01 + b10, 0.5).pvalue
    return b01, b10, float(p)


def wilson(k, n, z=1.959964):
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return c - h, c + h


def newcombe_paired(x, y):
    """Difference in paired proportions, y minus x, with Newcombe's method 10 interval."""
    x, y = np.asarray(x, bool), np.asarray(y, bool)
    n = len(x)
    a = int((x & y).sum()); b = int((x & ~y).sum()); c = int((~x & y).sum()); d = int((~x & ~y).sum())
    p1, p2 = (a + b) / n, (a + c) / n
    l1, u1 = wilson(a + b, n)
    l2, u2 = wilson(a + c, n)
    den = np.sqrt((a + b) * (c + d) * (a + c) * (b + d))
    phi = (a * d - b * c) / den if den > 0 else 0.0
    diff = p2 - p1
    lo = diff - np.sqrt(max((p2 - l2) ** 2 - 2 * phi * (p2 - l2) * (u1 - p1) + (u1 - p1) ** 2, 0))
    hi = diff + np.sqrt(max((u2 - p2) ** 2 - 2 * phi * (u2 - p2) * (p1 - l1) + (p1 - l1) ** 2, 0))
    return 100 * diff, 100 * lo, 100 * hi


def med_iqr(x):
    x = pd.Series(x).dropna()
    return {"median": float(x.median()), "q1": float(x.quantile(0.25)), "q3": float(x.quantile(0.75)),
            "n": int(len(x))}


def chance_corrected(p_obs, p_null):
    return (p_obs - p_null) / (1 - p_null)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--derived", default="data/derived")
    ap.add_argument("--validation", default="data/validation")
    ap.add_argument("--out", default="results")
    a = ap.parse_args()

    df = pd.read_csv(os.path.join(a.derived, "releases_features.csv"))
    cdf = pd.read_csv(os.path.join(a.derived, "claims.csv"))
    m = pd.read_csv(os.path.join(a.derived, "matched_pairs.csv"))
    flow = json.load(open(os.path.join(a.derived, "corpus_flow.json")))
    coh = df[df.no_lh].reset_index(drop=True)
    art = df.drop_duplicates("doi")
    R = {}

    # ------------------------------------------------------------------ corpus
    inc = pd.DataFrame(flow["included_glioma"])
    exc = pd.DataFrame(flow["excluded_glioma"])
    R["corpus"] = {
        "brain_tumour_releases": flow["brain_tumour_releases"],
        "glioma_related": flow["glioma_related"],
        "glioma_with_doi": flow["glioma_with_doi"],
        "analysed_pairs": len(df), "unique_articles": int(df.doi.nunique()),
        "articles_multiple_releases": int((df.doi.value_counts() > 1).sum()),
        "max_releases_per_article": int(df.doi.value_counts().max()),
        "year_min": int(df.year.min()), "year_max": int(df.year.max()),
        "institutions": int(df.institution.nunique()), "institution_missing": int(df.institution.isna().sum()),
        "excluded_n": len(exc), "included_median_year": float(inc.year.median()),
        "excluded_median_year": float(exc.year.median()),
        "inc_exc_year_p": float(stats.mannwhitneyu(inc.year, exc.year).pvalue),
        "included_median_words": float(inc.words.median()), "excluded_median_words": float(exc.words.median()),
        "partial_year": flow["partial_year"], "partial_year_releases": flow["partial_year_releases"],
        "excluded_no_doi": flow["glioma_related"] - flow["glioma_with_doi"],
        "excluded_no_abstract": flow["glioma_with_doi"] - len(df),
    }

    # ------------------------------------------------------------------ scope
    labels = ["living_human", "animal", "in_vitro", "human_tissue", "computational"]
    R["scope"] = {k: int(df[k].sum()) for k in labels}
    R["scope"]["two_or_more_labels"] = int((df[labels].sum(axis=1) >= 2).sum())
    R["scope"]["cohort_n"] = int(df.no_lh.sum())
    R["scope"]["cohort_pct"] = 100 * df.no_lh.mean()
    R["scope"]["cohort_animal"] = int(coh.animal.sum())
    R["scope"]["cohort_in_vitro"] = int(coh.in_vitro.sum())
    R["scope"]["cohort_human_tissue_only"] = int((coh.human_tissue & ~coh.animal & ~coh.in_vitro).sum())

    # ------------------------------------------------------------------ disclosure
    D = {}
    for w, _ in WINDOWS:
        D[w] = {"specific": jeffreys(coh[f"spec_{w}"].sum(), len(coh)),
                "generic_only_pct": 100 * ((~coh[f"spec_{w}"]) & coh[f"gen_{w}"]).mean(),
                "either": jeffreys(coh[f"anymodel_{w}"].sum(), len(coh))}
    D["w60_institution_boot"] = cluster_boot(coh, lambda d: 100 * d.spec_w60.mean(), "institution")
    one = df.drop_duplicates("doi")
    one = one[one.no_lh]
    D["w60_one_per_article"] = jeffreys(one.spec_w60.sum(), len(one))
    ne = coh[~coh.ependymoma_only]
    D["w60_excl_ependymoma"] = jeffreys(ne.spec_w60.sum(), len(ne))
    D["ependymoma_only_removed"] = int(coh.ependymoma_only.sum())
    named = coh[coh.spec_any]
    D["first_mention_word"] = med_iqr(named.spec_first_word + 1)  # 1-based word position
    D["first_mention_pct"] = med_iqr(100 * named.spec_first_pct)
    D["release_words_cohort"] = med_iqr(coh.release_words)
    D["remaining_steps"] = jeffreys(coh.remaining_steps.sum(), len(coh))
    D["caveat"] = jeffreys(coh.caveat.sum(), len(coh))
    # temporal trend in the primary outcome
    d5 = coh[coh.year <= 2025]
    g = sm.GLM(d5.spec_w60.astype(int), sm.add_constant(d5.year - 2018),
               family=sm.families.Binomial()).fit()
    D["w60_trend_or_per_year"] = {"or": float(np.exp(g.params.iloc[1])),
                                  "lo": float(np.exp(g.conf_int().iloc[1, 0])),
                                  "hi": float(np.exp(g.conf_int().iloc[1, 1])),
                                  "p": float(g.pvalues.iloc[1]), "n": int(len(d5))}
    R["disclosure"] = D

    # ------------------------------------------------------------------ claims
    C = {"n_claims": len(cdf), "n_releases": int(cdf.path.nunique()), "n_articles": int(cdf.doi.nunique()),
         "by_kind": cdf.kind.value_counts().to_dict(),
         "articles_fulltext_held": flow["articles_fulltext_held"],
         "distinct_numbers_per_fulltext_median": flow["distinct_numbers_per_fulltext_median"],
         "distinct_numbers_per_abstract_median": flow["distinct_numbers_per_abstract_median"]}

    def prop(col):
        return lambda d: 100 * d[col].astype(bool).mean()

    for rule, ia, iff, na, nf in [("typed", "in_abstract", "in_fulltext", "null_abstract", "null_fulltext"),
                                  ("untyped", "in_abstract_untyped", "in_fulltext_untyped",
                                   "null_abstract_untyped", "null_fulltext_untyped")]:
        x = {}
        x["abstract"] = jeffreys(cdf[ia].sum(), len(cdf))
        x["abstract_release_boot"] = cluster_boot(cdf, prop(ia), "path")
        x["abstract_null_pct"] = 100 * cdf[na].mean()
        x["abstract_corrected_pct"] = 100 * chance_corrected(cdf[ia].mean(), cdf[na].mean())
        x["abstract_corrected_boot"] = cluster_boot(
            cdf, lambda d: 100 * chance_corrected(d[ia].mean(), d[na].mean()), "path")
        sub = cdf[(~cdf[ia].astype(bool)) & cdf.fulltext_held].copy()
        sub[iff] = sub[iff].astype(bool)
        x["cond_n"] = len(sub)
        x["cond_articles"] = int(sub.doi.nunique())
        x["cond_fulltext"] = jeffreys(sub[iff].sum(), len(sub))
        x["cond_fulltext_release_boot"] = cluster_boot(sub, prop(iff), "path")
        x["cond_null_pct"] = 100 * sub[nf].mean()
        x["cond_corrected_pct"] = 100 * chance_corrected(sub[iff].mean(), sub[nf].mean())
        x["cond_corrected_boot"] = cluster_boot(
            sub, lambda d: 100 * chance_corrected(d[iff].mean(), d[nf].mean()), "path")
        kinds = {}
        for k, gk in cdf.groupby("kind"):
            sk = gk[(~gk[ia].astype(bool)) & gk.fulltext_held]
            kinds[k] = {"n": len(gk), "abstract_pct": 100 * gk[ia].astype(bool).mean(),
                        "abstract_null_pct": 100 * gk[na].mean(),
                        "cond_n": len(sk),
                        "cond_fulltext_pct": (100 * sk[iff].astype(bool).mean()) if len(sk) else None,
                        "cond_null_pct": (100 * sk[nf].mean()) if len(sk) else None}
        x["by_kind"] = kinds
        C[rule] = x
    C["layer_counts"] = cdf.layer.value_counts().to_dict()
    ab = cdf.in_abstract.astype(bool)
    C["flow"] = {"extracted": len(cdf), "abstract_match": int(ab.sum()), "abstract_miss": int((~ab).sum()),
                 "miss_fulltext_held": int((~ab & cdf.fulltext_held).sum()),
                 "miss_fulltext_match": int((~ab & cdf.fulltext_held & cdf.in_fulltext.fillna(False).astype(bool)).sum()),
                 "miss_no_fulltext": int((~ab & ~cdf.fulltext_held).sum())}
    # common denominator: every claim whose article full text is held, both rules
    fh = cdf[cdf.fulltext_held].copy()
    cd = {"n": len(fh), "articles": int(fh.doi.nunique())}
    for rule, col, ncol in [("typed", "in_fulltext", "null_fulltext"), ("untyped", "in_fulltext_untyped", "null_fulltext_untyped")]:
        obs = fh[col].astype(bool)
        cd[rule] = {"fulltext": jeffreys(obs.sum(), len(fh)), "null_pct": 100 * fh[ncol].mean(),
                    "corrected_pct": 100 * chance_corrected(obs.mean(), fh[ncol].mean()),
                    "corrected_boot": cluster_boot(fh.assign(_o=obs.values),
                                                   lambda d, n=ncol: 100 * chance_corrected(d._o.mean(), d[n].mean()), "path")}
    C["common_denominator_fulltext"] = cd
    coh_c = cdf[cdf.no_lh]
    C["cohort_claims"] = len(coh_c)
    C["cohort_abstract"] = jeffreys(coh_c.in_abstract.sum(), len(coh_c))
    R["claims"] = C

    # ------------------------------------------------------------------ access
    A = {"articles": len(art), "unpaywall_oa": jeffreys(art.unpaywall_oa.sum(), len(art)),
         "unpaywall_closed": int((~art.unpaywall_oa).sum()),
         "epmc_free_among_closed": int((art.epmc_free & ~art.unpaywall_oa).sum()),
         "free_rendition": jeffreys(art.free_fulltext_exists.sum(), len(art)),
         "fulltext_held": int(art.fulltext_held.sum()),
         "fulltext_held_pct": 100 * art.fulltext_held.mean(),
         "oa_status": art.oa_status.fillna("unknown").value_counts().to_dict(),
         "second_pass": flow["second_pass_retrieval"]}
    a5 = art[art.year <= 2025]
    g = sm.GLM(a5.unpaywall_oa.astype(int), sm.add_constant(a5.year - 2018),
               family=sm.families.Binomial()).fit()
    A["oa_trend_or_per_year"] = {"or": float(np.exp(g.params.iloc[1])),
                                 "lo": float(np.exp(g.conf_int().iloc[1, 0])),
                                 "hi": float(np.exp(g.conf_int().iloc[1, 1])), "p": float(g.pvalues.iloc[1])}
    R["access"] = A

    # ------------------------------------------------------------------ readability
    Rd = {}
    for col in ["fk_rel", "fk_abs", "smog_rel", "smog_abs", "fog_rel", "fog_abs", "fk_rel_dict", "fk_abs_dict"]:
        Rd[col] = med_iqr(df[col])
    both = df.dropna(subset=["fk_rel", "fk_abs"])
    Rd["paired_diff_fk"] = med_iqr(both.fk_abs - both.fk_rel)
    Rd["paired_wilcoxon_p"] = float(stats.wilcoxon(both.fk_abs, both.fk_rel).pvalue)
    Rd["abstract_higher_pct"] = 100 * (both.fk_abs > both.fk_rel).mean()
    bd = df.dropna(subset=["fk_rel_dict", "fk_abs_dict"])
    Rd["paired_diff_fk_dict"] = med_iqr(bd.fk_abs_dict - bd.fk_rel_dict)
    Rd["spearman_fk_vs_dict_rel"] = float(stats.spearmanr(df.fk_rel, df.fk_rel_dict, nan_policy="omit")[0])
    Rd["spearman_fk_vs_dict_abs"] = float(stats.spearmanr(df.fk_abs, df.fk_abs_dict, nan_policy="omit")[0])
    Rd["abstract_ge16_pct"] = 100 * (df.fk_abs >= 16).mean()
    Rd["release_le8_n"] = int((df.fk_rel <= 8).sum())
    Rd["release_le12_pct"] = 100 * (df.fk_rel <= 12).mean()
    Rd["n_scored"] = int(len(both))
    R["readability"] = Rd

    # ------------------------------------------------------------------ matched source
    m["verified"] = (m.ek_body_method == "aligned") | (m.title_sim >= 0.9)
    multi = (m.doi_releases_sd > 1) | (m.doi_releases_ek > 1)
    M = {"ek_metadata_matches": flow["ek_metadata_matches"], "ek_usable": flow["ek_usable"],
         "pairs": len(m), "pairs_unique_articles": int(m.doi.nunique()),
         "pairs_title_ge_09": int((m.title_sim >= 0.9).sum()),
         "pairs_title_ge_09_pct": 100 * (m.title_sim >= 0.9).mean(),
         "body_aligned": int((m.ek_body_method == "aligned").sum()),
         "body_structural": int((m.ek_body_method == "structural").sum()),
         "verified_pairs": int(m.verified.sum()), "unverified_pairs": int((~m.verified).sum()),
         "institution_field_both": int(m.institution_agree.notna().sum()),
         "institution_token_agree": int((m.institution_agree == True).sum()),  # noqa: E712
         "multi_release_doi_pairs": int(multi.sum()),
         "multi_release_doi_verified": int((multi & m.verified).sum())}
    outs = ["spec_headline", "spec_sent1", "spec_w60", "spec_w100", "spec_any", "remaining_steps", "caveat"]
    for label, L in [("cohort", m[m.no_lh & m.verified]), ("cohort_aligned", m[m.no_lh & (m.ek_body_method == "aligned")]),
                     ("cohort_all_pairs", m[m.no_lh])]:
        tab = {"n": len(L)}
        for w in outs:
            sd, ek = L[f"sd_{w}"].astype(bool), L[f"ek_{w}"].astype(bool)
            b01, b10, p = mcnemar_exact(sd, ek)
            d, lo, hi = newcombe_paired(sd, ek)
            tab[w] = {"sd_pct": 100 * sd.mean(), "ek_pct": 100 * ek.mean(), "agree_pct": 100 * (sd == ek).mean(),
                      "ek_only": b01, "sd_only": b10, "p": p, "diff_pp": d, "diff_lo": lo, "diff_hi": hi}
        tab["sd_words"] = med_iqr(L.sd_words)
        tab["ek_words"] = med_iqr(L.ek_words)
        tab["paired_diff_words"] = med_iqr(L.ek_words - L.sd_words)
        tab["words_wilcoxon_p"] = float(stats.wilcoxon(L.ek_words, L.sd_words).pvalue)
        tab["sd_fk"] = med_iqr(L.sd_fk)
        tab["ek_fk"] = med_iqr(L.ek_fk)
        M[label] = tab
    # matched versus unmatched, within the cohort
    coh2 = coh.copy()
    coh2["matched"] = coh2.path.isin(set(m[m.verified].path))
    mt, um = coh2[coh2.matched], coh2[~coh2.matched]
    M["matched_vs_unmatched"] = {
        "matched_n": len(mt), "unmatched_n": len(um),
        "matched_median_year": float(mt.year.median()), "unmatched_median_year": float(um.year.median()),
        "year_p": float(stats.mannwhitneyu(mt.year, um.year).pvalue),
        "matched_words": float(mt.release_words.median()), "unmatched_words": float(um.release_words.median()),
        "words_p": float(stats.mannwhitneyu(mt.release_words, um.release_words).pvalue),
        "matched_w60_pct": 100 * mt.spec_w60.mean(), "unmatched_w60_pct": 100 * um.spec_w60.mean(),
        "w60_fisher_p": float(stats.fisher_exact(pd.crosstab(coh2.matched, coh2.spec_w60).values)[1])}
    R["matched"] = M

    # ------------------------------------------------------------------ validation design
    V = {}
    for lab, fn in [("releases", "validation_sample_release.csv"), ("claims", "validation_sample_claim.csv"),
                    ("fulltext", "validation_sample_fulltext.csv"), ("extraction", "validation_sample_extraction.csv")]:
        fp = os.path.join(a.validation, fn)
        if os.path.exists(fp):
            fr = pd.read_csv(fp)
            V[lab] = {st: {"N": int(gg.N_h.iloc[0]), "n": len(gg), "weight": float(gg.weight.iloc[0])}
                      for st, gg in fr.groupby("stratum")}
            if lab == "releases":
                coh_map = dict(zip(df.path, df.no_lh))
                fr["cohort"] = fr.path.map(coh_map)
                pop = df.assign(stratum=np.where(df.spec_w60, "A_pred_positive", "B_pred_negative"))
                V["releases_by_cohort"] = {
                    f"{st}|{'cohort' if c else 'non_cohort'}": {"N": int(((pop.stratum == st) & (pop.no_lh == c)).sum()),
                                                               "n": int(((fr.stratum == st) & (fr.cohort == c)).sum())}
                    for st in ["A_pred_positive", "B_pred_negative"] for c in [True, False]}
    for lab, fn in [("calibration_releases", "calibration_releases.csv"), ("calibration_claims", "calibration_claims.csv")]:
        fp = os.path.join(a.validation, fn)
        if os.path.exists(fp):
            V[lab] = {"n": int(len(pd.read_csv(fp)))}
    R["validation_design"] = V

    os.makedirs(a.out, exist_ok=True)
    json.dump(R, open(os.path.join(a.out, "statistics.json"), "w"), indent=1, default=float)
    write_tables(R, os.path.join(a.out, "supplementary_tables.txt"))
    print("written", os.path.join(a.out, "statistics.json"))


def ci(x):
    return f"{x['pct']:.1f} ({x['lo']:.1f}-{x['hi']:.1f})"


def write_tables(R, path):
    o = []
    P = o.append
    c = R["corpus"]
    P("Table S1. Corpus flow")
    for l, v in [("Brain-tumour releases in the ScienceDaily topic archive", c["brain_tumour_releases"]),
                 ("Glioma or related glial tumour", c["glioma_related"]),
                 ("With a DOI in the journal reference", c["glioma_with_doi"]),
                 ("With a source abstract of >=60 words (analysed)", c["analysed_pairs"]),
                 ("Unique source articles", c["unique_articles"]),
                 ("Articles generating more than one release", c["articles_multiple_releases"]),
                 ("Releases with >=1 unique numerical expression", R["claims"]["n_releases"]),
                 ("Articles with a free full-text rendition", R["access"]["free_rendition"]["k"]),
                 ("Articles with full text obtained and parsed", R["access"]["fulltext_held"]),
                 ("EurekAlert! records matched by DOI", R["matched"]["ek_metadata_matches"]),
                 ("EurekAlert! records with usable text", R["matched"]["ek_usable"]),
                 ("One-to-one ScienceDaily-EurekAlert! release pairs", R["matched"]["pairs"])]:
        P(f"  {l:58s} {v:>6}")
    P(f"  Excluded glioma releases: {c['excluded_no_doi']} without a DOI, {c['excluded_no_abstract']} without a source abstract of >=60 words")
    P(f"  {c['partial_year']} is a partial year (harvest {R['corpus'].get('harvest_date', '6 August 2026')}): {c['partial_year_releases']} releases")
    P(f"  Included vs excluded glioma releases: median year {c['included_median_year']:.0f} vs "
      f"{c['excluded_median_year']:.0f} (Mann-Whitney p={c['inc_exc_year_p']:.3f}); median words "
      f"{c['included_median_words']:.0f} vs {c['excluded_median_words']:.0f}")
    P("")
    s = R["scope"]
    P(f"Table S2. Evidence labels detected in source abstracts (multi-label, n={c['analysed_pairs']})")
    for k in ["living_human", "animal", "in_vitro", "human_tissue", "computational"]:
        P(f"  {k:22s} {s[k]:4d} {100*s[k]/c['analysed_pairs']:5.1f}%")
    P(f"  {'two or more labels':22s} {s['two_or_more_labels']:4d}")
    P(f"  cohort (no detected living-human outcome) {s['cohort_n']} ({s['cohort_pct']:.1f}%): "
      f"animal {s['cohort_animal']}, in vitro {s['cohort_in_vitro']}, human tissue only {s['cohort_human_tissue_only']}")
    P("")
    D = R["disclosure"]
    P(f"Table S3. Model disclosure by text window, cohort n={s['cohort_n']}")
    P(f"  {'window':18s} {'specific model % (95% CI)':>27s} {'generic only %':>15s} {'either % (95% CI)':>22s}")
    for w, l in WINDOWS:
        P(f"  {l:18s} {ci(D[w]['specific']):>27s} {D[w]['generic_only_pct']:15.1f} {ci(D[w]['either']):>22s}")
    lo, hi = D["w60_institution_boot"]
    P(f"  First 60 words, institution-clustered bootstrap: {D['w60']['specific']['pct']:.1f} ({lo:.1f}-{hi:.1f})")
    P(f"  First 60 words, one release per article (n={D['w60_one_per_article']['n']}): {ci(D['w60_one_per_article'])}")
    P(f"  First 60 words, excluding {D['ependymoma_only_removed']} ependymoma-only releases: {ci(D['w60_excl_ependymoma'])}")
    t = D["w60_trend_or_per_year"]
    P(f"  First 60 words, trend 2011-2025: OR per year {t['or']:.3f} ({t['lo']:.3f}-{t['hi']:.3f}), p={t['p']:.3f}")
    fm = D["first_mention_word"]
    P(f"  First specific mention (n={fm['n']}): median word {fm['median']:.0f} (IQR {fm['q1']:.0f}-{fm['q3']:.0f}); "
      f"median {D['first_mention_pct']['median']:.0f}% of release length")
    P(f"  Remaining translational steps stated: {ci(D['remaining_steps'])}; any limitation stated: {ci(D['caveat'])}")
    P("")
    C = R["claims"]
    P(f"Table S4. Traceability of {C['n_claims']} unique numerical expressions, by matching rule")
    for rule, lab in [("typed", "Type-matched rule (primary)"), ("untyped", "Untyped rule (comparison)")]:
        x = C[rule]
        P(f"  {lab}")
        P(f"    present in free abstract           {ci(x['abstract'])}; release-clustered "
          f"{x['abstract_release_boot'][0]:.1f}-{x['abstract_release_boot'][1]:.1f}")
        P(f"    cross-article chance rate          {x['abstract_null_pct']:.1f}")
        P(f"    chance-corrected                   {x['abstract_corrected_pct']:.1f} "
          f"({x['abstract_corrected_boot'][0]:.1f}-{x['abstract_corrected_boot'][1]:.1f})")
        P(f"    abstract-absent with full text     n={x['cond_n']} in {x['cond_articles']} articles")
        P(f"    present in full text               {ci(x['cond_fulltext'])}; release-clustered "
          f"{x['cond_fulltext_release_boot'][0]:.1f}-{x['cond_fulltext_release_boot'][1]:.1f}")
        P(f"    cross-article chance rate          {x['cond_null_pct']:.1f}")
        P(f"    chance-corrected                   {x['cond_corrected_pct']:.1f} "
          f"({x['cond_corrected_boot'][0]:.1f}-{x['cond_corrected_boot'][1]:.1f})")
    P(f"  Median distinct numbers per source: abstract {C['distinct_numbers_per_abstract_median']:.0f}, "
      f"full text {C['distinct_numbers_per_fulltext_median']:.0f}")
    fl = C["flow"]
    P(f"  Flow, type-matched rule: {fl['extracted']} expressions; {fl['abstract_match']} matched in the abstract; "
      f"{fl['abstract_miss']} not matched; of these {fl['miss_fulltext_held']} had full text held "
      f"({fl['miss_fulltext_match']} matched there) and {fl['miss_no_fulltext']} had no full text assessed")
    cd = C["common_denominator_fulltext"]
    P(f"  Common denominator: all {cd['n']} expressions whose article full text is held ({cd['articles']} articles)")
    for rule in ("typed", "untyped"):
        x = cd[rule]
        P(f"    {rule:8s} matched in full text {ci(x['fulltext'])}; chance {x['null_pct']:.1f}; chance-corrected "
          f"{x['corrected_pct']:.1f} ({x['corrected_boot'][0]:.1f} to {x['corrected_boot'][1]:.1f})")
    P("  By expression type, type-matched rule")
    P(f"    {'type':16s} {'n':>5s} {'abstract %':>11s} {'chance %':>9s} {'cond n':>7s} {'full text %':>12s} {'chance %':>9s}")
    for k, v in sorted(C["typed"]["by_kind"].items(), key=lambda kv: -kv[1]["n"]):
        ft = "" if v["cond_fulltext_pct"] is None else f"{v['cond_fulltext_pct']:.1f}"
        nl = "" if v["cond_null_pct"] is None else f"{v['cond_null_pct']:.1f}"
        P(f"    {k:16s} {v['n']:5d} {v['abstract_pct']:11.1f} {v['abstract_null_pct']:9.1f} {v['cond_n']:7d} {ft:>12s} {nl:>9s}")
    P("")
    A = R["access"]
    P("Table S5. Access status of source articles")
    P(f"  Open access by Unpaywall: {ci(A['unpaywall_oa'])} of {A['articles']}")
    P(f"  Free Europe PMC rendition among {A['unpaywall_closed']} Unpaywall-closed: {A['epmc_free_among_closed']}")
    P(f"  Free full-text rendition of any kind: {ci(A['free_rendition'])}")
    P(f"  Full text obtained and parsed: {A['fulltext_held']} ({A['fulltext_held_pct']:.1f}%)")
    P(f"  Unpaywall status: {A['oa_status']}")
    t = A["oa_trend_or_per_year"]
    P(f"  Open-access trend 2011-2025: OR per year {t['or']:.3f} ({t['lo']:.3f}-{t['hi']:.3f}), p={t['p']:.2g}")
    sp = A["second_pass"]
    P(f"  Second-pass retrieval: attempted {sp['attempted']}, parsed {sp['parsed']}, free rendition existed for "
      f"{sp['free_rendition_exists']}; failures {sp['failures']}")
    P("")
    Rd = R["readability"]
    P(f"Table S6. Readability (median, IQR), n={Rd['n_scored']} pairs scored")
    for k, l in [("fk_rel", "Flesch-Kincaid, release"), ("fk_abs", "Flesch-Kincaid, abstract"),
                 ("smog_rel", "SMOG, release"), ("smog_abs", "SMOG, abstract"),
                 ("fog_rel", "Gunning Fog, release"), ("fog_abs", "Gunning Fog, abstract"),
                 ("fk_rel_dict", "Flesch-Kincaid (dictionary syllables), release"),
                 ("fk_abs_dict", "Flesch-Kincaid (dictionary syllables), abstract")]:
        x = Rd[k]
        P(f"  {l:48s} {x['median']:5.1f} ({x['q1']:.1f}-{x['q3']:.1f})")
    x = Rd["paired_diff_fk"]
    P(f"  Paired difference abstract minus release (FK): median {x['median']:+.1f} (IQR {x['q1']:.1f} to {x['q3']:.1f}); "
      f"Wilcoxon p={Rd['paired_wilcoxon_p']:.1e}; abstract higher in {Rd['abstract_higher_pct']:.1f}%")
    P(f"  Paired difference, dictionary syllables: median {Rd['paired_diff_fk_dict']['median']:+.1f}; Spearman rho "
      f"heuristic vs dictionary: release {Rd['spearman_fk_vs_dict_rel']:.3f}, abstract {Rd['spearman_fk_vs_dict_abs']:.3f}")
    P(f"  Abstracts at grade >=16: {Rd['abstract_ge16_pct']:.1f}%; releases at grade <=12: {Rd['release_le12_pct']:.1f}%; "
      f"releases at grade <=8: {Rd['release_le8_n']}")
    P("")
    M = R["matched"]
    P(f"Matched-source pairing: {M['pairs']} one-to-one pairs; EurekAlert! body aligned to the ScienceDaily opening in "
      f"{M['body_aligned']}, structurally cleaned in {M['body_structural']}; verified same-release pairs (aligned or headline "
      f"similarity >=0.9) {M['verified_pairs']}, unverified {M['unverified_pairs']}; issuing institution named in both "
      f"records {M['institution_field_both']}, sharing a name token {M['institution_token_agree']}; pairs from DOIs with "
      f">1 release {M['multi_release_doi_pairs']} (verified {M['multi_release_doi_verified']})")
    P("")
    for lab, title in [("cohort", "Table S7. Matched-source comparison, verified same-release pairs in the cohort"),
                       ("cohort_aligned", "Table S8. Matched-source comparison, pairs with the EurekAlert! body aligned to the ScienceDaily opening"),
                       ("cohort_all_pairs", "Table S8b. Matched-source comparison, all one-to-one pairs in the cohort")]:
        T = M[lab]
        P(f"{title} (n={T['n']})")
        for w in ["spec_headline", "spec_sent1", "spec_w60", "spec_w100", "spec_any", "remaining_steps", "caveat"]:
            r = T[w]
            P(f"  {w:16s} SD {r['sd_pct']:5.1f}  EK {r['ek_pct']:5.1f}  EK-SD {r['diff_pp']:+5.1f} ({r['diff_lo']:+.1f} to {r['diff_hi']:+.1f})  "
              f"agree {r['agree_pct']:5.1f}  EK only {r['ek_only']:3d}  SD only {r['sd_only']:3d}  p={r['p']:.3f}")
        P(f"  words SD {T['sd_words']['median']:.0f} vs EK {T['ek_words']['median']:.0f}; paired difference "
          f"{T['paired_diff_words']['median']:+.0f}, Wilcoxon p={T['words_wilcoxon_p']:.1e}; FK SD "
          f"{T['sd_fk']['median']:.1f} vs EK {T['ek_fk']['median']:.1f}")
        P("")
    mu = M["matched_vs_unmatched"]
    P("Table S9. Cohort releases in verified matched pairs versus all other cohort releases")
    P(f"  matched n={mu['matched_n']}: median year {mu['matched_median_year']:.0f}, words {mu['matched_words']:.0f}, "
      f"model in first 60 words {mu['matched_w60_pct']:.1f}%")
    P(f"  unmatched n={mu['unmatched_n']}: median year {mu['unmatched_median_year']:.0f}, words {mu['unmatched_words']:.0f}, "
      f"model in first 60 words {mu['unmatched_w60_pct']:.1f}%")
    P(f"  year p={mu['year_p']:.2g}; words p={mu['words_p']:.2f}; disclosure Fisher p={mu['w60_fisher_p']:.3f}")
    P(f"  pairs={M['pairs']}; headline similarity >=0.9 in {M['pairs_title_ge_09']} ({M['pairs_title_ge_09_pct']:.1f}%)")
    P("")
    V = R["validation_design"]
    if V:
        P("Table S10. Validation sampling design")
        for lab, st in V.items():
            if lab == "releases_by_cohort" or lab.startswith("calibration"):
                continue
            for k, v in st.items():
                P(f"  {lab:9s} {k:26s} N={v['N']:4d} n={v['n']:4d} weight={v['weight']:.3f}")
        if "releases_by_cohort" in V:
            P("  Release sample by automated cohort membership (population N, sampled n):")
            for k, v in V["releases_by_cohort"].items():
                P(f"    {k:34s} N={v['N']:4d} n={v['n']:4d}")
        cal = [f"{k.replace('calibration_', '')} n={v['n']}" for k, v in V.items() if k.startswith("calibration")]
        if cal:
            P("  Calibration sets, drawn from outside all validation samples and not used for estimation: " + "; ".join(cal))
    open(path, "w").write("\n".join(o) + "\n")


if __name__ == "__main__":
    main()
