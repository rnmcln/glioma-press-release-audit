"""Document-level text measures.

All measures are deterministic functions of the release text, the source abstract
and, where obtained, the article full text.

1. Evidence scope of the source abstract (multi-label).
2. Disclosure of the experimental model in the release, by nested text window.
3. Extraction of quantitative claims from the release.
4. Traceability of each claim in a source text, by type-matched value.
5. Readability (Flesch-Kincaid, SMOG, Gunning Fog).
"""
import re

import numpy as np

# --------------------------------------------------------------------------------------
# 1. Evidence scope of the source abstract
# --------------------------------------------------------------------------------------
# HUMAN_TISSUE is limited to ex vivo human material and tumour-derived molecular data.
# Design descriptors such as "registry", "medical records" and "retrospective" do not
# denote ex vivo material and are not part of it.
LIVING_HUMAN = re.compile(
    r"\b(?:randomi[sz]ed|randomly assigned|double-blind|placebo-controlled|"
    r"phase\s?(?:1|2|3|I|II|III)\b|clinical trial|enrolled|enrolment|enrollment|"
    r"we recruited|recruited \d|participants (?:were|underwent)|"
    r"patients (?:were|underwent|received|treated with|who received|with newly diagnosed)|"
    r"\d+\s+patients\b|cohort of \d+|in patients with|"
    r"(?:overall|progression[- ]free|event[- ]free) survival (?:was|of|in patients)|"
    r"(?:median|1-year|2-year|5-year) (?:overall )?survival)\b", re.I)
ANIMAL = re.compile(r"\b(?:mice|mouse|murine|rats?|rodents?|zebrafish|in vivo|xenograft|"
                    r"orthotopic|transgenic)\b", re.I)
INVITRO = re.compile(r"\b(?:in vitro|cell lines?|cultured|primary cultures?|organoids?|"
                     r"spheroids?|knockdown|knockout|transfect|CRISPR|siRNA|shRNA|"
                     r"immunoblot|cells?)\b", re.I)
HUMAN_TISSUE = re.compile(r"\b(?:tumou?r (?:tissue|samples?|specimens?)|biops(?:y|ies)|"
                          r"autops(?:y|ies)|surgical specimens?|TCGA|CGGA)\b", re.I)
COMPUTATIONAL = re.compile(r"\b(?:in silico|simulation|mathematical model|agent-based|"
                           r"machine learning|deep learning|neural network)\b", re.I)


def scope(abstract):
    a = abstract or ""
    lab = {"living_human": bool(LIVING_HUMAN.search(a)),
           "animal": bool(ANIMAL.search(a)),
           "in_vitro": bool(INVITRO.search(a)),
           "human_tissue": bool(HUMAN_TISSUE.search(a)),
           "computational": bool(COMPUTATIONAL.search(a))}
    lab["n_labels"] = sum(lab.values())
    # cohort: no detected living-human outcome, with animal, in vitro or ex vivo evidence
    lab["no_lh"] = (not lab["living_human"]) and (lab["animal"] or lab["in_vitro"]
                                                  or lab["human_tissue"])
    return lab


# --------------------------------------------------------------------------------------
# 2. Model disclosure
# --------------------------------------------------------------------------------------
SPECIFIC_MODEL = re.compile(
    r"\b(?:mice|mouse|mouse's|murine|rats?|rodents?|zebrafish|drosophila|fruit fl(?:y|ies)|"
    r"pigs?|primates?|monkeys?|dogs?|canine|"
    r"cell lines?|cultured cells?|cell cultures?|tissue culture|in vitro|"
    r"organoids?|spheroids?|tumou?r organoids?|"
    r"xenografts?|orthotopic|allografts?|patient[- ]derived xenografts?|\bPDX\b|"
    r"ex vivo|petri dish(?:es)?|in a dish|culture dish(?:es)?|"
    r"donated (?:tumou?r )?tissue|resected tissue|tumou?r samples? (?:from|donated))\b", re.I)

GENERIC_STAGE = re.compile(
    r"\b(?:preclinical|pre-clinical|early[- ]stage research|laboratory (?:model|study|research|work)|"
    r"in the lab(?:oratory)?|proof[- ]of[- ]concept|animal model|animals?|"
    r"not (?:yet )?(?:been )?tested in (?:humans?|people|patients?)|"
    r"has not been tested clinically|before (?:it|this) can be (?:used|given) (?:in|to) (?:humans?|patients?))\b",
    re.I)

