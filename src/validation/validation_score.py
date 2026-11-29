"""Score the reconciled validation workbook with design weights.

Usage:
  python validation_score.py Reconciliation_and_Scoring.xlsx [--key KEY_machine_labels_SEALED.xlsx]
                             [--out-dir validation_results] [--B 2000]

Outputs (in --out-dir):
  performance.csv     design-weighted sensitivity, specificity, PPV, NPV, reference prevalence and
                      stratified bootstrap intervals; inter-coder agreement and kappa
  estimates.json      human-coded, design-weighted estimates used in the manuscript
  disagreements.csv   pre-reconciliation disagreement types (answers of the two coders, count)
  extraction.csv      extraction audit: recall of machine extraction against coder enumeration,
                      false inclusions, and type-value collisions within releases

Reference standard: consensus (CON_) answers. Excluded: U or cannot_assess, empty consensus or
machine cells, and rows flagged SEEN IN DESIGN.
"""
import argparse
import json
import os

import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
from coders import CODES  # noqa: E402
CA, CB = CODES

PERF = [
    ("01_RELEASES", "H_COHORT", "M_COHORT", "R2", "Cohort membership"),
    ("01_RELEASES", "H_LH", "M_LH", "R2", "Living-human outcome in abstract"),
    ("01_RELEASES", "CON_R5", "M_R5", "R5", "Model named in first 60 words (primary)"),
    ("01_RELEASES", "CON_R3", "M_R3", "R3", "Model named in headline"),
    ("01_RELEASES", "CON_R4", "M_R4", "R4", "Model named in first sentence"),
    ("01_RELEASES", "CON_R7", "M_R7", "R7", "Model named anywhere"),
    ("01_RELEASES", "CON_R8", "M_R8", "R8", "Stage wording in first 60 words"),
    ("01_RELEASES", "CON_R11", "M_R11", "R11", "Further work stated"),
    ("01_RELEASES", "CON_R12", "M_R12", "R12", "Limitation stated"),
    ("02_CLAIMS", "H_C3", "M_C3_typed", "C3", "Abstract support, type-matched rule"),
    ("02_CLAIMS", "H_C3", "M_C3_untyped", "C3", "Abstract support, value-only rule"),
    ("03_FULLTEXT", "H_F1", "M_F1_typed", "F1", "Full-text support, type-matched rule"),
    ("03_FULLTEXT", "H_F1", "M_F1_untyped", "F1", "Full-text support, value-only rule"),
]
SUPPORTED = {"DIRECT_MATCH", "TRANSPARENT_DERIVATION"}
UNSUPPORTED = {"SAME_NUMBER_DIFFERENT_RESULT", "NO_SUPPORT_FOUND"}


def up(s):
    return s.astype(str).str.strip().str.upper().replace({"NAN": "", "NONE": ""})


def derive(df):
    """Recompute the H_ helper columns from CON_ answers (the workbook formulas are not needed)."""
    if "CON_R2" in df:
        r2 = up(df.CON_R2)
        df["H_LH"] = np.where(r2.isin(["LH_ONLY", "LH_MIXED"]), "Y", np.where(r2.isin(["", "U"]), r2, "N"))
        df["H_COHORT"] = np.where(r2.isin(["HT_NO_PATIENT_OUTCOME", "AC_LAB"]), "Y", np.where(r2.isin(["", "U"]), r2, "N"))
    for c, h in (("CON_C3", "H_C3"), ("CON_F1", "H_F1")):
        if c in df:
            v = up(df[c])
            df[h] = np.where(v.isin(SUPPORTED), "Y", np.where(v.isin(UNSUPPORTED), "N", np.where(v == "", "", "U")))
    return df


def confusion(t, p, w):
    tp = w[t & p].sum(); fp = w[~t & p].sum(); fn = w[t & ~p].sum(); tn = w[~t & ~p].sum()
    r = lambda a, b: np.nan if a + b == 0 else a / (a + b)  # noqa: E731
    n = tp + fp + fn + tn
    return {"sensitivity": r(tp, fn), "specificity": r(tn, fp), "ppv": r(tp, fp), "npv": r(tn, fn),
            "prevalence": (tp + fn) / n if n else np.nan}


def kappa(a, b, cats=None):
    ok = (a != "") & (b != "") & (a != "U") & (b != "U")
    a, b = a[ok], b[ok]
    if not len(a):
        return np.nan, np.nan, 0
    cats = cats or sorted(set(a) | set(b))
    po = (a.values == b.values).mean()
    pe = sum((a == c).mean() * (b == c).mean() for c in cats)
    return po, (po - pe) / (1 - pe) if pe < 1 else np.nan, len(a)


def strat_boot(sub, fn, B, rng):
    strata = [g for _, g in sub.groupby("STRATUM")]
    out = []
    for _ in range(B):
        out.append(fn(pd.concat([g.iloc[rng.integers(0, len(g), len(g))] for g in strata])))
    return out


