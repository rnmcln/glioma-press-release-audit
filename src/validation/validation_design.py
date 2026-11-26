"""Validation sample: stratified random sample with known inclusion probabilities.

Two strata at each level are defined by the classifier's prediction; every selected row
carries a design weight w = N_h / n_h, and every performance quantity is estimated on
weighted counts, including outcomes that were not used to stratify.

Release level (N = 608): strata by predicted specific model in the first 60 words.
  A  predicted positive   N_A = 85   n_A = 85    w = 1.000
  B  predicted negative   N_B = 523  n_B = 130   w = 4.023
Claim level (N = 997): strata by the value-only abstract match used when the sample was
drawn (column in_abstract_untyped).
  P  predicted in abstract       N_P = 297  n_P = 60  w = 4.950
  Q  predicted not in abstract   N_Q = 700  n_Q = 60  w = 11.667
Because inclusion probabilities are known, the sample also supports design-weighted
estimation for the type-matched rule.
Full-text level (abstract-absent claims with full text held, N = 507, less the claims
inspected while the type-matched rule was developed, listed in seen_in_development.json):
strata by the type-matched full-text prediction, 40 rows each (drawn 26 November 2026).

Sensitivity is TP/(TP+FN) and specificity TN/(TN+FP) on weighted counts; intervals use a
bootstrap that resamples within strata.

Usage: python validation_design.py data/derived data/validation
"""
import sys
import numpy as np
import pandas as pd

DERIVED = sys.argv[1] if len(sys.argv) > 1 else "data/derived"
OUT = sys.argv[2] if len(sys.argv) > 2 else "data/validation"

SEED = 20260807


def draw():
    df = pd.read_csv(f"{DERIVED}/releases_features.csv")
    rng = np.random.default_rng(SEED)

    A = df[df.spec_w60 == True]
    B = df[df.spec_w60 == False]
    nA, nB = len(A), 130
    sA = A.copy()
    sB = B.sample(nB, random_state=SEED)
    sA["stratum"], sB["stratum"] = "A_pred_positive", "B_pred_negative"
    sA["N_h"], sB["N_h"] = len(A), len(B)
    sA["n_h"], sB["n_h"] = nA, nB
    rel = pd.concat([sA, sB])
    rel["weight"] = rel.N_h / rel.n_h

    cdf = pd.read_csv(f"{DERIVED}/claims.csv")
    P = cdf[cdf.in_abstract_untyped]
    Q = cdf[~cdf.in_abstract_untyped]
    sP = P.sample(60, random_state=SEED + 1).copy()
    sQ = Q.sample(60, random_state=SEED + 2).copy()
    sP["stratum"], sQ["stratum"] = "P_pred_in_abstract", "Q_pred_not_in_abstract"
    sP["N_h"], sQ["N_h"] = len(P), len(Q)
    sP["n_h"], sQ["n_h"] = 60, 60
    cl = pd.concat([sP, sQ])
    cl["weight"] = cl.N_h / cl.n_h
    return rel, cl


def draw_fulltext(n_per_stratum=40):
    """Full-text sample, drawn after the type-matched rule was fixed (26 November 2026).

    Population: claims absent from the abstract under the type-matched rule whose article
    full text is held (N = 507). Strata by the type-matched full-text prediction.
    """
    cdf = pd.read_csv(f"{DERIVED}/claims.csv")
    pop = cdf[(~cdf.in_abstract) & cdf.fulltext_held].copy()
    pop["in_fulltext"] = pop.in_fulltext.astype(bool)
    # claims inspected while the type-matched rule was developed are outside the frame
    import json, os
    seen_path = os.path.join(OUT if os.path.exists(os.path.join(OUT, "seen_in_development.json"))
                             else "data/validation", "seen_in_development.json")
    seen = set(json.load(open(seen_path))["fulltext_development_audit_claims"])
    key = pop.path + "|" + pop.kind + "|" + pop.value.astype(str)
    pop = pop[~key.isin(seen)]
    F = pop[pop.in_fulltext]
    G = pop[~pop.in_fulltext]
    sF = F.sample(n_per_stratum, random_state=SEED + 3).copy()
    sG = G.sample(n_per_stratum, random_state=SEED + 4).copy()
    sF["stratum"], sG["stratum"] = "F_pred_in_fulltext", "G_pred_not_in_fulltext"
    sF["N_h"], sG["N_h"] = len(F), len(G)
    sF["n_h"], sG["n_h"] = n_per_stratum, n_per_stratum
    ft = pd.concat([sF, sG])
    ft["weight"] = ft.N_h / ft.n_h
    return ft


def weighted_confusion(truth, pred, w):
    """truth and pred are boolean arrays, w the design weights."""
    tp = w[(truth) & (pred)].sum(); fp = w[(~truth) & (pred)].sum()
    fn = w[(truth) & (~pred)].sum(); tn = w[(~truth) & (~pred)].sum()
    def r(a, b): return np.nan if (a + b) == 0 else a / (a + b)
    n = tp + fp + fn + tn
    po = (tp + tn) / n
    pe = ((tp + fn) * (tp + fp) + (fp + tn) * (fn + tn)) / n ** 2
    return dict(TP=tp, FP=fp, FN=fn, TN=tn,
                sensitivity=r(tp, fn), specificity=r(tn, fp),
                ppv=r(tp, fp), npv=r(tn, fn),
                prevalence=(tp + fn) / n, agreement=po,
                kappa=np.nan if pe == 1 else (po - pe) / (1 - pe))


def bootstrap_ci(d, truth_col, pred_col, B=2000, seed=1):
    rng = np.random.default_rng(seed)
    out = {k: [] for k in ("sensitivity", "specificity", "ppv", "npv", "prevalence")}
    strata = [g for _, g in d.groupby("stratum")]
    for _ in range(B):
        s = pd.concat([g.iloc[rng.integers(0, len(g), len(g))] for g in strata])
        c = weighted_confusion(s[truth_col].values.astype(bool),
                               s[pred_col].values.astype(bool), s.weight.values)
        for k in out:
            out[k].append(c[k])
    return {k: (np.nanpercentile(v, 2.5), np.nanpercentile(v, 97.5)) for k, v in out.items()}


if __name__ == "__main__":
    rel, cl = draw()
    ft = draw_fulltext()
    ft.to_csv(f"{OUT}/validation_sample_fulltext.csv", index=False)
    print(f"full-text sample n={len(ft)}: " +
          ", ".join(f"{s} n={len(g)} N={g.N_h.iloc[0]} w={g.weight.iloc[0]:.3f}"
                    for s, g in ft.groupby("stratum")))
    rel.to_csv(f"{OUT}/validation_sample_release_drawn.csv", index=False)
    cl.to_csv(f"{OUT}/validation_sample_claim_drawn.csv", index=False)
    print(f"release sample n={len(rel)}: " +
          ", ".join(f"{s} n={len(g)} N={g.N_h.iloc[0]} w={g.weight.iloc[0]:.3f}"
                    for s, g in rel.groupby("stratum")))
    print(f"claim sample n={len(cl)}: " +
          ", ".join(f"{s} n={len(g)} N={g.N_h.iloc[0]} w={g.weight.iloc[0]:.3f}"
                    for s, g in cl.groupby("stratum")))
    # demonstrate that weighting recovers the corpus prevalence of the machine prediction
    df = pd.read_csv(f"{DERIVED}/releases_features.csv")
    est = (rel.spec_w60 * rel.weight).sum() / rel.weight.sum()
    print(f"\nweighted estimate of classifier-positive rate: {100*est:.2f}%"
          f"  (corpus value {100*df.spec_w60.mean():.2f}%)")
