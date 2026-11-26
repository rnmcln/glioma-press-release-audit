"""Build the coder workbooks, the sealed key and the reconciliation workbook.

Usage:
  python build_workbooks.py --raw data/raw --derived data/derived --validation data/validation --out validation_package

Row order is shuffled with a fixed seed so that strata cannot be inferred from position;
both coders receive identical rows in identical order. Coders see only source text.
"""
import argparse
import json
import os
import re
import sys

import numpy as np
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill, Border, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import textmeasures as tm  # noqa: E402

SEED = 20261126
GREY = PatternFill("solid", fgColor="EEF0F3")
YELLOW = PatternFill("solid", fgColor="FFF5CC")
SEEN = PatternFill("solid", fgColor="E3D7EE")
HEAD = PatternFill("solid", fgColor="D8DEE9")
THIN = Border(bottom=Side(style="thin", color="4C566A"))
WRAP = Alignment(wrap_text=True, vertical="top")
YNU = '"Y,N,U"'
CLAIM_TYPES = '"count,percentage,ratio,fold_change,survival_duration,follow_up_duration,treatment_duration,other_duration,not_a_claim,U"'
KIND_TO_TYPE = {"count": "count", "percent": "percentage", "ratio": "ratio", "fold": "fold_change",
                "survival": "survival_duration", "follow_up": "follow_up_duration",
                "treatment": "treatment_duration", "other_duration": "other_duration"}
CODERS = [("SS", "Sarah Schmidt"), ("SP", "Sunish Pamnani")]

# ----------------------------------------------------------------------------- content


def sentences(text):
    return [s for s in re.split(r"(?<=[.!?])\s+", text or "") if s.strip()]


def release_sentence(release_text, context):
    """The sentence(s) of the release containing the claim's extraction context."""
    core = re.sub(r"\s+", " ", context).strip()
    probe = core[10:-10] if len(core) > 30 else core
    for s in sentences(release_text):
        if probe in re.sub(r"\s+", " ", s):
            return s.strip()
    i = release_text.find(probe)
    return release_text[max(0, i - 200): i + 260].strip() if i >= 0 else core


UNIT_M = {"day": 1 / 30.4375, "week": 7 / 30.4375, "month": 1.0, "year": 12.0}


UNIT_RE = re.compile(r"\s?(days?|d\b|weeks?|wks?|months?|mos?|years?|yrs?)", re.I)
TYPE_AFTER = {"percent": re.compile(r"\s?(%|per ?cent|percent)", re.I),
              "count": re.compile(r"\s+(?:[\w-]+\s+){0,2}?(?:" + tm.COUNT_NOUNS + r")\b", re.I)}


def _unit_key(u):
    u = u.lower()
    return "day" if u.startswith("d") else "week" if u.startswith("w") else "year" if u.startswith("y") else "month"


def passages(fulltext, claim, width=220, max_n=12):
    """Places in the full text where a number compatible with the claim value occurs.

    Compatible: the value or a rounding of it; for percentages also the proportion written
    as a decimal (40% and 0.40); for durations also the value converted to another time
    unit when that unit is written after it.
    Passages where the number carries the same type marker as the claim (a percent sign,
    a time unit, a count noun) are listed first.
    """
    v = float(claim["value"])
    unit = claim.get("unit")
    kind = claim.get("kind")
    out = []
    for m in re.finditer(r"\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?", fulltext):
        s = float(m.group(0).replace(",", ""))
        if s == 0:
            continue
        after = fulltext[m.end(): m.end() + 40]
        close = lambda c: abs(s - c) <= max(0.02 * abs(c), 0.05) or abs(round(s) - c) < 1e-9 \
            or abs(round(s, 1) - c) < 1e-9  # noqa: E731
        base = {v} | ({v / 100} if (kind == "percent" and "." in m.group(0)) else set())
        hit, typed = any(close(c) for c in base), False
        if unit:
            um = UNIT_RE.match(after)
            if um:
                conv = v * UNIT_M[unit] / UNIT_M[_unit_key(um.group(1))]
                if close(conv):
                    hit, typed = True, True
        elif kind in TYPE_AFTER and close(v):
            typed = bool(TYPE_AFTER[kind].match(after))
        if hit:
            a, b = max(0, m.start() - width), min(len(fulltext), m.end() + width)
            out.append((0 if typed else 1, len(out), ("…" if a else "") + fulltext[a:m.start()] + "【" + m.group(0)
                        + "】" + fulltext[m.end():b] + ("…" if b < len(fulltext) else "")))
    n = len(out)
    if n == 0:
        return 0, "(no number compatible with this value occurs in the retrieved full text)"
    shown = sorted(out)[:max_n]
    txt = "\n\n".join(f"[{i + 1}] {p}" for i, (_, _, p) in enumerate(shown))
    if n > max_n:
        txt += f"\n\n({n - max_n} further occurrences not shown; passages where the number carries the same unit or sign as the claim are listed first)"
    return n, txt