def score(path, key_path=None, B=2000, seed=1):
    rng = np.random.default_rng(seed)
    sheets = {s: derive(pd.read_excel(path, sheet_name=s, keep_default_na=False, na_values=[""])) for s in ("01_RELEASES", "02_CLAIMS", "03_FULLTEXT")}
    perf, dis = [], []
    for sheet, ref, m, d, label in PERF:
        df = sheets[sheet]
        po, kap, nk = kappa(up(df[f"{CA}_{d}"]), up(df[f"{CB}_{d}"]))
        t, p = up(pd.Series(df[ref])), up(df[m])
        keep = t.isin(["Y", "N"]) & p.isin(["Y", "N"]) & (df["FLAG"].fillna("") != "SEEN IN DESIGN")
        sub = df[keep].assign(_t=(t[keep] == "Y").values, _p=(p[keep] == "Y").values)
        res = {"decision": label, "reference": ref, "machine": m, "n_scored": len(sub),
               "coder_agreement": po, "coder_kappa": kap, "n_coder_pairs": nk}
        if len(sub):
            est = confusion(sub._t.values, sub._p.values, sub.WEIGHT.values.astype(float))
            bt = strat_boot(sub, lambda s: confusion(s._t.values, s._p.values, s.WEIGHT.values.astype(float)), B, rng)
            for k, v in est.items():
                res[k] = v
                res[k + "_lo"], res[k + "_hi"] = np.nanpercentile([b[k] for b in bt], [2.5, 97.5])
            res["sensitivity_unweighted_contrast_only"] = confusion(sub._t.values, sub._p.values, np.ones(len(sub)))["sensitivity"]
        perf.append(res)
        a, b = up(df[f"{CA}_{d}"]), up(df[f"{CB}_{d}"])
        for (x, y), n in pd.Series(list(zip(a[a != b], b[a != b]))).value_counts().items():
            dis.append({"decision": d, "coder1": x, "coder2": y, "n": int(n)})
    perf = pd.DataFrame(perf)

    # human-coded, design-weighted estimates
    rel = sheets["01_RELEASES"]
    rel = rel[rel["FLAG"].fillna("") != "SEEN IN DESIGN"]
    elig = (up(rel.CON_R1) == "Y") & (pd.Series(rel.H_COHORT, index=rel.index) == "Y")
    E = {}

    def wprop(sub, col):
        v = up(sub[col])
        ok = v.isin(["Y", "N"])
        w = sub.WEIGHT.astype(float)
        return np.nan if (w[ok].sum() == 0) else float((w[ok] * (v[ok] == "Y")).sum() / w[ok].sum())

    # linked naming among all eligible releases: NA (model not named in the first 60 words) counts as not linked
    rel = rel.assign(_R6=np.where(up(rel.CON_R6) == "Y", "Y", np.where(up(rel.CON_R6).isin(["N", "NA"]), "N", "")))
    for col, name in (("CON_R5", "model_first60"), ("_R6", "model_linked_first60"), ("CON_R8", "stage_wording_first60"),
                      ("CON_R7", "model_anywhere")):
        sub = rel[elig]
        e = wprop(sub, col)
        bt = strat_boot(rel.assign(_e=elig.values), lambda s, c=col: wprop(s[s._e], c), B, rng)
        E[f"human_{name}_pct"] = 100 * e
        E[f"human_{name}_lo"], E[f"human_{name}_hi"] = (100 * np.nanpercentile(bt, [2.5, 97.5])).tolist()
    either = rel.assign(_either=np.where((up(rel.CON_R5) == "Y") | (up(rel.CON_R8) == "Y"), "Y",
                                         np.where(up(rel.CON_R5).isin(["Y", "N"]) & up(rel.CON_R8).isin(["Y", "N"]), "N", "")))
    E["human_model_or_stage_first60_pct"] = 100 * wprop(either[elig], "_either")
    E["human_eligible_weighted_n"] = float(rel[elig].WEIGHT.astype(float).sum())
    E["human_eligible_sample_n"] = int(elig.sum())
    cl = sheets["02_CLAIMS"]
    c1 = up(cl.CON_C1)
    E["human_study_claim_pct"] = 100 * float((cl.WEIGHT[c1 == "Y"]).sum() / cl.WEIGHT[c1.isin(["Y", "N"])].sum()) \
        if c1.isin(["Y", "N"]).any() else np.nan
    h3 = pd.Series(cl.H_C3)
    ok = h3.isin(["Y", "N"])
    E["human_abstract_supported_pct"] = 100 * float((cl.WEIGHT[ok & (h3 == "Y")]).sum() / cl.WEIGHT[ok].sum()) if ok.any() else np.nan
    typed_pos = up(cl.M_C3_typed) == "Y"
    sndr = up(cl.CON_C3) == "SAME_NUMBER_DIFFERENT_RESULT"
    E["machine_abstract_matches_same_number_different_result_pct"] = \
        100 * float((cl.WEIGHT[typed_pos & sndr]).sum() / cl.WEIGHT[typed_pos & up(cl.CON_C3).ne("")].sum()) \
        if (typed_pos & up(cl.CON_C3).ne("")).any() else np.nan
    ft = sheets["03_FULLTEXT"]
    hf = pd.Series(ft.H_F1)
    okf = hf.isin(["Y", "N"])
    E["human_fulltext_supported_pct_frame"] = 100 * float((ft.WEIGHT[okf & (hf == "Y")]).sum() / ft.WEIGHT[okf].sum()) if okf.any() else np.nan

    # extraction audit
    ext_rows = []
    try:
        cnt = pd.read_excel(path, sheet_name="04a_EXTRACTION_COUNTS")
        ent = pd.read_excel(path, sheet_name="04b_EXTRACTION_ENTRIES")
        mach = pd.read_excel(key_path, sheet_name="05_EXTRACTION_EXPRESSIONS") if key_path else None
        for coder in (CA, CB):
            e = ent[ent.CODER.astype(str).str.upper() == coder].copy()
            if e.empty:
                continue
            e["v"] = pd.to_numeric(e.VALUE_AS_WRITTEN.astype(str).str.replace(",", "").str.extract(r"([\d.]+)")[0], errors="coerce")
            close = lambda a, b: abs(a - b) <= max(0.02 * abs(a), 0.05)  # noqa: E731
            wmap = dict(zip(cnt.ROW_ID, cnt.WEIGHT.astype(float)))
            # releases the coder enumerated, including those with zero claims (E1 = 0, no entry rows)
            col = f"{coder}_E1"
            listed = set(e.ROW_ID) | set(cnt.ROW_ID[pd.to_numeric(cnt[col], errors="coerce").notna()]) if col in cnt else set(e.ROW_ID)
            for rid in sorted(listed):
                g = e[e.ROW_ID == rid]
                mv = mach[mach.ROW_ID == rid].M_value.astype(float).tolist() if mach is not None else []
                hv = g.v.dropna().tolist()
                found = sum(any(close(v, x) for x in mv) for v in hv)
                extra = sum(not any(close(x, v) for v in hv) for x in mv)
                coll = int(g.groupby(["CLAIM_TYPE", "v"]).size().gt(1).sum()) if len(g) else 0
                ext_rows.append({"coder": coder, "ROW_ID": rid, "weight": wmap.get(rid, 1.0), "human_claims": len(hv),
                                 "found_by_machine": int(found), "machine_expressions": len(mv),
                                 "machine_not_listed_by_coder": int(extra), "type_value_collisions": coll})
        ext = pd.DataFrame(ext_rows)
        if not ext.empty:
            for coder, g in ext.groupby("coder"):
                E[f"extraction_recall_{coder}"] = float((g.weight * g.found_by_machine).sum() / max((g.weight * g.human_claims).sum(), 1e-9))
                E[f"extraction_recall_unweighted_{coder}"] = float(g.found_by_machine.sum() / max(g.human_claims.sum(), 1))
                E[f"extraction_machine_not_listed_{coder}"] = int(g.machine_not_listed_by_coder.sum())
                E[f"extraction_machine_total_{coder}"] = int(g.machine_expressions.sum())
                E[f"extraction_collisions_{coder}"] = int(g.type_value_collisions.sum())
                E[f"extraction_releases_{coder}"] = int(len(g))
            both = ext.pivot_table(index="ROW_ID", columns="coder", values="human_claims")
            if {CA, CB} <= set(both.columns):
                b = both.dropna()
                E["extraction_coders_same_count_pct"] = float(100 * (b[CA] == b[CB]).mean()) if len(b) else np.nan
                E["extraction_coders_releases"] = int(len(b))
        E["extraction_releases_with_counts"] = int(cnt[f"{CA}_E1"].notna().sum())
    except Exception as exc:  # extraction sheets not yet filled
        E["extraction_note"] = f"not scored: {type(exc).__name__}"
        ext = pd.DataFrame(ext_rows)
    return perf, E, pd.DataFrame(dis), ext


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("workbook")
    ap.add_argument("--key", default=None)
    ap.add_argument("--out-dir", default="validation_results")
    ap.add_argument("--B", type=int, default=2000)
    a = ap.parse_args()
    os.makedirs(a.out_dir, exist_ok=True)
    perf, E, dis, ext = score(a.workbook, a.key, a.B)
    perf.to_csv(os.path.join(a.out_dir, "performance.csv"), index=False)
    json.dump(E, open(os.path.join(a.out_dir, "estimates.json"), "w"), indent=1, default=float)
    dis.to_csv(os.path.join(a.out_dir, "disagreements.csv"), index=False)
    ext.to_csv(os.path.join(a.out_dir, "extraction.csv"), index=False)
    with pd.option_context("display.width", 220, "display.max_columns", 30):
        print(perf[["decision", "n_scored", "coder_agreement", "coder_kappa", "sensitivity", "specificity", "ppv", "npv"]].round(3).to_string(index=False))
    print(json.dumps(E, indent=1, default=float))