REMAINING_STEPS = re.compile(
    r"\b(?:further (?:studies|study|research|work|testing|trials|investigation)|"
    r"additional (?:studies|research|trials|work)|more research (?:is )?(?:needed|required)|"
    r"next steps?|remains? to be (?:seen|tested|determined|established)|"
    r"clinical trials? (?:are|will be|would be|remain) (?:needed|required|necessary)|"
    r"needs? (?:to be )?(?:further )?(?:confirmed|validated|replicated)|"
    r"before (?:it|this|the treatment|the approach) can be used)\b", re.I)

CAVEAT = re.compile(
    r"\b(?:limitation|caveat|cautio(?:n|us|ned)|however, the (?:study|results|findings)|"
    r"small (?:sample|number)|preliminary|do(?:es)? not (?:prove|establish|mean)|"
    r"cannot (?:conclude|be assumed)|it is (?:not )?(?:yet )?(?:un)?clear whether)\b", re.I)

WINDOWS = ("headline", "sent1", "w60", "w100", "w120", "any")


def _windows(title, body):
    words = body.split()
    sents = [s for s in re.split(r"(?<=[.!?])\s+", body) if s.strip()]
    return {"headline": title or "", "sent1": sents[0] if sents else "",
            "w60": " ".join(words[:60]), "w100": " ".join(words[:100]),
            "w120": " ".join(words[:120]), "any": body}


def disclosure(title, body):
    body = body or ""
    w = _windows(title, body)
    out = {}
    for k in WINDOWS:
        out[f"spec_{k}"] = bool(SPECIFIC_MODEL.search(w[k]))
        out[f"gen_{k}"] = bool(GENERIC_STAGE.search(w[k]))
        out[f"anymodel_{k}"] = out[f"spec_{k}"] or out[f"gen_{k}"]
    words = body.split()
    m = SPECIFIC_MODEL.search(body)
    idx = len(body[:m.start()].split()) if m else None  # zero-based word index of first match
    out.update(spec_first_word=idx,
               spec_first_pct=(idx / len(words)) if (idx is not None and words) else None,
               release_words=len(words),
               remaining_steps=bool(REMAINING_STEPS.search(body)),
               caveat=bool(CAVEAT.search(body)))
    return out


# --------------------------------------------------------------------------------------
# 3. Quantitative claims in the release
# --------------------------------------------------------------------------------------
NUM = r"(\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?)"
COUNT_NOUNS = (r"patients?|participants?|people|individuals|mice|rats|animals?|samples?|"
               r"specimens?|tumou?rs?|cases?|subjects?|women|men|children|adults|donors|controls")
CLAIM_PATTERNS = [
    ("percent", re.compile(NUM + r"\s?(?:%|per ?cent)", re.I)),
    ("fold", re.compile(NUM + r"[\s-]?fold", re.I)),
    ("duration", re.compile(NUM + r"\s?(?:months?|weeks?|days?|years?)\b", re.I)),
    ("count", re.compile(r"\b" + NUM + r"\s+(?:patients?|participants?|people|mice|"
                         r"animals?|samples?|tumou?rs?|cases?|subjects?)\b", re.I)),
    ("ratio", re.compile(r"\b" + NUM + r"\s+(?:out of|in|of)\s+" + NUM + r"\b", re.I)),
]
EXCLUDE_CTX = re.compile(
    r"\b(19|20)\d{2}\b|\bfunded\b|\bgrant\b|\bR01\b|\bNCT\d+|\bdoi\b|"
    r"\byears? (?:old|of age)\b|\bage[ds]? \d", re.I)
# population-level background statistics come from registries, not from the study
BACKGROUND_CTX = re.compile(
    r"\b(?:each year|every year|annually|per year|per 100,?000|incidence|prevalence|"
    r"in the (?:United States|US|UK)|worldwide|globally|are diagnosed|"
    r"American Cancer Society|Cancer Research UK|National Cancer Institute|"
    r"most common|accounts? for|five[- ]year survival rate)\b", re.I)