def ckey(df):
    return df.path + "|" + df.kind + "|" + df.value.astype(str)


# ----------------------------------------------------------------------------- workbook helpers


def write_sheet(ws, df, source_cols, input_cols, widths, validations, seen_col=None):
    cols = list(df.columns)
    ws.append(cols)
    for j, c in enumerate(cols, 1):
        cell = ws.cell(row=1, column=j)
        cell.font = Font(bold=True)
        cell.fill = HEAD
        cell.alignment = Alignment(wrap_text=True, vertical="center")
        cell.border = THIN
        ws.column_dimensions[get_column_letter(j)].width = widths.get(c, 14)
    for _, r in df.iterrows():
        ws.append([None if (isinstance(x, float) and np.isnan(x)) else x for x in r.tolist()])
    n = len(df) + 1
    for i in range(2, n + 1):
        seen = seen_col and ws.cell(row=i, column=cols.index(seen_col) + 1).value == "SEEN IN DESIGN"
        for j, c in enumerate(cols, 1):
            cell = ws.cell(row=i, column=j)
            cell.alignment = WRAP
            if c in input_cols:
                cell.fill = YELLOW
            elif c in source_cols:
                cell.fill = SEEN if seen else GREY
        ws.row_dimensions[i].height = 150
    ws.freeze_panes = ws.cell(row=2, column=3)
    for formula, colnames, kind in validations:
        if kind == "list":
            dv = DataValidation(type="list", formula1=formula, allow_blank=True, showErrorMessage=True,
                                errorTitle="Invalid entry", error="Choose a value from the dropdown list.")
        else:
            dv = DataValidation(type="whole", operator="between", formula1="0", formula2="20000",
                                allow_blank=True, showErrorMessage=True, errorTitle="Invalid entry",
                                error="Enter a whole number (0 if the model is not named).")
        ws.add_data_validation(dv)
        for c in colnames:
            L = get_column_letter(cols.index(c) + 1)
            dv.add(f"{L}2:{L}{n}")
    ws.auto_filter.ref = f"A1:{get_column_letter(len(cols))}{n}"


def text_sheet(wb, title, lines, width=120):
    ws = wb.create_sheet(title)
    ws.column_dimensions["A"].width = width
    for ln in lines:
        ws.append([ln])
        c = ws.cell(row=ws.max_row, column=1)
        c.alignment = Alignment(wrap_text=True, vertical="top")
        if ln and (ln.isupper() or ln.startswith("#")):
            c.font = Font(bold=True)
            c.value = ln.lstrip("# ")
    return ws


