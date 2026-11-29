"""Build the self-contained coder workbooks, the sealed key and the reconciliation workbook.

Usage:
  python build_workbooks.py --raw data/raw --derived data/derived --validation data/validation --out validation_package

Each coder receives two workbooks. Part 1 (calibration) contains the manual, definitions,
worked examples and the calibration rows for every task. Part 2 (main coding) contains the
manual, a sheet for the rulings agreed at the calibration meeting, all held-out rows, and the
full texts needed for the full-text decisions. Nothing else is needed to code. Rows are shuffled
with a fixed seed so that strata cannot be inferred from position; both coders receive the same
rows in the same order, except that the second coder receives only the first 20 extraction-audit
releases. Coders see only source text; automated labels are written only to the sealed key.
"""
import argparse
import json
import os
import re
import sys

import numpy as np
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))
import textmeasures as tm  # noqa: E402
from coders import CODERS, CODES, LEAD, LEAD_EMAIL  # noqa: E402

SEED = 20261126
MANUAL_VERSION_CAL = "4.0 (calibration), 29 November 2026"
MANUAL_VERSION_MAIN = ("4.1 (frozen after the calibration meeting), 29 November 2026. Rulings in sheet "
                       "04_CALIBRATION_RULINGS take precedence over this manual where they differ.")
GREY = PatternFill("solid", fgColor="EEF0F3")
YELLOW = PatternFill("solid", fgColor="FFF5CC")
SEEN = PatternFill("solid", fgColor="E3D7EE")
HEAD = PatternFill("solid", fgColor="D8DEE9")
CAL = PatternFill("solid", fgColor="E5F0E5")
THIN = Border(bottom=Side(style="thin", color="4C566A"))
WRAP = Alignment(wrap_text=True, vertical="top")

YNU = '"Y,N,U"'
YNNAU = '"Y,N,NA,U"'
EVIDENCE = '"LH_only,LH_mixed,HT_no_patient_outcome,AC_lab,OTHER,U"'
CLAIM_TYPES = ('"count,percentage,ratio,fold_change,survival_duration,follow_up_duration,'
               'treatment_duration,other_duration,not_a_claim,U"')
SUPPORT = '"direct_match,transparent_derivation,same_number_different_result,no_support_found,cannot_assess"'
MISMATCH = '"outcome,group_or_system,comparator,direction_or_timepoint,other,NA"'
KIND_TO_TYPE = {"count": "count", "percent": "percentage", "ratio": "ratio", "fold": "fold_change",
                "survival": "survival_duration", "follow_up": "follow_up_duration",
                "treatment": "treatment_duration", "other_duration": "other_duration"}

REL_DEC = ["R1_glioma", "R2_abstract_evidence", "R3_model_headline", "R4_model_first_sentence",
           "R5_model_first60", "R6_first60_model_linked_to_finding", "R7_model_anywhere",
           "R8_stage_wording_first60", "R9_first_mention_word", "R10_first_mention_wording",
           "R11_further_work_stated", "R12_limitation_stated"]
CL_DEC = ["C1_study_claim", "C2_claim_type", "C3_abstract_support", "C4_mismatch_reason", "C5_abstract_location"]
FT_DEC = ["F1_fulltext_support", "F2_mismatch_reason", "F3_fulltext_location"]
EX_DEC = ["E1_n_study_claims", "E2_entries_complete"]
MANUAL_MD = os.path.join(os.path.dirname(__file__), "..", "..", "docs", "Coding_Manual.md")

# ----------------------------------------------------------------------------- text helpers


def sentences(text):
    return [s for s in re.split(r"(?<=[.!?])\s+", text or "") if s.strip()]


