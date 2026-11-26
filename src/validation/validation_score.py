"""Score the reconciled validation workbook with design weights.

Usage:
  python validation_score.py Reconciliation_and_Scoring.xlsx [--out validation_results.csv] [--B 2000]

Reads the CON_ (consensus), SS_ and SP_ (pre-reconciliation) and M_ (machine) columns of sheets
01_RELEASES, 02_CLAIMS and 03_FULLTEXT. For each decision it reports design-weighted
sensitivity, specificity, PPV, NPV and reference prevalence with stratified bootstrap
intervals, and unweighted inter-coder agreement and Cohen's kappa. Rows answered U, rows
with a missing consensus or machine value, and rows flagged SEEN IN DESIGN are excluded.
"""
import argparse

import numpy as np
import pandas as pd

DECISIONS = [
    ("01_RELEASES", "R2", "M_R2", "R2 living-human outcome in abstract"),
    ("01_RELEASES", "R3", "M_R3", "R3 animal / in vitro / ex vivo evidence"),
    ("01_RELEASES", "R4", "M_R4", "R4 model named in headline"),
    ("01_RELEASES", "R5", "M_R5", "R5 model named in first sentence"),
    ("01_RELEASES", "R6", "M_R6", "R6 model named in first 60 words (primary)"),
    ("01_RELEASES", "R7", "M_R7", "R7 model named anywhere"),
    ("01_RELEASES", "R8", "M_R8", "R8 stage wording in first 60 words"),
    ("01_RELEASES", "R11", "M_R11", "R11 further work stated"),
    ("01_RELEASES", "R12", "M_R12", "R12 limitation stated"),
    ("02_CLAIMS", "C3", "M_C3_typed", "C3 in abstract, type-matched rule (primary)"),
    ("02_CLAIMS", "C3", "M_C3_untyped", "C3 in abstract, value-only rule"),
    ("03_FULLTEXT", "F1", "M_F1_typed", "F1 in full text, type-matched rule (primary)"),
    ("03_FULLTEXT", "F1", "M_F1_untyped", "F1 in full text, value-only rule"),
]


def confusion(t, p, w):
    tp = w[t & p].sum(); fp = w[~t & p].sum(); fn = w[t & ~p].sum(); tn = w[~t & ~p].sum()
    r = lambda a, b: np.nan if a + b == 0 else a / (a + b)  # noqa: E731
    n = tp + fp + fn + tn
    return {"sensitivity": r(tp, fn), "specificity": r(tn, fp), "ppv": r(tp, fp), "npv": r(tn, fn),
            "prevalence": (tp + fn) / n if n else np.nan}


def kappa(a, b):
    ok = a.isin(["Y", "N"]) & b.isin(["Y", "N"])
    a, b = a[ok], b[ok]
    if not len(a):
        return np.nan, np.nan, 0
    po = (a == b).mean()
    pe = (a == "Y").mean() * (b == "Y").mean() + (a == "N").mean() * (b == "N").mean()
    return po, (po - pe) / (1 - pe) if pe < 1 else np.nan, len(a)


def score(path, B=2000, seed=1):
    rows = []
    rng = np.random.default_rng(seed)
    for sheet, d, m, label in DECISIONS:
        df = pd.read_excel(path, sheet_name=sheet)
        po, kap, nk = kappa(df[f"SS_{d}"].astype(str).str.strip().str.upper(),
                            df[f"SP_{d}"].astype(str).str.strip().str.upper())
        con = df[f"CON_{d}"].astype(str).str.strip().str.upper()
        mm = df[m].astype(str).str.strip().str.upper()
        keep = con.isin(["Y", "N"]) & mm.isin(["Y", "N"]) & (df["FLAG"].fillna("") != "SEEN IN DESIGN")
        sub = df[keep].assign(_t=(con[keep] == "Y").values, _p=(mm[keep] == "Y").values)
        res = {"decision": label, "n_scored": len(sub), "coder_agreement": po, "coder_kappa": kap, "n_kappa": nk}
        if len(sub):
            est = confusion(sub._t.values, sub._p.values, sub.WEIGHT.values.astype(float))
            boots = {k: [] for k in est}
            strata = [g for _, g in sub.groupby("STRATUM")]
            for _ in range(B):
                s = pd.concat([g.iloc[rng.integers(0, len(g), len(g))] for g in strata])
                c = confusion(s._t.values, s._p.values, s.WEIGHT.values.astype(float))
                for k in c:
                    boots[k].append(c[k])
            for k, v in est.items():
                res[k] = v
                res[k + "_lo"], res[k + "_hi"] = np.nanpercentile(boots[k], [2.5, 97.5])
            res["sensitivity_unweighted_contrast_only"] = confusion(sub._t.values, sub._p.values,
                                                                    np.ones(len(sub)))["sensitivity"]
        rows.append(res)
    return pd.DataFrame(rows)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("workbook")
    ap.add_argument("--out", default="validation_results.csv")
    ap.add_argument("--B", type=int, default=2000)
    a = ap.parse_args()
    out = score(a.workbook, a.B)
    out.to_csv(a.out, index=False)
    with pd.option_context("display.width", 200, "display.max_columns", 30):
        print(out.round(3).to_string(index=False))