UNIT_RE = re.compile(r"(months?|weeks?|days?|years?)", re.I)

SURVIVAL_CTX = re.compile(r"\b(?:survival|survived|lived|median survival|overall survival|"
                          r"progression[- ]free|life expectancy|prolong\w* life)\b", re.I)
FOLLOWUP_CTX = re.compile(r"\b(?:follow(?:ed)?[- ]up|followed for|over a period of|monitored for|"
                          r"study period|duration of the study)\b", re.I)
TREATMENT_CTX = re.compile(r"\b(?:treated for|treatment (?:period|course|lasted)|dosed|"
                           r"administered (?:for|over)|cycles?)\b", re.I)


def duration_subtype(context):
    if SURVIVAL_CTX.search(context):
        return "survival"
    if FOLLOWUP_CTX.search(context):
        return "follow_up"
    if TREATMENT_CTX.search(context):
        return "treatment"
    return "other_duration"


def _decimals(raw):
    raw = raw.replace(",", "")
    return len(raw.split(".")[1]) if "." in raw else 0


def extract_claims(text):
    """Return one record per distinct (type, value) in the release."""
    claims, seen = [], set()
    text = text or ""
    for kind, pat in CLAIM_PATTERNS:
        for m in pat.finditer(text):
            ctx = text[max(0, m.start() - 45): m.end() + 25]
            if EXCLUDE_CTX.search(ctx) or BACKGROUND_CTX.search(ctx):
                continue
            nums = [g for g in m.groups() if g is not None]
            for j, grp in enumerate(nums):
                v = float(grp.replace(",", ""))
                if v == 0 or (kind == "duration" and v > 200):
                    continue
                key = (kind, v)
                if key in seen:
                    continue
                seen.add(key)
                rec = {"kind": kind, "value": v, "decimals": _decimals(grp),
                       "context": re.sub(r"\s+", " ", ctx).strip(), "unit": None,
                       "partner": None}
                if kind == "duration":
                    rec["unit"] = UNIT_RE.search(m.group(0)).group(1).lower().rstrip("s")
                    rec["kind"] = duration_subtype(rec["context"])
                if kind == "ratio":
                    rec["partner"] = float(nums[1 - j].replace(",", ""))
                claims.append(rec)
    return claims


# --------------------------------------------------------------------------------------
# 4. Traceability of a claim in a source text
# --------------------------------------------------------------------------------------
# A claim is traceable when its value occurs in the source with the same meaning:
# percentages as percentages, durations as durations (with unit conversion), counts
# attached to a count noun or written as n = x, fold changes as fold changes, and both
# terms of an "a of b" ratio within one sentence. The untyped rule (any number in the
# source, its x100 or /100 transform, or a rounding of it) is retained for comparison.
_NUM = r"(\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?)"
# A unit may follow the last of a coordinated list of values ("69.4 and 82.5 weeks",
# "9.16 ± 2.13%") or precede it ("days 1, 28, 56 and 112"); every value in the list
# then carries the unit.
_LIST = _NUM + r"(?:\s*(?:,|and|or|to|–|-|±|\+/-)\s*" + _NUM.replace("(", "(?:", 1) + r")*"
_PCT_U = r"(?:%|per ?cent|percent(?:age)?)"
_DUR_U = r"(months?|mos?|weeks?|wks?|days?|years?|yrs?)"
SRC_PERCENT = re.compile(r"(" + _LIST + r")\s?" + _PCT_U, re.I)
SRC_FOLD = re.compile(_NUM + r"(?:[\s-]?fold|\s?times)\b", re.I)
SRC_DURATION = re.compile(r"(" + _LIST + r")\s?" + _DUR_U + r"\b", re.I)
SRC_DURATION_PRE = re.compile(r"\b" + _DUR_U + r"\s+(" + _LIST + r")", re.I)
SRC_COUNT = re.compile(_NUM + r"\s+(?:[\w-]+\s+){0,2}?(?:" + COUNT_NOUNS + r")\b", re.I)
SRC_N = re.compile(r"\b[nN]\s?=\s?" + _NUM)
MONTHS = {"day": 1 / 30.4375, "d": 1 / 30.4375, "week": 7 / 30.4375, "wk": 7 / 30.4375,
          "month": 1.0, "mo": 1.0, "year": 12.0, "yr": 12.0}