DEFINITIONS = [
    ("R1", "Is the release about glioma or another glial tumor?", "Glioma, glioblastoma, astrocytoma, oligodendroglioma, diffuse midline glioma, DIPG, ependymoma, pediatric high-grade glioma is a principal subject.", "Meningioma, metastases, lymphoma, medulloblastoma, pituitary tumors; a glial tumor only mentioned in passing; 'brain cancer' with no type named.", "Methods or imaging work applied to gliomas: Y."),
    ("R2", "Does the SOURCE ABSTRACT report a finding measured in living people?", "Trials of any phase; cohorts; case series; registry or record-based analyses of patients; imaging, symptoms, survival or blood measurements in identified people.", "Only animals, cell lines, cultures, organoids, xenografts, excised or archival tissue, or computational data.", "Tissue removed at surgery and analyzed afterwards: N. Patient-derived xenograft: N. Patient cohort plus mouse experiments: Y. Retrospective survival analysis of patients: Y."),
    ("R3", "Does the SOURCE ABSTRACT report work in animals, in cultured cells, or on ex vivo human tissue or tumor-derived molecular data?", "Any of: animal experiments; cell lines, cultures, organoids, spheroids; analysis of resected tumor tissue, biopsies, autopsy material; tumor genomic data sets (eg, TCGA).", "None of these (eg, a purely clinical trial, a registry analysis, an imaging study of patients, a pure simulation).", "Answer independently of R2; a study can be Y for both."),
    ("R4", "Is the experimental system named in the HEADLINE?", "See 'Naming the experimental system' below.", "Not named in the headline.", "Use the HEADLINE column only."),
    ("R5", "Is the experimental system named in the FIRST SENTENCE?", "As R4, applied to FIRST_SENTENCE.", "", ""),
    ("R6", "Is the experimental system named within the FIRST 60 WORDS? (primary outcome)", "As R4, applied to WORDS_1_60.", "", "A term in the headline but not in the first 60 words: N."),
    ("R7", "Is the experimental system named ANYWHERE in the release?", "As R4, applied to RELEASE_FULL_TEXT.", "", ""),
    ("R8", "Does the FIRST 60 WORDS contain generic stage wording?", "'preclinical', 'in the lab(oratory)', 'laboratory study/model/research', 'early-stage research', 'proof of concept', 'animal model(s)', 'animals', 'not yet tested in humans', 'before it can be used in patients'.", "None of these phrases.", "Answer regardless of R6: a release can name the system and also use stage wording."),
    ("R9", "Word number of the FIRST mention naming the experimental system", "If R7 = Y: approximate word number in the release body (first word = 1), to the nearest 10.", "If R7 = N: enter 0.", "The headline is not counted."),
    ("R10", "Exact wording of that first mention", "Type the phrase as written, eg 'in mouse models of glioma'.", "Leave blank if R7 = N.", "Used to find terms the lexicon misses."),
    ("R11", "Does the release state that further work is needed before clinical use?", "Further studies, trials, testing or validation needed; must happen before use in patients; not yet tested in people; a clinical trial is now under way.", "No such statement.", "Aspiration only ('we hope this will lead to treatments'): N. Institutional boilerplate not about this finding: N."),
    ("R12", "Does the release state any limitation or caveat of the study?", "Small sample, preliminary findings, a stated limitation, caution about interpretation, 'does not prove', 'it is not yet clear whether'.", "No such statement.", "R11 statements alone do not count as a limitation."),
    ("C1", "Is this number a study claim?", "A result, quantity or characteristic of the study described.", "Background or context: incidence, general survival of the disease, numbers diagnosed per year, funding, dates, ages as context.", "'The team studied 52 patients': Y. 'Median survival is 15 months' as general background: N."),
    ("C2", "What type of claim is it?", "Choose from the list. A survival duration describes how long people or animals lived; follow-up describes how long they were observed.", "not_a_claim if C1 = N.", ""),
    ("C3", "Does the SOURCE ABSTRACT report this same quantity with this value?", "Same quantity, same value; allow rounding ('about 40%' vs 39.4%), percent vs proportion (40% vs 0.40), and unit conversion (2 years vs 24 months).", "Value absent, or the number appears only describing something else (eg release '30% improvement', abstract '30 patients').", "Write the reason in NOTES whenever a number appears but describes something else."),
    ("F1", "Do the CANDIDATE PASSAGES from the full text report this same quantity with this value?", "Any passage reports the same quantity with a compatible value (rounding, percent vs proportion, unit conversion allowed).", "No passage reports the same quantity; or the cell states that no compatible number occurs.", "Numbers in references, affiliations, dates, figure labels or unrelated quantities: N. If more passages exist than are shown and none shown matches, answer from what is shown and note it."),
]

NAMING = [
    "NAMING THE EXPERIMENTAL SYSTEM (R4 to R7, R9, R10)",
    "Counts: a species (mice, mouse, rats, rodents, zebrafish, pigs, dogs, monkeys); a preparation (cell line, cultured cells, cell culture, in vitro, tissue culture, organoid, spheroid); a model type (xenograft, orthotopic, patient-derived xenograft, PDX); human material used ex vivo (donated tumor tissue, resected tissue analyzed in the laboratory); plain-language equivalents ('grown in a dish', 'in mouse brains').",
    "Does not count: 'preclinical'; 'laboratory research', 'in the lab', 'early-stage research', 'proof of concept'; 'not tested in humans'; 'animal models' or 'animal studies' with no species named (these are stage wording, R8); the bare word 'cells' or 'glioma cells' without a preparation ('cultured', 'cell line', 'in a dish').",
    "A term inside a quotation from an investigator counts.",
]