def release_context(release_text, context):
    """The release sentence carrying the claim, and that sentence with its neighbours."""
    core = re.sub(r"\s+", " ", context).strip()
    probe = core[10:-10] if len(core) > 30 else core
    ss = sentences(release_text)
    for i, s in enumerate(ss):
        if probe in re.sub(r"\s+", " ", s):
            return s.strip(), " ".join(x.strip() for x in ss[max(0, i - 1): i + 2])
    j = release_text.find(probe)
    snip = release_text[max(0, j - 300): j + 400].strip() if j >= 0 else core
    return core, snip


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
    as a decimal (40% and 0.40); for durations also the value converted to another time unit
    when that unit is written after it. Passages where the number carries the same type
    marker as the claim (a percent sign, a time unit, a count noun) are listed first.
    """
    v = float(claim["value"])
    unit, kind = claim.get("unit"), claim.get("kind")
    out = []
    for m in re.finditer(r"\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?", fulltext):
        s = float(m.group(0).replace(",", ""))
        if s == 0:
            continue
        after = fulltext[m.end(): m.end() + 40]

        def close(c):
            return abs(s - c) <= max(0.02 * abs(c), 0.05) or abs(round(s) - c) < 1e-9 or abs(round(s, 1) - c) < 1e-9

        base = {v} | ({v / 100} if (kind == "percent" and "." in m.group(0)) else set())
        hit, typed = any(close(c) for c in base), False
        if unit:
            um = UNIT_RE.match(after)
            if um and close(v * UNIT_M[unit] / UNIT_M[_unit_key(um.group(1))]):
                hit, typed = True, True
        elif kind in TYPE_AFTER and close(v):
            typed = bool(TYPE_AFTER[kind].match(after))
        if hit:
            a, b = max(0, m.start() - width), min(len(fulltext), m.end() + width)
            out.append((0 if typed else 1, len(out), ("…" if a else "") + fulltext[a:m.start()] + "【" + m.group(0)
                        + "】" + fulltext[m.end():b] + ("…" if b < len(fulltext) else "")))
    n = len(out)
    if n == 0:
        return 0, "(no number compatible with this value occurs in the retrieved full text; search the full-text file for derivations)"
    shown = sorted(out)[:max_n]
    txt = "\n\n".join(f"[{i + 1}] {p}" for i, (_, _, p) in enumerate(shown))
    if n > max_n:
        txt += (f"\n\n({n - max_n} further occurrences not shown; passages where the number carries the same unit "
                f"or sign as the claim are listed first; search the full-text file for the rest)")
    return n, txt


def yn(x):
    return "Y" if bool(x) else "N"


# ----------------------------------------------------------------------------- workbook helpers

def write_sheet(ws, df, source_cols, input_cols, widths, validations, flag_col=None, fill=GREY, height=150):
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
        seen = flag_col and ws.cell(row=i, column=cols.index(flag_col) + 1).value == "SEEN IN DESIGN"
        for j, c in enumerate(cols, 1):
            cell = ws.cell(row=i, column=j)
            cell.alignment = WRAP
            if c in input_cols:
                cell.fill = YELLOW
            elif c in source_cols:
                cell.fill = SEEN if seen else fill
        ws.row_dimensions[i].height = height
    ws.freeze_panes = ws.cell(row=2, column=2)
    for formula, colnames, kind in validations:
        if kind == "list":
            dv = DataValidation(type="list", formula1=formula, allow_blank=True, showErrorMessage=True,
                                errorTitle="Invalid entry", error="Choose a value from the dropdown list.")
        elif kind == "whole0":
            dv = DataValidation(type="whole", operator="between", formula1="0", formula2="20000", allow_blank=True,
                                showErrorMessage=True, errorTitle="Invalid entry", error="Enter a whole number.")
        ws.add_data_validation(dv)
        for c in colnames:
            L = get_column_letter(cols.index(c) + 1)
            dv.add(f"{L}2:{L}{max(n, 2)}")
    ws.auto_filter.ref = f"A1:{get_column_letter(len(cols))}{max(n, 1)}"


DEFINITIONS = [
    ("R1", "Is the release about glioma or another glial tumor?",
     "Glioma, glioblastoma, astrocytoma, oligodendroglioma, diffuse midline glioma, DIPG, ependymoma or pediatric high-grade glioma is a principal subject.",
     "Meningioma, metastases, lymphoma, medulloblastoma, pituitary tumors; a glial tumor only mentioned in passing; 'brain cancer' with no type named.",
     "Methods or imaging work applied to gliomas: Y."),
    ("R2", "What evidence does the SOURCE ABSTRACT report? (one category)",
     "LH_only: outcomes measured in living people only. LH_mixed: outcomes in living people plus animal, cell or tissue work. "
     "HT_no_patient_outcome: human tissue or molecular data with no outcome measured in people. AC_lab: animal and/or cell work "
     "(with or without human tissue), no outcome in people. OTHER: computational only, methods, or none of these.",
     "U: the abstract does not allow a decision.",
     "An outcome in people = something measured in identified living people (response, survival, symptoms, imaging, blood values). "
     "Patient-derived xenograft: AC_lab. TCGA or tumor-bank data analyzed only molecularly: HT_no_patient_outcome. TCGA or registry data "
     "analyzed against patient survival: LH_only (or LH_mixed if lab work is added). Mouse experiments plus a patient cohort: LH_mixed. "
     "Tissue removed at surgery and analyzed in the laboratory without patient outcomes: HT_no_patient_outcome."),
    ("R3", "Is the experimental system named in the HEADLINE?", "See 'Naming the experimental system' below.", "Not named.", "HEADLINE column only."),
    ("R4", "Is it named in the FIRST SENTENCE of the body?", "As R3, FIRST_SENTENCE column.", "", "The headline is not part of the body."),
    ("R5", "Is it named within the FIRST 60 WORDS of the body? (primary)", "As R3, WORDS_1_60 column.", "",
     "The 60 words start with the first word of the release body; the headline and any aggregator summary are excluded. A term only in the headline: N."),
    ("R6", "Within the first 60 words, is the named system explicitly linked to the featured finding?",
     "The text states or makes unmistakable that the featured result was obtained in that system ('in mice, the drug shrank tumors').",
     "N: the system is mentioned but not as the source of the featured finding (eg in background, or a different experiment). NA: R5 = N.",
     "When the featured finding has several sources, Y if the opening links any one of them to the finding."),
    ("R7", "Is it named ANYWHERE in the release body?", "As R3, RELEASE_FULL_TEXT column.", "", ""),
    ("R8", "Do the FIRST 60 WORDS contain generic stage wording?",
     "'preclinical', 'in the lab(oratory)', 'laboratory study/model/research', 'early-stage research', 'proof of concept', 'animal model(s)', "
     "'animals', 'not yet tested in humans', 'before it can be used in patients'.", "None of these.",
     "Answer regardless of R5."),
    ("R9", "Word number of the first mention naming the system", "If R7 = Y: position in the body, first word = 1, nearest 10.", "If R7 = N: 0.", ""),
    ("R10", "Exact wording of that first mention", "Type the phrase as written.", "Blank if R7 = N.", ""),
    ("R11", "Does the release state that further work is needed before clinical use?",
     "Further studies/trials/testing/validation needed; must happen before use in patients; not yet tested in people; a trial is under way.",
     "None.", "Aspiration only, or institutional boilerplate: N."),
    ("R12", "Does the release state any limitation or caveat?",
     "Small sample, preliminary, stated limitation, caution, 'does not prove', 'not yet clear whether'.", "None.", "R11 statements alone: N."),
    ("C1", "Is this number a study claim?", "A result, quantity or characteristic of the study described.",
     "Background or context: incidence, general survival, numbers diagnosed, funding, dates, ages as context.", ""),
    ("C2", "Claim type", "Choose from the list. Survival = how long people or animals lived; follow-up = how long observed.",
     "not_a_claim if C1 = N.", ""),
    ("C3", "What support does the SOURCE ABSTRACT give for the release's statement?",
     "direct_match: same value for the same outcome, group or system, comparator and direction or time point. "
     "transparent_derivation: obtainable by simple arithmetic or unit conversion from abstract values (eg 0.40 as 40%, 24 months as 2 years, 18 of 45 as 40%).",
     "same_number_different_result: the value appears but describes something else. no_support_found: not found. "
     "cannot_assess: the release statement is too vague to check.",
     "Check outcome, group/system, comparator, direction and time point before choosing direct_match."),
    ("C4", "If same_number_different_result: what differs?", "outcome, group_or_system, comparator, direction_or_timepoint, other (first that applies).",
     "NA for every other C3 answer.", ""),
    ("C5", "Where in the abstract?", "Quote the supporting phrase (a few words).", "Blank if no support.", ""),
    ("F1", "What support does the FULL TEXT give? (same categories as C3)",
     "Use the candidate passages first; then search the full-text documents sheet (filter ROW_ID) for derivations, tables or figure legends.",
     "As C3.", "Numbers in references, affiliations, dates or methods details are not support."),
    ("F2", "If same_number_different_result: what differs?", "As C4.", "NA otherwise.", ""),
    ("F3", "Where in the full text?", "Passage number [n] or block number, or section, table or figure, with a few words quoted.", "Blank if none.", ""),
    ("E1", "Number of study-specific numerical claims in the whole release",
     "Count every number that reports a result, quantity or characteristic of this study, as defined for C1.", "0 if none.",
     "List each one as a row in the extraction entries sheet before entering the count."),
    ("E2", "Entries complete for this release?", "Y once every claim has been entered in the extraction entries sheet.", "", ""),
]

NAMING = [
    "NAMING THE EXPERIMENTAL SYSTEM (R3 to R7, R9, R10)",
    "Counts: a species (mice, mouse, rats, rodents, zebrafish, pigs, dogs, monkeys); a preparation (cell line, cultured cells, cell culture, "
    "in vitro, tissue culture, organoid, spheroid); a model type (xenograft, orthotopic, patient-derived xenograft, PDX); human material used "
    "ex vivo (donated tumor tissue, resected tissue analyzed in the laboratory); plain-language equivalents ('grown in a dish', 'in mouse brains').",
    "Does not count: 'preclinical'; 'laboratory research', 'in the lab', 'early-stage research', 'proof of concept'; 'not tested in humans'; "
    "'animal models' or 'animal studies' with no species (these are stage wording, R8); the bare word 'cells' or 'glioma cells' without a preparation.",
    "A term inside a quotation from an investigator counts.",
]

WORKED = [
    ("Patient-derived xenograft", "Abstract: tumors from 12 patients grown in mice; response measured in mice.", "R2 = AC_lab. A release saying 'in mice carrying human tumors' names the system (R5 = Y if in the first 60 words)."),
    ("TCGA, molecular only", "Abstract: expression clusters derived from TCGA glioblastoma data; no survival analysis.", "R2 = HT_no_patient_outcome."),
    ("TCGA linked to survival", "Abstract: a gene signature in TCGA predicts overall survival of patients.", "R2 = LH_only (survival is an outcome measured in people). Add lab work: LH_mixed."),
    ("Mixed mouse and human", "Abstract: drug extends survival in mice; retrospective cohort of 80 patients shows association.", "R2 = LH_mixed (not in the analysis cohort)."),
    ("Passing mention", "Release, first 60 words: 'Unlike earlier studies in mice, this trial treated 30 patients...'", "R5 = Y (mice named) but R6 = N (mice are not the source of the featured finding)."),
    ("Linked mention", "Release, first 60 words: 'In mice, the compound shrank glioblastomas by half.'", "R5 = Y, R6 = Y."),
    ("Same number, different result", "Release: 'survival improved by 30%'; abstract: '30 patients were enrolled'.", "C3 = same_number_different_result, C4 = outcome."),
    ("Transparent derivation", "Release: 'two years'; abstract: '24 months'.", "C3 = transparent_derivation."),
    ("Extraction: repeated value", "Release: '40% of mice survived ... 40% of tumors shrank'.", "Two entry rows, one per result."),
    ("Extraction: ratio", "Release: '18 of 45 patients responded'.", "One entry row, VALUE_AS_WRITTEN = 18 of 45, CLAIM_TYPE = ratio."),
]


# ----------------------------------------------------------------------------- sheets shared by all workbooks


def header_row(ws, cols, widths):
    ws.append(cols)
    for j, (c, w) in enumerate(zip(cols, widths), 1):
        ws.cell(row=1, column=j).font = Font(bold=True)
        ws.cell(row=1, column=j).fill = HEAD
        ws.cell(row=1, column=j).alignment = Alignment(wrap_text=True, vertical="center")
        ws.column_dimensions[get_column_letter(j)].width = w


def manual_sheet(wb, version):
    """The coding manual, one paragraph per row in a single wide column; table rows are joined with ' | '."""
    ws = wb.create_sheet("01_MANUAL")
    md = open(MANUAL_MD, encoding="utf-8").read().replace("{{VERSION}}", version)
    ws.column_dimensions["A"].width = 150
    first_table_row = True
    for line in md.split("\n"):
        if re.match(r"^\|[-\s|]+\|$", line):
            continue
        if line.startswith("|"):
            cells = [re.sub(r"[`*]", "", c.strip()) for c in line.strip("|").split("|")]
            ws.append(["    " + "  |  ".join(cells)])
            c = ws.cell(row=ws.max_row, column=1)
            c.alignment = WRAP
            c.border = THIN
            if first_table_row:
                c.font = Font(bold=True)
                c.fill = GREY
            first_table_row = False
            continue
        first_table_row = True
        level = len(line) - len(line.lstrip("#")) if line.startswith("#") else 0
        text = re.sub(r"\*\*([^*]+)\*\*", r"\1", line).replace("`", "").lstrip("# ").rstrip()
        if text.startswith("- "):
            text = "    • " + text[2:]
        ws.append([text])
        c = ws.cell(row=ws.max_row, column=1)
        c.alignment = WRAP
        if level:
            c.font = Font(bold=True, size={1: 14, 2: 12, 3: 11}.get(level, 11))
            if level <= 2:
                c.fill = HEAD
        elif re.match(r"^\*\*[^*]+:\*\*", line) or re.match(r"^\*\*[^*]+\*\*\s*$", line):
            c.font = Font(bold=True)
    ws.sheet_view.showGridLines = False
    return ws


def definitions_sheets(wb):
    wd = wb.create_sheet("02_DEFINITIONS")
    header_row(wd, ["Code", "Question", "Answer when", "Other answers", "Decided in advance"], [7, 42, 70, 55, 70])
    for d in DEFINITIONS:
        wd.append(list(d))
    wd.append([])
    for ln in NAMING:
        wd.append(["", ln])
    for row in wd.iter_rows(min_row=2):
        for cell in row:
            cell.alignment = WRAP
    wd.freeze_panes = "B2"
    ww = wb.create_sheet("03_WORKED_EXAMPLES")
    header_row(ww, ["Case", "Text", "Coding"], [28, 80, 80])
    for w_ in WORKED:
        ww.append(list(w_))
    for row in ww.iter_rows(min_row=2):
        for cell in row:
            cell.alignment = WRAP


def fulltext_documents_sheet(wb, title, files, block_chars=1500):
    """Full texts split into numbered blocks at sentence boundaries; one row per block."""
    ws = wb.create_sheet(title)
    header_row(ws, ["ROW_ID", "BLOCK", "TEXT"], [9, 8, 160])
    for rid, text in files.items():
        sents = re.split(r"(?<=[.!?])\s+", re.sub(r"\s+", " ", text).strip())
        blocks, cur = [], ""
        for s in sents:
            while len(s) > block_chars:  # very long unbroken runs (tables) are cut
                if cur:
                    blocks.append(cur)
                    cur = ""
                blocks.append(s[:block_chars])
                s = s[block_chars:]
            if len(cur) + len(s) + 1 > block_chars and cur:
                blocks.append(cur)
                cur = s
            else:
                cur = (cur + " " + s).strip()
        if cur:
            blocks.append(cur)
        for b, txt in enumerate(blocks, 1):
            ws.append([rid, b, txt])
            ws.cell(row=ws.max_row, column=3).alignment = WRAP
            ws.cell(row=ws.max_row, column=1).fill = GREY
    ws.freeze_panes = "C2"
    ws.auto_filter.ref = f"A1:C{ws.max_row}"
    return ws


def entries_sheet(wb, title, ids):
    we = wb.create_sheet(title)
    cols = ["ROW_ID", "VALUE_AS_WRITTEN", "CLAIM_TYPE", "WHAT_IT_DESCRIBES", "QUOTE_FROM_RELEASE"]
    header_row(we, cols, [10, 16, 22, 50, 70])
    dv1 = DataValidation(type="list", formula1='"' + ",".join(ids) + '"', allow_blank=True, showErrorMessage=True)
    dv2 = DataValidation(type="list", formula1=CLAIM_TYPES.replace(",not_a_claim", ""), allow_blank=True, showErrorMessage=True)
    we.add_data_validation(dv1)
    we.add_data_validation(dv2)
    n = 60 if len(ids) <= 3 else 600
    dv1.add(f"A2:A{n}")
    dv2.add(f"C2:C{n}")
    for i in range(2, n + 1):
        for j in range(1, 6):
            we.cell(row=i, column=j).fill = YELLOW
            we.cell(row=i, column=j).alignment = WRAP
    we.freeze_panes = "A2"


def log_sheet(wb, title):
    wl = wb.create_sheet(title)
    header_row(wl, ["Date", "Start time", "End time", "Sheet", "Rows coded (from-to)", "Comments"], [14, 12, 12, 26, 20, 60])


def rulings_sheet(wb):
    ws = wb.create_sheet("04_CALIBRATION_RULINGS")
    ws.append(["RULINGS AGREED AT THE CALIBRATION MEETING (entered by the study lead before this workbook is sent)"])
    ws.cell(row=1, column=1).font = Font(bold=True, size=12)
    ws.append(["Read these before starting. They take precedence over the manual where they differ. Later rulings are sent by email to both coders at the same time; add them below with their date."])
    ws.append([])
    ws.append(["No.", "Date", "Decision", "Ruling", "Calibration row that prompted it"])
    for j, w in enumerate([6, 12, 12, 100, 30], 1):
        ws.column_dimensions[get_column_letter(j)].width = w
        ws.cell(row=4, column=j).font = Font(bold=True)
        ws.cell(row=4, column=j).fill = HEAD
    for i in range(5, 41):
        ws.cell(row=i, column=1).value = i - 4
        for j in range(2, 6):
            ws.cell(row=i, column=j).alignment = WRAP
    ws.freeze_panes = "A5"


def start_sheet(wb, lines):
    ws = wb.active
    ws.title = "00_START_HERE"
    ws.column_dimensions["A"].width = 130
    for ln in lines:
        ws.append([ln])
        c = ws.cell(row=ws.max_row, column=1)
        c.alignment = Alignment(wrap_text=True, vertical="top")
        if ln.isupper():
            c.font = Font(bold=True, size=12)
        elif ln.startswith(("Workbook", "PART")):
            c.font = Font(bold=True, size=13)
    ws.sheet_view.showGridLines = False

# ----------------------------------------------------------------------------- build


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
    claims["key"] = claims.path + "|" + claims.kind + "|" + claims.value.astype(str)
    ckey = claims.drop_duplicates("key").set_index("key")
    s_rel = pd.read_csv(os.path.join(val, "validation_sample_release.csv"))
    s_cl = pd.read_csv(os.path.join(val, "validation_sample_claim.csv"))
    s_ft = pd.read_csv(os.path.join(val, "validation_sample_fulltext.csv"))
    s_ex = pd.read_csv(os.path.join(val, "validation_sample_extraction.csv"))
    cal_r = pd.read_csv(os.path.join(val, "calibration_releases.csv"))
    cal_c = pd.read_csv(os.path.join(val, "calibration_claims.csv"))
    prev = json.load(open(os.path.join(val, "previously_seen.json")))
    prev_rel = {p.replace("releases_", "/releases/", 1).replace("_", "/", 2) for p in prev["release_ids"]}
    rng = np.random.default_rng(SEED)

    def release_row(rid, path, flag=""):
        rec = by_path[path]
        body = rec["release_text"]
        row = {"ROW_ID": rid, "FLAG": flag, "URL": "https://www.sciencedaily.com" + path,
               "HEADLINE": rec.get("title", ""), "FIRST_SENTENCE": (sentences(body) or [""])[0],
               "WORDS_1_60": " ".join(body.split()[:60]), "RELEASE_FULL_TEXT": body, "SOURCE_ABSTRACT": rec["abstract"]}
        row.update({d: None for d in REL_DEC})
        row["NOTES"] = None
        return row

    def release_key(rid, path, flag, stratum, weight):
        f = feat.loc[path]
        return {"ROW_ID": rid, "path": path, "flag": flag, "stratum": stratum, "weight": weight,
                "M_R1": "Y", "M_LH": yn(f.living_human), "M_COHORT": yn(f.no_lh), "M_R3": yn(f.spec_headline),
                "M_R4": yn(f.spec_sent1), "M_R5": yn(f.spec_w60), "M_R7": yn(f.spec_any), "M_R8": yn(f.gen_w60),
                "M_R9": (int(f.spec_first_word) + 1) if not pd.isna(f.spec_first_word) else 0,
                "M_R11": yn(f.remaining_steps), "M_R12": yn(f.caveat)}

    def claim_row(rid, r, layer, flag=""):
        rec = by_path[r.path]
        c = ckey.loc[f"{r.path}|{r.kind}|{r.value}"]
        sent, ctx = release_context(rec["release_text"], c.context)
        row = {"ROW_ID": rid}
        if layer == "abstract":
            row.update({"FLAG": flag, "URL": "https://www.sciencedaily.com" + r.path,
                        "VALUE": c.value if c.decimals else int(c.value), "RELEASE_SENTENCE": sent,
                        "RELEASE_CONTEXT": ctx, "SOURCE_ABSTRACT": rec["abstract"]})
            row.update({d: None for d in CL_DEC})
        else:
            n, txt = passages(ft_text[r.doi], {"value": c.value, "kind": c.kind,
                                               "unit": c.unit if isinstance(c.unit, str) else None})
            row.update({"URL": "https://www.sciencedaily.com" + r.path, "ARTICLE_DOI": r.doi,
                        "FULLTEXT_LOCATION": f"documents sheet, ROW_ID {rid}", "VALUE": c.value if c.decimals else int(c.value),
                        "RELEASE_SENTENCE": sent, "RELEASE_CONTEXT": ctx, "N_CANDIDATE_PASSAGES": n,
                        "CANDIDATE_PASSAGES": txt})
            row.update({d: None for d in FT_DEC})
        row["NOTES"] = None
        return row, c

    def extraction_row(rid, path, coded_by):
        rec = by_path[path]
        return {"ROW_ID": rid, "CODED_BY": coded_by, "URL": "https://www.sciencedaily.com" + path,
                "HEADLINE": rec.get("title", ""), "RELEASE_FULL_TEXT": rec["release_text"],
                "E1_n_study_claims": None, "E2_entries_complete": None, "NOTES": None}

    # ---------------- calibration (outside all held-out samples)
    cal_r = cal_r.iloc[rng.permutation(len(cal_r))].reset_index(drop=True)
    cal_rel_rows = [release_row(f"K{i + 1:02d}", p) for i, p in enumerate(cal_r.path)]
    cal_c = cal_c.iloc[rng.permutation(len(cal_c))].reset_index(drop=True)
    cal_cl_rows, cal_ft_rows, cal_files = [], [], {}
    for i, r in cal_c.iterrows():
        cal_cl_rows.append(claim_row(f"L{i + 1:02d}", r, "abstract")[0])
        rid = f"M{i + 1:02d}"
        cal_ft_rows.append(claim_row(rid, r, "fulltext")[0])
        cal_files[rid] = ft_text[r.doi]
    # extraction practice: the first two calibration releases with at least one extracted expression
    cal_ex_paths = [p for p in cal_r.path if (claims.path == p).any()][:2]
    cal_ex_rows = [extraction_row(f"X{i + 1:02d}", p, "both coders") for i, p in enumerate(cal_ex_paths)]

    # ---------------- held-out releases
    s_rel = s_rel.iloc[rng.permutation(len(s_rel))].reset_index(drop=True)
    R, RK = [], []
    for i, r in s_rel.iterrows():
        rid = f"R{i + 1:03d}"
        flag = "SEEN IN DESIGN" if r.path in prev_rel else ""
        R.append(release_row(rid, r.path, flag))
        RK.append(release_key(rid, r.path, flag, r.stratum, r.weight))
    rel_df, rel_key = pd.DataFrame(R), pd.DataFrame(RK)

    # ---------------- held-out numbers, abstract layer
    s_cl = s_cl.iloc[rng.permutation(len(s_cl))].reset_index(drop=True)
    C, CK = [], []
    for i, r in s_cl.iterrows():
        rid = f"C{i + 1:03d}"
        row, c = claim_row(rid, r, "abstract")
        C.append(row)
        CK.append({"ROW_ID": rid, "key": f"{r.path}|{r.kind}|{r.value}", "flag": "", "stratum": r.stratum, "weight": r.weight,
                   "M_C2": KIND_TO_TYPE[c.kind], "M_C3_typed": yn(c.in_abstract), "M_C3_untyped": yn(c.in_abstract_untyped)})
    cl_df, cl_key = pd.DataFrame(C), pd.DataFrame(CK)

    # ---------------- held-out numbers, full-text layer
    s_ft = s_ft.iloc[rng.permutation(len(s_ft))].reset_index(drop=True)
    F, FK, files = [], [], {}
    for i, r in s_ft.iterrows():
        rid = f"F{i + 1:03d}"
        row, c = claim_row(rid, r, "fulltext")
        F.append(row)
        files[rid] = ft_text[r.doi]
        FK.append({"ROW_ID": rid, "key": f"{r.path}|{r.kind}|{r.value}", "flag": "", "stratum": r.stratum, "weight": r.weight,
                   "M_F1_typed": yn(bool(c.in_fulltext)), "M_F1_untyped": yn(bool(c.in_fulltext_untyped))})
    ft_df, ft_key = pd.DataFrame(F), pd.DataFrame(FK)

    # ---------------- held-out extraction audit
    n_second = next(c[3] for c in CODERS if c[3])
    s_ex = s_ex.iloc[rng.permutation(len(s_ex))].reset_index(drop=True)
    E, EK, EM = [], [], []
    for i, r in s_ex.iterrows():
        rid = f"E{i + 1:02d}"
        E.append(extraction_row(rid, r.path, "both coders" if i < n_second else f"{CODES[0]} only"))
        EK.append({"ROW_ID": rid, "path": r.path, "stratum": r.stratum, "weight": r.weight,
                   "M_n_expressions": int((claims.path == r.path).sum())})
        for _, c in claims[claims.path == r.path].iterrows():
            EM.append({"ROW_ID": rid, "M_value": c.value, "M_kind": c.kind, "M_context": c.context})
    ex_df, ex_key, ex_machine = pd.DataFrame(E), pd.DataFrame(EK), pd.DataFrame(EM)

    # ---------------- column layouts
    rel_src = ["ROW_ID", "FLAG", "URL", "HEADLINE", "FIRST_SENTENCE", "WORDS_1_60", "RELEASE_FULL_TEXT", "SOURCE_ABSTRACT"]
    rel_w = {"ROW_ID": 8, "FLAG": 10, "URL": 16, "HEADLINE": 28, "FIRST_SENTENCE": 38, "WORDS_1_60": 44,
             "RELEASE_FULL_TEXT": 80, "SOURCE_ABSTRACT": 70, "R2_abstract_evidence": 22, "R10_first_mention_wording": 26, "NOTES": 30}
    rel_val = [(YNU, ["R1_glioma", "R3_model_headline", "R4_model_first_sentence", "R5_model_first60", "R7_model_anywhere",
                      "R8_stage_wording_first60", "R11_further_work_stated", "R12_limitation_stated"], "list"),
               (EVIDENCE, ["R2_abstract_evidence"], "list"), (YNNAU, ["R6_first60_model_linked_to_finding"], "list"),
               (None, ["R9_first_mention_word"], "whole0")]
    cl_src = ["ROW_ID", "FLAG", "URL", "VALUE", "RELEASE_SENTENCE", "RELEASE_CONTEXT", "SOURCE_ABSTRACT"]
    cl_w = {"ROW_ID": 8, "FLAG": 10, "URL": 16, "VALUE": 9, "RELEASE_SENTENCE": 45, "RELEASE_CONTEXT": 60,
            "SOURCE_ABSTRACT": 80, "C2_claim_type": 20, "C3_abstract_support": 26, "C4_mismatch_reason": 20,
            "C5_abstract_location": 30, "NOTES": 30}
    cl_val = [(YNU, ["C1_study_claim"], "list"), (CLAIM_TYPES, ["C2_claim_type"], "list"),
              (SUPPORT, ["C3_abstract_support"], "list"), (MISMATCH, ["C4_mismatch_reason"], "list")]
    ft_src = ["ROW_ID", "URL", "ARTICLE_DOI", "FULLTEXT_LOCATION", "VALUE", "RELEASE_SENTENCE", "RELEASE_CONTEXT",
              "N_CANDIDATE_PASSAGES", "CANDIDATE_PASSAGES"]
    ft_w = {"ROW_ID": 8, "URL": 16, "ARTICLE_DOI": 18, "FULLTEXT_LOCATION": 18, "VALUE": 9, "RELEASE_SENTENCE": 40,
            "RELEASE_CONTEXT": 50, "N_CANDIDATE_PASSAGES": 10, "CANDIDATE_PASSAGES": 100, "F1_fulltext_support": 26,
            "F2_mismatch_reason": 20, "F3_fulltext_location": 30, "NOTES": 30}
    ft_val = [(SUPPORT, ["F1_fulltext_support"], "list"), (MISMATCH, ["F2_mismatch_reason"], "list")]
    ex_src = ["ROW_ID", "CODED_BY", "URL", "HEADLINE", "RELEASE_FULL_TEXT"]
    ex_w = {"ROW_ID": 8, "CODED_BY": 12, "URL": 16, "HEADLINE": 30, "RELEASE_FULL_TEXT": 100, "E1_n_study_claims": 12,
            "E2_entries_complete": 12, "NOTES": 30}
    ex_val = [(None, ["E1_n_study_claims"], "whole0"), ('"Y,N"', ["E2_entries_complete"], "list")]

    common = [
        "RULES (full text in sheet 01_MANUAL)",
        "1. Code alone. Do not discuss rows of the main workbook with the other coder until both main workbooks have been returned.",
        "2. Use only the text in this workbook. Do not look up the articles, the releases online, or anything else.",
        "3. Code what the text says, not what you know or believe about the study.",
        "4. Answer every yellow cell with the dropdown lists. If a row cannot be decided, choose U (or cannot_assess) and explain in NOTES.",
        f"5. Send questions to {LEAD} ({LEAD_EMAIL}), not to the other coder. Rulings are sent to both coders at the same time.",
        "6. Grey cells are source text (read only). Yellow cells are yours. Work in sittings of at most 90 minutes and record each in the log sheet.",
        "",
    ]
    for code, name, role, n_ex in CODERS:
        tag = f"{code}_{name.replace(' ', '_')}"
        # ======== Part 1: calibration
        wb = Workbook()
        start_sheet(wb, [
            "PART 1 OF 2: CALIBRATION WORKBOOK",
            f"Workbook for {name} ({code}), {role}. Glioma press release study, validation of the automated classifiers.",
            "",
            "WHAT TO DO NOW",
            "Step 1. Read the manual in sheet 01_MANUAL (about 30 minutes). Sheets 02 and 03 give the definitions and worked examples in short form.",
            "Step 2. Code all calibration sheets, alone, in this order: 04_CAL_RELEASES (8 rows), 05_CAL_NUMBERS_ABSTRACT (6 rows), "
            "06_CAL_NUMBERS_FULLTEXT (the same 6 numbers against the full text in sheet 07), 08_CAL_EXTRACTION with 09_CAL_EXTRACTION_ENTRIES "
            "(2 releases). This takes about 2 hours. Record your times in 10_LOG.",
            f"Step 3. Save the file as 1_Calibration_{code}_<date>.xlsx and email it to {LEAD} ({LEAD_EMAIL}).",
            "Step 4. Attend the calibration meeting. There, both coders and the study lead go through these rows together; this is the only "
            "coding that is discussed openly. Rulings agreed at the meeting are entered in the main workbook.",
            "Step 5. You then receive Part 2 (main coding workbook). Do not start it before the calibration meeting.",
            "",
            "Calibration rows are not part of the study samples and are not used to estimate performance. Code them as carefully as real rows; "
            "their purpose is to find where the definitions are unclear.",
            "",
        ] + common)
        manual_sheet(wb, MANUAL_VERSION_CAL)
        definitions_sheets(wb)
        write_sheet(wb.create_sheet("04_CAL_RELEASES"), pd.DataFrame(cal_rel_rows), rel_src, REL_DEC + ["NOTES"], rel_w, rel_val, fill=CAL)
        write_sheet(wb.create_sheet("05_CAL_NUMBERS_ABSTRACT"), pd.DataFrame(cal_cl_rows), cl_src, CL_DEC + ["NOTES"], cl_w, cl_val, fill=CAL)
        write_sheet(wb.create_sheet("06_CAL_NUMBERS_FULLTEXT"), pd.DataFrame(cal_ft_rows), ft_src, FT_DEC + ["NOTES"], ft_w, ft_val, fill=CAL)
        fulltext_documents_sheet(wb, "07_CAL_FULLTEXT_DOCUMENTS", cal_files)
        write_sheet(wb.create_sheet("08_CAL_EXTRACTION"), pd.DataFrame(cal_ex_rows), ex_src, EX_DEC + ["NOTES"], ex_w, ex_val, fill=CAL, height=200)
        entries_sheet(wb, "09_CAL_EXTRACTION_ENTRIES", [r["ROW_ID"] for r in cal_ex_rows])
        log_sheet(wb, "10_LOG")
        wb.save(os.path.join(out, f"1_Calibration_{tag}.xlsx"))

        # ======== Part 2: main coding
        m = len(ex_df) if n_ex is None else n_ex
        wb = Workbook()
        start_sheet(wb, [
            "PART 2 OF 2: MAIN CODING WORKBOOK",
            f"Workbook for {name} ({code}), {role}. Glioma press release study, validation of the automated classifiers.",
            "",
            "BEFORE YOU START",
            "Start only after the calibration meeting. Read the rulings in sheet 04_CALIBRATION_RULINGS: they were agreed at the meeting and take "
            "precedence over the manual (sheet 01_MANUAL) where they differ.",
            "",
            "WHAT TO DO, IN THIS ORDER",
            f"Step 1. 05_RELEASES ({len(rel_df)} rows, about 6 minutes each). Highest priority: the paper's lead result depends on this sheet.",
            f"Step 2. 06_NUMBERS_ABSTRACT ({len(cl_df)} rows, about 4 minutes each). High priority.",
            f"Step 3. 07_NUMBERS_FULLTEXT ({len(ft_df)} rows, about 6 minutes each). The article texts are in 08_FULLTEXT_DOCUMENTS: filter its ROW_ID "
            "column to the row you are coding, or use Find within that sheet.",
            f"Step 4. 09_EXTRACTION ({m} releases, about 6 minutes each): list every study claim in 10_EXTRACTION_ENTRIES, then enter the count.",
            f"Step 5. Save the file as 2_Main_{code}_<date>.xlsx and email it to {LEAD} ({LEAD_EMAIL}). Do not change any answer after sending.",
            "Step 6. Attend the reconciliation meeting, where only rows on which the two coders disagree are discussed. Remaining disagreements "
            "are decided by the study lead before the automated labels are opened.",
            "",
            "If time runs short, finish steps 1 and 2 and tell the study lead; do not rush the later sheets.",
            "One release row is shaded purple and flagged SEEN IN DESIGN; code it normally.",
            "",
        ] + common)
        manual_sheet(wb, MANUAL_VERSION_MAIN)
        definitions_sheets(wb)
        rulings_sheet(wb)
        write_sheet(wb.create_sheet("05_RELEASES"), rel_df, rel_src, REL_DEC + ["NOTES"], rel_w, rel_val, flag_col="FLAG")
        write_sheet(wb.create_sheet("06_NUMBERS_ABSTRACT"), cl_df, cl_src, CL_DEC + ["NOTES"], cl_w, cl_val)
        write_sheet(wb.create_sheet("07_NUMBERS_FULLTEXT"), ft_df, ft_src, FT_DEC + ["NOTES"], ft_w, ft_val)
        fulltext_documents_sheet(wb, "08_FULLTEXT_DOCUMENTS", files)
        write_sheet(wb.create_sheet("09_EXTRACTION"), ex_df.iloc[:m], ex_src, EX_DEC + ["NOTES"], ex_w, ex_val, height=200)
        entries_sheet(wb, "10_EXTRACTION_ENTRIES", list(ex_df.ROW_ID.iloc[:m]))
        log_sheet(wb, "11_LOG")
        wb.save(os.path.join(out, f"2_Main_Coding_{tag}.xlsx"))

    # ---------------- sealed key (held-out rows only)
    wb = Workbook()
    ws = wb.active
    ws.title = "00_SEALED"
    ws.column_dimensions["A"].width = 120
    for ln in ["MACHINE LABELS AND DESIGN WEIGHTS. DO NOT OPEN UNTIL RECONCILIATION AND ADJUDICATION ARE COMPLETE.",
               "Study lead only. Use import_coder_workbooks.py --unseal rather than opening this file.",
               "M_LH: living-human outcome detected. M_COHORT: no living-human outcome detected and animal, in vitro or ex vivo evidence detected.",
               "M_C3_typed and M_F1_typed: type-matched rule (primary); _untyped: value-only comparison rule.",
               "Sheet 05_EXTRACTION_EXPRESSIONS lists every numerical expression extracted from the audit releases."]:
        ws.append([ln])
    for title, df in [("01_RELEASES_MACHINE", rel_key), ("02_CLAIMS_MACHINE", cl_key), ("03_FULLTEXT_MACHINE", ft_key),
                      ("04_EXTRACTION_MACHINE", ex_key), ("05_EXTRACTION_EXPRESSIONS", ex_machine)]:
        w = wb.create_sheet(title)
        w.append(list(df.columns))
        for _, r in df.iterrows():
            w.append(r.tolist())
        for j in range(1, len(df.columns) + 1):
            w.cell(row=1, column=j).font = Font(bold=True)
            w.column_dimensions[get_column_letter(j)].width = 16
    wb.save(os.path.join(out, "KEY_machine_labels_SEALED.xlsx"))

    build_reconciliation(out, rel_key, cl_key, ft_key, ex_key)
    print(f"calibration {len(cal_rel_rows)} releases + {len(cal_cl_rows)} numbers (abstract and full text) + {len(cal_ex_rows)} extraction; "
          f"main: releases {len(rel_df)}, numbers {len(cl_df)} + {len(ft_df)}, extraction {len(ex_df)} "
          f"({CODES[1]} {n_second}) -> {out}")


def build_reconciliation(out, rel_key, cl_key, ft_key, ex_key):
    wb = Workbook()
    ws = wb.active
    ws.title = "00_HOW_TO_USE"
    ws.column_dimensions["A"].width = 125
    for ln in [
        "RECONCILIATION AND SCORING (study lead)",
        f"1. Run src/validation/import_coder_workbooks.py on the two returned main workbooks. It copies each coder's answers unchanged into the {CODES[0]}_ and {CODES[1]}_ "
        "columns by ROW_ID and decision code, pre-fills CON_ where the coders agree, and copies the extraction counts and entries into sheets 04a and 04b.",
        f"2. DISAGREE counts decisions on which the coders differ. Inter-coder agreement and kappa are computed from {CODES[0]}_ and {CODES[1]}_ before reconciliation.",
        "3. The coders meet once and discuss only rows with DISAGREE > 0. Enter agreed answers in the CON_ columns (copy shared answers where they agreed). "
        "Residual disagreements are adjudicated by the study lead from the source text, before the sealed key is opened; record them in ADJUDICATED.",
        "4. Only then run import_coder_workbooks.py --unseal KEY_machine_labels_SEALED.xlsx on this workbook to copy the M_ columns by ROW_ID.",
        "5. Helper columns H_ derive the reference standard used for scoring: H_LH (living-human outcome: LH_only or LH_mixed), H_COHORT "
        "(HT_no_patient_outcome or AC_lab), H_C3 and H_F1 (supported: direct_match or transparent_derivation; unsupported: "
        "same_number_different_result or no_support_found; cannot_assess is excluded).",
        "6. Sheet 05_RESULTS updates automatically: design-weighted sensitivity, specificity and predictive values, inter-coder agreement and kappa, "
        "and the design-weighted human-coded disclosure estimate. Rows answered U, rows with empty consensus or machine cells and the SEEN IN DESIGN row are excluded.",
        "7. The extraction audit (sheets 04a and 04b) is scored by validation_score.py, which matches coder entries to machine expressions by value.",
        "8. Log every coder query and ruling in 06_RULINGS before answering; send each ruling to both coders at the same time.",
        "Intervals: run src/validation/validation_score.py on this workbook (stratified bootstrap).",
    ]:
        ws.append([ln])
        ws.cell(row=ws.max_row, column=1).alignment = Alignment(wrap_text=True)
    ws.cell(row=1, column=1).font = Font(bold=True, size=12)

    rel_dec = ["R1", "R2", "R3", "R4", "R5", "R6", "R7", "R8", "R11", "R12", "R9"]
    specs = {
        "01_RELEASES": (rel_key, rel_dec, 10, ["M_R1", "M_LH", "M_COHORT", "M_R3", "M_R4", "M_R5", "M_R7", "M_R8", "M_R9", "M_R11", "M_R12"],
                        [("H_LH", '=IF({c}="","",IF(OR({c}="LH_only",{c}="LH_mixed"),"Y",IF({c}="U","U","N")))', "CON_R2"),
                         ("H_COHORT", '=IF({c}="","",IF(OR({c}="HT_no_patient_outcome",{c}="AC_lab"),"Y",IF({c}="U","U","N")))', "CON_R2")]),
        "02_CLAIMS": (cl_key, ["C1", "C2", "C3", "C4"], 4, ["M_C2", "M_C3_typed", "M_C3_untyped"],
                      [("H_C3", '=IF({c}="","",IF(OR({c}="direct_match",{c}="transparent_derivation"),"Y",IF({c}="cannot_assess","U","N")))', "CON_C3")]),
        "03_FULLTEXT": (ft_key, ["F1", "F2"], 2, ["M_F1_typed", "M_F1_untyped"],
                        [("H_F1", '=IF({c}="","",IF(OR({c}="direct_match",{c}="transparent_derivation"),"Y",IF({c}="cannot_assess","U","N")))', "CON_F1")]),
    }
    nrows, cols_of = {}, {}
    for title, (key, dec, n_cmp, mcols, helpers) in specs.items():
        w = wb.create_sheet(title)
        head = (["ROW_ID", "FLAG", "STRATUM", "WEIGHT"] + [f"{CODES[0]}_{d}" for d in dec] + [f"{CODES[1]}_{d}" for d in dec]
                + ["DISAGREE"] + [f"CON_{d}" for d in dec] + ["ADJUDICATED"] + [h[0] for h in helpers] + mcols)
        w.append(head)
        L = {h: get_column_letter(j) for j, h in enumerate(head, 1)}
        cols_of[title] = L
        ss0, sp0 = 5, 5 + len(dec)
        for i, (_, r) in enumerate(key.iterrows(), start=2):
            ss = f"{get_column_letter(ss0)}{i}:{get_column_letter(ss0 + n_cmp - 1)}{i}"
            sp = f"{get_column_letter(sp0)}{i}:{get_column_letter(sp0 + n_cmp - 1)}{i}"
            row = [r.ROW_ID, r.get("flag", ""), r.stratum, r.weight] + [None] * (2 * len(dec))
            row += [f'=IF(COUNTA({ss})+COUNTA({sp})=0,"",SUMPRODUCT(--({ss}<>{sp})))']
            row += [None] * len(dec) + [None]
            row += [f.format(c=f"{L[src]}{i}") for _, f, src in helpers]
            row += [None] * len(mcols)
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

    # extraction sheets (long format, scored by script)
    for title, cols in [("04a_EXTRACTION_COUNTS", ["ROW_ID", "STRATUM", "WEIGHT", f"{CODES[0]}_E1", f"{CODES[1]}_E1", "M_n_expressions"]),
                        ("04b_EXTRACTION_ENTRIES", ["CODER", "ROW_ID", "VALUE_AS_WRITTEN", "CLAIM_TYPE", "WHAT_IT_DESCRIBES", "QUOTE_FROM_RELEASE"])]:
        w = wb.create_sheet(title)
        w.append(cols)
        if title.startswith("04a"):
            for _, r in ex_key.iterrows():
                w.append([r.ROW_ID, r.stratum, r.weight, None, None, None])
        for j in range(1, len(cols) + 1):
            w.cell(row=1, column=j).font = Font(bold=True)
            w.cell(row=1, column=j).fill = HEAD
            w.column_dimensions[get_column_letter(j)].width = 16

    R = wb.create_sheet("05_RESULTS")
    hdr = ["Decision", "Reference", "Machine", "n scored", f"{CODES[0]}–{CODES[1]} agreement %", f"{CODES[0]}–{CODES[1]} kappa", "Weighted reference prevalence %",
           "TPw", "FPw", "FNw", "TNw", "Sensitivity", "Specificity", "PPV", "NPV", "Unweighted sensitivity (contrast only)"]
    R.append(hdr)
    for j, h in enumerate(hdr, 1):
        R.cell(row=1, column=j).font = Font(bold=True)
        R.cell(row=1, column=j).fill = HEAD
        R.column_dimensions[get_column_letter(j)].width = 15
    R.column_dimensions["A"].width = 50
    rows = [
        ("01_RELEASES", "H_COHORT", "M_COHORT", "R2", "Cohort membership (no living-human outcome; lab or tissue evidence)", "cat_cohort"),
        ("01_RELEASES", "H_LH", "M_LH", "R2", "Living-human outcome in abstract", "cat_lh"),
        ("01_RELEASES", "CON_R5", "M_R5", "R5", "Model named in first 60 words (primary)", "yn"),
        ("01_RELEASES", "CON_R3", "M_R3", "R3", "Model named in headline", "yn"),
        ("01_RELEASES", "CON_R4", "M_R4", "R4", "Model named in first sentence", "yn"),
        ("01_RELEASES", "CON_R7", "M_R7", "R7", "Model named anywhere", "yn"),
        ("01_RELEASES", "CON_R8", "M_R8", "R8", "Stage wording in first 60 words", "yn"),
        ("01_RELEASES", "CON_R11", "M_R11", "R11", "Further work stated", "yn"),
        ("01_RELEASES", "CON_R12", "M_R12", "R12", "Limitation stated", "yn"),
        ("02_CLAIMS", "H_C3", "M_C3_typed", "C3", "Abstract support, type-matched rule (primary)", "sup"),
        ("02_CLAIMS", "H_C3", "M_C3_untyped", "C3", "Abstract support, value-only rule", "sup"),
        ("03_FULLTEXT", "H_F1", "M_F1_typed", "F1", "Full-text support, type-matched rule", "sup"),
        ("03_FULLTEXT", "H_F1", "M_F1_untyped", "F1", "Full-text support, value-only rule", "sup"),
    ]
    for k, (sh, ref, m, d, label, kind) in enumerate(rows, start=2):
        L = cols_of[sh]
        n = nrows[sh]
        rg = lambda col: f"'{sh}'!${col}$2:${col}${n}"  # noqa: E731
        con, mm, wt, fl = rg(L[ref]), rg(L[m]), rg(L["WEIGHT"]), rg(L["FLAG"])
        ss, sp = rg(L[f"{CODES[0]}_{d}"]), rg(L[f"{CODES[1]}_{d}"])
        ok = f'({con}<>"U")*({con}<>"")*({mm}<>"")*({fl}<>"SEEN IN DESIGN")'
        if kind == "yn":
            okc = f'({ss}<>"U")*({ss}<>"")*({sp}<>"U")*({sp}<>"")'
            po = f"SUMPRODUCT({okc}*({ss}={sp}))/SUMPRODUCT({okc})"
            pe = (f"(SUMPRODUCT({okc}*({ss}=\"Y\"))*SUMPRODUCT({okc}*({sp}=\"Y\"))+SUMPRODUCT({okc}*({ss}=\"N\"))*SUMPRODUCT({okc}*({sp}=\"N\")))"
                  f"/SUMPRODUCT({okc})^2")
            agree, kap = f'=IFERROR(100*{po},"")', f'=IFERROR(({po}-{pe})/(1-{pe}),"")'
        else:
            okc = f'({ss}<>"")*({sp}<>"")'
            agree = f'=IFERROR(100*SUMPRODUCT({okc}*({ss}={sp}))/SUMPRODUCT({okc}),"")'
            kap = "(see validation_score.py)"
        R.append([label, ref, m, f"=SUMPRODUCT({ok})", agree, kap,
                  f'=IFERROR(100*(H{k}+J{k})/(H{k}+I{k}+J{k}+K{k}),"")',
                  f'=SUMPRODUCT({ok}*({con}="Y")*({mm}="Y")*{wt})', f'=SUMPRODUCT({ok}*({con}="N")*({mm}="Y")*{wt})',
                  f'=SUMPRODUCT({ok}*({con}="Y")*({mm}="N")*{wt})', f'=SUMPRODUCT({ok}*({con}="N")*({mm}="N")*{wt})',
                  f'=IFERROR(H{k}/(H{k}+J{k}),"")', f'=IFERROR(K{k}/(K{k}+I{k}),"")',
                  f'=IFERROR(H{k}/(H{k}+I{k}),"")', f'=IFERROR(K{k}/(K{k}+J{k}),"")',
                  f'=IFERROR(SUMPRODUCT({ok}*({con}="Y")*({mm}="Y"))/SUMPRODUCT({ok}*({con}="Y")),"")'])
    # human-coded, design-weighted disclosure estimate among human-confirmed eligible releases
    L = cols_of["01_RELEASES"]
    n = nrows["01_RELEASES"]
    rg = lambda col: f"'01_RELEASES'!${col}$2:${col}${n}"  # noqa: E731
    coh, r5, r6, r1, wt, fl = rg(L["H_COHORT"]), rg(L["CON_R5"]), rg(L["CON_R6"]), rg(L["CON_R1"]), rg(L["WEIGHT"]), rg(L["FLAG"])
    base = f'({coh}="Y")*({r1}="Y")*({fl}<>"SEEN IN DESIGN")'
    R.append([])
    R.append(["Human-coded, design-weighted estimates among human-confirmed eligible releases (R1 = Y and H_COHORT = Y)"])
    R.cell(row=R.max_row, column=1).font = Font(bold=True)
    R.append(["Weighted number of eligible releases (population scale)", "", "", f"=SUMPRODUCT({base}*{wt})"])
    R.append(["Model named in first 60 words, %", "", "", f'=IFERROR(100*SUMPRODUCT({base}*({r5}="Y")*{wt})/SUMPRODUCT({base}*({r5}<>"U")*({r5}<>"")*{wt}),"")'])
    R.append(["Model named and linked to the finding in first 60 words, %", "", "",
              f'=IFERROR(100*SUMPRODUCT({base}*({r6}="Y")*{wt})/SUMPRODUCT({base}*({r6}<>"U")*({r6}<>"")*{wt}),"")'])
    R.append(["Automated estimate for comparison: 71 of 418 (17.0%)"])
    R.append([])
    R.append(["Weighted counts use WEIGHT = N_h / n_h. Intervals and disagreement types: run validation_score.py."])
    for row in R.iter_rows(min_row=2, max_row=len(rows) + 1, min_col=5, max_col=16):
        for c in row:
            c.number_format = "0.000"

    L6 = wb.create_sheet("06_RULINGS")
    L6.append(["No.", "Date", "Raised by", "Sheet", "Row ID", "Question as asked", "Ruling", "Applies to",
               "Sent to both coders (date)", "Changes a definition?"])
    for j in range(1, 11):
        L6.cell(row=1, column=j).font = Font(bold=True)
        L6.cell(row=1, column=j).fill = HEAD
        L6.column_dimensions[get_column_letter(j)].width = 14 if j not in (6, 7) else 50
    wb.save(os.path.join(out, "Reconciliation_and_Scoring.xlsx"))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", default="data/raw")
    ap.add_argument("--derived", default="data/derived")
    ap.add_argument("--validation", default="data/validation")
    ap.add_argument("--out", default="validation_package")
    build(ap.parse_args())