def _f(x):
    return float(x.replace(",", ""))


def _vals(span):
    return {_f(x) for x in re.findall(r"\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?", span)}


def _unit_key(u):
    u = u.lower()
    for k in ("month", "week", "year", "day", "mo", "wk", "yr"):
        if u.startswith(k):
            return k
    return u


def source_index(text):
    t = text or ""
    sents = [s for s in re.split(r"(?<=[.!?;])\s+", t) if s.strip()]
    return {
        "all": {_f(x) for x in re.findall(r"\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?", t)},
        "percent": {x for m in SRC_PERCENT.finditer(t) for x in _vals(m.group(1))},
        "fold": {_f(m.group(1)) for m in SRC_FOLD.finditer(t)},
        "months": ({x * MONTHS[_unit_key(m.group(m.lastindex))] for m in SRC_DURATION.finditer(t)
                    for x in _vals(m.group(1))} |
                   {x * MONTHS[_unit_key(m.group(1))] for m in SRC_DURATION_PRE.finditer(t)
                    for x in _vals(m.group(2))}),
        "count": {_f(m.group(1)) for m in SRC_COUNT.finditer(t)} | {_f(m.group(1)) for m in SRC_N.finditer(t)},
        "sent_nums": [{_f(x) for x in re.findall(r"\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?", s)} for s in sents],
    }


def _close(v, s, dec):
    tol = max(0.02 * abs(v), 0.5 * 10 ** (-dec) + 1e-9)
    return abs(s - v) <= tol


def traceable_typed(claim, idx):
    v, dec, kind = claim["value"], claim.get("decimals", 0), claim["kind"]
    if kind == "percent":
        return any(_close(v, s, dec) for s in idx["percent"])
    if kind == "fold":
        return any(_close(v, s, dec) for s in idx["fold"])
    if kind == "count":
        return any(_close(v, s, dec) for s in idx["count"])
    if kind == "ratio":
        p = claim.get("partner")
        return any((any(_close(v, s, dec) for s in ns) and
                    (p is None or any(_close(p, s, 0) for s in ns))) for ns in idx["sent_nums"])
    # durations, compared in the release's unit
    f = MONTHS[_unit_key(claim["unit"])]
    return any(_close(v, s / f, dec) for s in idx["months"])


def traceable_untyped(value, nums, tol_rel=0.02):
    for c in (value, value / 100.0, value * 100.0):
        for s in nums:
            if s == 0:
                continue
            if abs(s - c) <= max(tol_rel * abs(c), 0.05):
                return True
            if abs(round(s) - c) < 1e-9 or abs(round(s, 1) - c) < 1e-9:
                return True
    return False


# --------------------------------------------------------------------------------------
# 5. Readability
# --------------------------------------------------------------------------------------
VOWELS = "aeiouy"


def syllables(word):
    w = re.sub(r"[^a-z]", "", word.lower())
    if not w:
        return 0
    n, prev = 0, False
    for ch in w:
        v = ch in VOWELS
        if v and not prev:
            n += 1
        prev = v
    if w.endswith("e") and n > 1:
        n -= 1
    return max(n, 1)


def _sw(text):
    sents = [s for s in re.split(r"(?<=[.!?])\s+", text or "") if s.strip()]
    words = re.findall(r"[A-Za-z']+", text or "")
    return sents, words


def flesch_kincaid(text, syl=syllables):
    sents, words = _sw(text)
    if len(sents) < 2 or len(words) < 30:
        return np.nan
    s = sum(syl(w) for w in words)
    return 0.39 * len(words) / len(sents) + 11.8 * s / len(words) - 15.59


def smog(text):
    sents, words = _sw(text)
    if len(sents) < 3:
        return np.nan
    poly = sum(1 for w in words if syllables(w) >= 3)
    return 1.0430 * np.sqrt(poly * 30 / len(sents)) + 3.1291


def gunning_fog(text):
    sents, words = _sw(text)
    if len(sents) < 2 or len(words) < 30:
        return np.nan
    cw = sum(1 for w in words if syllables(w) >= 3)
    return 0.4 * (len(words) / len(sents) + 100 * cw / len(words))