def build(args):
    raw, der, val, out = args.raw, args.derived, args.validation, args.out
    os.makedirs(out, exist_ok=True)
    recs = json.load(open(os.path.join(raw, "pairs_ft.json")))
    by_path = {r["path"]: r for r in recs}
    oa = json.load(open(os.path.join(raw, "oa_texts.json")))
    ft_text = {r["doi"].lower(): r["fulltext"] for r in recs if r["fulltext"]}
    for d, t in oa.items():
        ft_text.setdefault(d, t)
    feat = pd.read_csv(os.path.join(der, "releases_features.csv")).set_index("path")
    claims = pd.read_csv(os.path.join(der, "claims.csv"))
    claims["key"] = ckey(claims)
    claims = claims.drop_duplicates("key").set_index("key")
    s_rel = pd.read_csv(os.path.join(val, "validation_sample_release.csv"))
    s_cl = pd.read_csv(os.path.join(val, "validation_sample_claim.csv"))
    s_ft = pd.read_csv(os.path.join(val, "validation_sample_fulltext.csv"))
    prev = json.load(open(os.path.join(val, "previously_seen.json")))
    prev_rel = {p.replace("releases_", "/releases/", 1).replace("_", "/", 2) for p in prev["release_ids"]}
    prev_cl = set(prev["claim_ids"])
    rng = np.random.default_rng(SEED)

    # ------------------------------------------------------------------ releases
    s_rel = s_rel.iloc[rng.permutation(len(s_rel))].reset_index(drop=True)
    R, K = [], []
    for i, r in s_rel.iterrows():
        rec = by_path[r.path]
        body = rec["release_text"]
        rid = f"R{i + 1:03d}"
        flag = "SEEN IN DESIGN" if r.path in prev_rel else ""
        R.append({"ROW_ID": rid, "FLAG": flag, "URL": "https://www.sciencedaily.com" + r.path,
                  "HEADLINE": rec.get("title", ""), "FIRST_SENTENCE": (sentences(body) or [""])[0],
                  "WORDS_1_60": " ".join(body.split()[:60]), "RELEASE_FULL_TEXT": body,
                  "SOURCE_ABSTRACT": rec["abstract"],
                  "R1_glioma": None, "R2_living_human_outcome": None, "R3_animal_invitro_exvivo": None,
                  "R4_model_headline": None, "R5_model_first_sentence": None, "R6_model_first60": None,
                  "R7_model_anywhere": None, "R8_stage_wording_first60": None, "R9_first_mention_word": None,
                  "R10_first_mention_wording": None, "R11_further_work_stated": None,
                  "R12_limitation_stated": None, "NOTES": None})
        f = feat.loc[r.path]
        yn = lambda x: "Y" if bool(x) else "N"  # noqa: E731
        K.append({"ROW_ID": rid, "path": r.path, "flag": flag, "stratum": r.stratum, "weight": r.weight,
                  "M_R1": "Y", "M_R2": yn(f.living_human), "M_R3": yn(f.animal or f.in_vitro or f.human_tissue),
                  "M_cohort": yn(f.no_lh), "M_R4": yn(f.spec_headline), "M_R5": yn(f.spec_sent1),
                  "M_R6": yn(f.spec_w60), "M_R7": yn(f.spec_any), "M_R8": yn(f.gen_w60),
                  "M_R9": (int(f.spec_first_word) + 1) if not pd.isna(f.spec_first_word) else 0,
                  "M_R11": yn(f.remaining_steps), "M_R12": yn(f.caveat)})
    rel_df, rel_key = pd.DataFrame(R), pd.DataFrame(K)

    # ------------------------------------------------------------------ claims (abstract)
    s_cl = s_cl.iloc[rng.permutation(len(s_cl))].reset_index(drop=True)
    C, CK = [], []
    for i, r in s_cl.iterrows():
        rec = by_path[r.path]
        key = f"{r.path}|{r.kind}|{r.value}"
        c = claims.loc[key]
        rid = f"C{i + 1:03d}"
        old_id = r.path.strip("/").replace("/", "_") + f"__{'percent' if r.kind == 'percent' else r.kind}__{r.value}"
        flag = "SEEN IN DESIGN" if old_id in prev_cl else ""
        C.append({"ROW_ID": rid, "FLAG": flag, "URL": "https://www.sciencedaily.com" + r.path,
                  "VALUE": c.value if c.decimals else int(c.value),
                  "RELEASE_SENTENCE": release_sentence(rec["release_text"], c.context),
                  "SOURCE_ABSTRACT": rec["abstract"],
                  "C1_study_claim": None, "C2_claim_type": None, "C3_same_quantity_in_abstract": None, "NOTES": None})
        CK.append({"ROW_ID": rid, "key": key, "flag": flag, "stratum": r.stratum, "weight": r.weight,
                   "M_C2": KIND_TO_TYPE[c.kind], "M_C3_typed": "Y" if c.in_abstract else "N",
                   "M_C3_untyped": "Y" if c.in_abstract_untyped else "N"})
    cl_df, cl_key = pd.DataFrame(C), pd.DataFrame(CK)

    # ------------------------------------------------------------------ claims (full text)
    s_ft = s_ft.iloc[rng.permutation(len(s_ft))].reset_index(drop=True)
    F, FK = [], []
    for i, r in s_ft.iterrows():
        rec = by_path[r.path]
        key = f"{r.path}|{r.kind}|{r.value}"
        c = claims.loc[key]
        rid = f"F{i + 1:03d}"
        n, txt = passages(ft_text[r.doi], {"value": c.value, "kind": c.kind, "unit": c.unit if isinstance(c.unit, str) else None})
        F.append({"ROW_ID": rid, "URL": "https://www.sciencedaily.com" + r.path, "ARTICLE_DOI": r.doi,
                  "VALUE": c.value if c.decimals else int(c.value),
                  "RELEASE_SENTENCE": release_sentence(rec["release_text"], c.context),
                  "N_CANDIDATE_PASSAGES": n, "CANDIDATE_PASSAGES_IN_FULL_TEXT": txt,
                  "F1_same_quantity_in_full_text": None, "NOTES": None})
        FK.append({"ROW_ID": rid, "key": key, "stratum": r.stratum, "weight": r.weight,
                   "M_F1_typed": "Y" if bool(c.in_fulltext) else "N",
                   "M_F1_untyped": "Y" if bool(c.in_fulltext_untyped) else "N"})
    ft_df, ft_key = pd.DataFrame(F), pd.DataFrame(FK)

    # ------------------------------------------------------------------ coder workbooks
    rel_in = [c for c in rel_df.columns if c[:1] == "R" and c[1:2].isdigit()] + ["NOTES"]
    cl_in = ["C1_study_claim", "C2_claim_type", "C3_same_quantity_in_abstract", "NOTES"]
    ft_in = ["F1_same_quantity_in_full_text", "NOTES"]
    rel_w = {"ROW_ID": 8, "FLAG": 10, "URL": 18, "HEADLINE": 30, "FIRST_SENTENCE": 40, "WORDS_1_60": 45,
             "RELEASE_FULL_TEXT": 80, "SOURCE_ABSTRACT": 70, "R10_first_mention_wording": 26, "NOTES": 30,
             "R9_first_mention_word": 12}
    for code, name in CODERS:
        wb = Workbook()
        ws = wb.active
        ws.title = "00_START_HERE"
        ws.column_dimensions["A"].width = 120
        start = [
            "VALIDATION OF AUTOMATED CLASSIFIERS: GLIOMA RESEARCH PRESS RELEASES",
            f"Coder workbook: {name} ({code})",
            "",
            "Read Coding_Manual.docx in full before you start. This page is a summary only.",
            "",
            "RULES",
            "1. Code alone. Do not discuss any row with the other coder until both workbooks are complete.",
            "2. Do not look up the source articles or any other material. Judge only from the text in this workbook.",
            "3. Code what the text says, not what you know or believe about the study.",
            "4. Answer every yellow cell. Use the dropdown lists. If a row cannot be decided, choose U and explain in NOTES.",
            "5. Send questions to Aaron Lawson McLean, not to the other coder. Every ruling is sent to both coders at the same time.",
            "",
            "SHEETS, IN THIS ORDER",
            f"01_RELEASES: {len(rel_df)} rows, 12 decisions each (about 5 minutes per row).",
            f"02_CLAIMS: {len(cl_df)} rows, 3 decisions each (about 2 minutes per row).",
            f"03_FULLTEXT: {len(ft_df)} rows, 1 decision each (about 3 minutes per row).",
            "04_DEFINITIONS: all definitions and pre-decided edge cases.",
            "05_LOG: record each sitting (date, start, end, rows coded).",
            "",
            "Grey cells are source text (read only). Yellow cells are yours. Rows marked SEEN IN DESIGN (purple) are coded normally.",
            "Work in sittings of at most 90 minutes. Expected total time: about 25 hours.",
            "When finished, save the file with your initials and the date and send it to aaron.lawsonmclean@med.uni-jena.de.",
        ]
        for ln in start:
            ws.append([ln])
            cell = ws.cell(row=ws.max_row, column=1)
            cell.alignment = Alignment(wrap_text=True)
            if ln.isupper() or ln.startswith("Coder workbook"):
                cell.font = Font(bold=True, size=12 if ln.isupper() else 11)
        w1 = wb.create_sheet("01_RELEASES")
        write_sheet(w1, rel_df, ["ROW_ID", "FLAG", "URL", "HEADLINE", "FIRST_SENTENCE", "WORDS_1_60",
                                 "RELEASE_FULL_TEXT", "SOURCE_ABSTRACT"], rel_in, rel_w,
                    [(YNU, [c for c in rel_in if c not in ("R9_first_mention_word", "R10_first_mention_wording", "NOTES")], "list"),
                     (None, ["R9_first_mention_word"], "whole")], seen_col="FLAG")
        w2 = wb.create_sheet("02_CLAIMS")
        write_sheet(w2, cl_df, ["ROW_ID", "FLAG", "URL", "VALUE", "RELEASE_SENTENCE", "SOURCE_ABSTRACT"], cl_in,
                    {"ROW_ID": 8, "FLAG": 10, "URL": 18, "VALUE": 9, "RELEASE_SENTENCE": 60, "SOURCE_ABSTRACT": 90,
                     "C2_claim_type": 20, "NOTES": 30},
                    [(YNU, ["C1_study_claim", "C3_same_quantity_in_abstract"], "list"),
                     (CLAIM_TYPES, ["C2_claim_type"], "list")], seen_col="FLAG")
        w3 = wb.create_sheet("03_FULLTEXT")
        write_sheet(w3, ft_df, ["ROW_ID", "URL", "ARTICLE_DOI", "VALUE", "RELEASE_SENTENCE", "N_CANDIDATE_PASSAGES",
                                "CANDIDATE_PASSAGES_IN_FULL_TEXT"], ft_in,
                    {"ROW_ID": 8, "URL": 18, "ARTICLE_DOI": 18, "VALUE": 9, "RELEASE_SENTENCE": 50,
                     "N_CANDIDATE_PASSAGES": 10, "CANDIDATE_PASSAGES_IN_FULL_TEXT": 110, "NOTES": 30},
                    [(YNU, ["F1_same_quantity_in_full_text"], "list")])
        w4 = wb.create_sheet("04_DEFINITIONS")
        w4.append(["Code", "Question", "Answer Y when", "Answer N when", "Decided in advance"])
        for j, wdt in enumerate([7, 45, 60, 50, 60], 1):
            w4.column_dimensions[get_column_letter(j)].width = wdt
            w4.cell(row=1, column=j).font = Font(bold=True)
            w4.cell(row=1, column=j).fill = HEAD
        for d in DEFINITIONS:
            w4.append(list(d))
        w4.append([])
        for ln in NAMING:
            w4.append(["", ln])
        for row in w4.iter_rows(min_row=2):
            for cell in row:
                cell.alignment = WRAP
        w4.freeze_panes = "B2"
        w5 = wb.create_sheet("05_LOG")
        w5.append(["Date", "Start time", "End time", "Sheet", "Rows coded (from-to)", "Comments"])
        for j in range(1, 7):
            w5.cell(row=1, column=j).font = Font(bold=True)
            w5.cell(row=1, column=j).fill = HEAD
            w5.column_dimensions[get_column_letter(j)].width = 18 if j < 6 else 60
        wb.save(os.path.join(out, f"Coder_{code}_{name.replace(' ', '_')}.xlsx"))

    # ------------------------------------------------------------------ sealed key
    wb = Workbook()
    ws = wb.active
    ws.title = "00_SEALED"
    for ln in ["MACHINE LABELS AND DESIGN WEIGHTS. DO NOT OPEN UNTIL CONSENSUS CODING IS COMPLETE.",
               "Study lead only. Row order matches the coder and reconciliation workbooks.",
               "M_cohort = Y when M_R2 = N and M_R3 = Y (no detected living-human outcome).",
               "M_C3_typed is the primary (type-matched) rule; M_C3_untyped and M_F1_untyped are the value-only comparison rule."]:
        ws.append([ln])
    ws.column_dimensions["A"].width = 120
    for title, df in [("01_RELEASES_MACHINE", rel_key), ("02_CLAIMS_MACHINE", cl_key), ("03_FULLTEXT_MACHINE", ft_key)]:
        w = wb.create_sheet(title)
        w.append(list(df.columns))
        for _, r in df.iterrows():
            w.append(r.tolist())
        for j in range(1, len(df.columns) + 1):
            w.cell(row=1, column=j).font = Font(bold=True)
            w.column_dimensions[get_column_letter(j)].width = 16
    wb.save(os.path.join(out, "KEY_machine_labels_SEALED.xlsx"))

    # ------------------------------------------------------------------ reconciliation and scoring
    build_reconciliation(out, rel_key, cl_key, ft_key)
    print(f"releases {len(rel_df)}, claims {len(cl_df)}, full text {len(ft_df)} -> {out}")


def build_reconciliation(out, rel_key, cl_key, ft_key):
    wb = Workbook()
    ws = wb.active
    ws.title = "00_HOW_TO_USE"
    ws.column_dimensions["A"].width = 120
    for ln in [
        "RECONCILIATION AND SCORING (study lead)",
        "1. Paste each coder's answers, unchanged and in the same row order, into the SS_ and SP_ columns of sheets 01 to 03.",
        "2. Column DISAGREE counts the decisions on which the two coders differ. Pre-reconciliation agreement and kappa are computed from the SS_ and SP_ columns and are reported as inter-coder reliability.",
        "3. The coders meet once and discuss only rows with DISAGREE > 0. Enter the agreed answers in the CON_ columns. Where both coders agreed, copy their shared answer. The study lead adjudicates any residual disagreement and records it in ADJUDICATED.",
        "4. Only then open KEY_machine_labels_SEALED.xlsx and paste the M_ columns (same row order).",
        "5. Sheet 04_RESULTS updates automatically. Performance is computed on design-weighted counts (WEIGHT column), excluding rows answered U and rows flagged SEEN IN DESIGN. Unweighted values are shown for contrast only.",
        "6. Log every coder query and ruling in 05_RULINGS before answering, and send each ruling to both coders at the same time.",
        "The command-line equivalent, with stratified bootstrap intervals, is src/validation/validation_score.py in the code archive.",
    ]:
        ws.append([ln])
        ws.cell(row=ws.max_row, column=1).alignment = Alignment(wrap_text=True)
    ws.cell(row=1, column=1).font = Font(bold=True, size=12)

    specs = {
        "01_RELEASES": (rel_key, ["R1", "R2", "R3", "R4", "R5", "R6", "R7", "R8", "R11", "R12"],
                        ["M_R1", "M_R2", "M_R3", "M_R4", "M_R5", "M_R6", "M_R7", "M_R8", "M_R11", "M_R12"], ["R9"]),
        "02_CLAIMS": (cl_key, ["C1", "C2", "C3"], ["M_C2", "M_C3_typed", "M_C3_untyped"], []),
        "03_FULLTEXT": (ft_key, ["F1"], ["M_F1_typed", "M_F1_untyped"], []),
    }
    nrows = {}
    for title, (key, dec, mcols, extra) in specs.items():
        w = wb.create_sheet(title)
        flag = key["flag"] if "flag" in key else [""] * len(key)
        head = ["ROW_ID", "FLAG", "STRATUM", "WEIGHT"] + [f"SS_{d}" for d in dec + extra] + [f"SP_{d}" for d in dec + extra] \
            + ["DISAGREE"] + [f"CON_{d}" for d in dec + extra] + ["ADJUDICATED"] + mcols
        w.append(head)
        nd = len(dec)
        ss0 = 5
        sp0 = ss0 + len(dec + extra)
        for i, (_, r) in enumerate(key.iterrows(), start=2):
            row = [r.ROW_ID, flag.iloc[i - 2] if hasattr(flag, "iloc") else "", r.stratum, r.weight]
            row += [None] * (2 * len(dec + extra))
            ss = f"{get_column_letter(ss0)}{i}:{get_column_letter(ss0 + nd - 1)}{i}"
            sp = f"{get_column_letter(sp0)}{i}:{get_column_letter(sp0 + nd - 1)}{i}"
            row += [f'=IF(COUNTA({ss})+COUNTA({sp})=0,"",SUMPRODUCT(--({ss}<>{sp})))']
            row += [None] * len(dec + extra) + [None] + [None] * len(mcols)
            w.append(row)
        for j, h in enumerate(head, 1):
            c = w.cell(row=1, column=j)
            c.font = Font(bold=True)
            c.fill = HEAD
            w.column_dimensions[get_column_letter(j)].width = 11 if j > 4 else 14
            if h.startswith("CON_"):
                for i in range(2, len(key) + 2):
                    w.cell(row=i, column=j).fill = YELLOW
        w.freeze_panes = "E2"
        nrows[title] = len(key) + 1

    # results sheet: weighted confusion matrices with live formulas
    R = wb.create_sheet("04_RESULTS")
    hdr = ["Decision", "Machine column", "n scored", "SS–SP agreement %", "SS–SP kappa", "Weighted reference prevalence %",
           "TPw", "FPw", "FNw", "TNw", "Sensitivity", "Specificity", "PPV", "NPV", "Unweighted sensitivity (contrast only)"]
    R.append(hdr)
    for j, h in enumerate(hdr, 1):
        R.cell(row=1, column=j).font = Font(bold=True)
        R.cell(row=1, column=j).fill = HEAD
        R.column_dimensions[get_column_letter(j)].width = 16
    R.column_dimensions["A"].width = 46
    rows = [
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
    sheets = {t: wb[t] for t in specs}

    def col_of(sheet, name):
        for j, c in enumerate(sheets[sheet][1], 1):
            if c.value == name:
                return get_column_letter(j)
        raise KeyError(name)

    for k, (sh, d, m, label) in enumerate(rows, start=2):
        n = nrows[sh]
        rng_ = lambda col: f"'{sh}'!${col}$2:${col}${n}"  # noqa: E731
        con, mm, ss, sp, wt, fl = (rng_(col_of(sh, f"CON_{d}")), rng_(col_of(sh, m)), rng_(col_of(sh, f"SS_{d}")),
                                   rng_(col_of(sh, f"SP_{d}")), rng_("D"), rng_("B"))
        ok = f'({con}<>"U")*({con}<>"")*({mm}<>"")*({fl}<>"SEEN IN DESIGN")'
        okc = f'({ss}<>"U")*({ss}<>"")*({sp}<>"U")*({sp}<>"")'
        po = f"SUMPRODUCT({okc}*({ss}={sp}))/SUMPRODUCT({okc})"
        pe = (f"(SUMPRODUCT({okc}*({ss}=\"Y\"))*SUMPRODUCT({okc}*({sp}=\"Y\"))+SUMPRODUCT({okc}*({ss}=\"N\"))*SUMPRODUCT({okc}*({sp}=\"N\")))"
              f"/SUMPRODUCT({okc})^2")
        R.append([label, m, f"=SUMPRODUCT({ok})",
                  f'=IFERROR(100*{po},"")', f'=IFERROR(({po}-{pe})/(1-{pe}),"")',
                  f'=IFERROR(100*(G{k}+I{k})/(G{k}+H{k}+I{k}+J{k}),"")',
                  f'=SUMPRODUCT({ok}*({con}="Y")*({mm}="Y")*{wt})',
                  f'=SUMPRODUCT({ok}*({con}="N")*({mm}="Y")*{wt})',
                  f'=SUMPRODUCT({ok}*({con}="Y")*({mm}="N")*{wt})',
                  f'=SUMPRODUCT({ok}*({con}="N")*({mm}="N")*{wt})',
                  f'=IFERROR(G{k}/(G{k}+I{k}),"")', f'=IFERROR(J{k}/(J{k}+H{k}),"")',
                  f'=IFERROR(G{k}/(G{k}+H{k}),"")', f'=IFERROR(J{k}/(J{k}+I{k}),"")',
                  f'=IFERROR(SUMPRODUCT({ok}*({con}="Y")*({mm}="Y"))/SUMPRODUCT({ok}*({con}="Y")),"")'])
    R.append([])
    R.append(["Weighted counts use WEIGHT = N_h / n_h. Rows answered U, rows with an empty consensus or machine cell, and rows flagged SEEN IN DESIGN are excluded. Intervals: run validation_score.py."])
    for row in R.iter_rows(min_row=2, max_row=len(rows) + 1, min_col=4, max_col=15):
        for c in row:
            c.number_format = "0.000"

    L = wb.create_sheet("05_RULINGS")
    L.append(["No.", "Date", "Raised by", "Sheet", "Row ID", "Question as asked", "Ruling", "Applies to",
              "Sent to both coders (date)", "Changes a definition?"])
    for j in range(1, 11):
        L.cell(row=1, column=j).font = Font(bold=True)
        L.cell(row=1, column=j).fill = HEAD
        L.column_dimensions[get_column_letter(j)].width = 14 if j not in (6, 7) else 50
    wb.save(os.path.join(out, "Reconciliation_and_Scoring.xlsx"))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", default="data/raw")
    ap.add_argument("--derived", default="data/derived")
    ap.add_argument("--validation", default="data/validation")
    ap.add_argument("--out", default="validation_package")
    build(ap.parse_args())
