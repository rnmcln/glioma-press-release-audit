"""Move coder answers between the workbooks of the validation, without retyping.

1. After the calibration round: compare the two calibration workbooks for the meeting.
   python import_coder_workbooks.py --calibration 1_Calibration_SP_...xlsx 1_Calibration_NNC_...xlsx --out Calibration_Comparison.xlsx

2. After main coding: copy both coders' answers, unchanged, into the reconciliation workbook.
   python import_coder_workbooks.py 2_Main_Coding_SP_...xlsx 2_Main_Coding_NNC_...xlsx Reconciliation_and_Scoring.xlsx --out Reconciliation_filled.xlsx
   Answers are matched by ROW_ID and decision code. Where both coders gave the same answer it is copied
   into the CON_ column as a starting point; CON_ cells for disagreements are left empty. The coder
   columns hold the original decisions and are not edited afterwards. Extraction counts and entries are
   copied into sheets 04a and 04b.

3. After reconciliation and adjudication only: copy the sealed machine labels by ROW_ID.
   python import_coder_workbooks.py --unseal KEY_machine_labels_SEALED.xlsx Reconciliation_filled.xlsx --out Reconciliation_scored.xlsx
"""
import argparse
import os
import sys

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill

sys.path.insert(0, os.path.dirname(__file__))
from coders import CODES  # noqa: E402

MAIN = {"01_RELEASES": "05_RELEASES", "02_CLAIMS": "06_NUMBERS_ABSTRACT", "03_FULLTEXT": "07_NUMBERS_FULLTEXT"}
MAIN_EX, MAIN_ENT = "09_EXTRACTION", "10_EXTRACTION_ENTRIES"
CAL = {"Releases": "04_CAL_RELEASES", "Numbers, abstract": "05_CAL_NUMBERS_ABSTRACT", "Numbers, full text": "06_CAL_NUMBERS_FULLTEXT"}
CAL_EX, CAL_ENT = "08_CAL_EXTRACTION", "09_CAL_EXTRACTION_ENTRIES"


def _is_decision(h):
    return isinstance(h, str) and h[0] in "RCFE" and h.split("_")[0][1:].isdigit()


def read_answers(path, sheets, ex_sheet, ent_sheet):
    wb = openpyxl.load_workbook(path, data_only=True)
    out = {}
    for key, name in sheets.items():
        ws = wb[name]
        head = [c.value for c in ws[1]]
        rows = {}
        for r in ws.iter_rows(min_row=2, values_only=True):
            d = dict(zip(head, r))
            rows[d["ROW_ID"]] = {h.split("_")[0]: d[h] for h in head if _is_decision(h)}
            rows[d["ROW_ID"]]["NOTES"] = d.get("NOTES")
        out[key] = rows
    ex = wb[ex_sheet]
    head = [c.value for c in ex[1]]
    out["counts"] = {}
    for r in ex.iter_rows(min_row=2, values_only=True):
        d = dict(zip(head, r))
        out["counts"][d["ROW_ID"]] = d["E1_n_study_claims"]
    out["entries"] = [r[:5] for r in wb[ent_sheet].iter_rows(min_row=2, values_only=True) if r[0]]
    return out


def calibration(a):
    x = read_answers(a.first, CAL, CAL_EX, CAL_ENT)
    y = read_answers(a.second, CAL, CAL_EX, CAL_ENT)
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "DIFFERENCES"
    head = ["Sheet", "ROW_ID", "Decision", f"{CODES[0]} answer", f"{CODES[1]} answer", "Same?", f"{CODES[0]} notes",
            f"{CODES[1]} notes", "Cause (slip / ambiguous text / unclear definition)", "Ruling, if any"]
    ws.append(head)
    for j, w in enumerate([18, 9, 10, 26, 26, 7, 40, 40, 30, 60], 1):
        ws.column_dimensions[openpyxl.utils.get_column_letter(j)].width = w
        ws.cell(row=1, column=j).font = Font(bold=True)
        ws.cell(row=1, column=j).fill = PatternFill("solid", fgColor="D8DEE9")
    n_diff = n_all = 0
    for sheet in CAL:
        for rid in x[sheet]:
            dx, dy = x[sheet][rid], y[sheet].get(rid, {})
            for d in [k for k in dx if k != "NOTES"]:
                same = (dx.get(d) == dy.get(d))
                n_all += 1
                n_diff += not same
                ws.append([sheet, rid, d, dx.get(d), dy.get(d), "yes" if same else "NO", dx.get("NOTES"), dy.get("NOTES"), None, None])
                if not same:
                    for j in range(1, 6):
                        ws.cell(row=ws.max_row, column=j).fill = PatternFill("solid", fgColor="FFF5CC")
    for rid in x["counts"]:
        a1, b1 = x["counts"].get(rid), y["counts"].get(rid)
        n_all += 1
        n_diff += a1 != b1
        ws.append(["Extraction", rid, "E1 (count)", a1, b1, "yes" if a1 == b1 else "NO", None, None, None, None])
    for row in ws.iter_rows(min_row=2):
        for c in row:
            c.alignment = Alignment(wrap_text=True, vertical="top")
    ws.freeze_panes = "D2"
    ws.auto_filter.ref = f"A1:J{ws.max_row}"
    e = wb.create_sheet("EXTRACTION_ENTRIES")
    e.append(["CODER", "ROW_ID", "VALUE_AS_WRITTEN", "CLAIM_TYPE", "WHAT_IT_DESCRIBES", "QUOTE_FROM_RELEASE"])
    for code, ans in ((CODES[0], x), (CODES[1], y)):
        for r in sorted(ans["entries"], key=lambda r: str(r[0])):
            e.append([code] + list(r))
    wb.save(a.out)
    print(f"{n_diff} of {n_all} calibration decisions differ -> {a.out}")


def main_import(a):
    x = read_answers(a.first, MAIN, MAIN_EX, MAIN_ENT)
    y = read_answers(a.second, MAIN, MAIN_EX, MAIN_ENT)
    wb = openpyxl.load_workbook(a.reconciliation)
    n_dis = 0
    p0, p1 = CODES[0] + "_", CODES[1] + "_"
    for sheet in MAIN:
        ws = wb[sheet]
        head = [c.value for c in ws[1]]
        col = {h: j + 1 for j, h in enumerate(head)}
        for i in range(2, ws.max_row + 1):
            rid = ws.cell(row=i, column=1).value
            for h in head:
                if not (isinstance(h, str) and h.startswith(p0)):
                    continue
                d = h[len(p0):]
                u, v = x[sheet].get(rid, {}).get(d), y[sheet].get(rid, {}).get(d)
                ws.cell(row=i, column=col[h]).value = u
                ws.cell(row=i, column=col[p1 + d]).value = v
                if u is not None and u == v:
                    ws.cell(row=i, column=col["CON_" + d]).value = u
                elif u is not None or v is not None:
                    n_dis += 1
    c = wb["04a_EXTRACTION_COUNTS"]
    for i in range(2, c.max_row + 1):
        rid = c.cell(row=i, column=1).value
        c.cell(row=i, column=4).value = x["counts"].get(rid)
        c.cell(row=i, column=5).value = y["counts"].get(rid)
    e = wb["04b_EXTRACTION_ENTRIES"]
    for code, ans in ((CODES[0], x), (CODES[1], y)):
        for r in ans["entries"]:
            e.append([code] + list(r))
    wb.save(a.out)
    print(f"copied; {n_dis} decision cells differ between coders -> {a.out}")


def unseal(a):
    key = openpyxl.load_workbook(a.unseal)
    wb = openpyxl.load_workbook(a.first)
    for sheet, ksheet in (("01_RELEASES", "01_RELEASES_MACHINE"), ("02_CLAIMS", "02_CLAIMS_MACHINE"),
                          ("03_FULLTEXT", "03_FULLTEXT_MACHINE"), ("04a_EXTRACTION_COUNTS", "04_EXTRACTION_MACHINE")):
        ks = key[ksheet]
        kh = [c.value for c in ks[1]]
        kd = {r[0]: dict(zip(kh, r)) for r in ks.iter_rows(min_row=2, values_only=True)}
        ws = wb[sheet]
        head = [c.value for c in ws[1]]
        for i in range(2, ws.max_row + 1):
            rid = ws.cell(row=i, column=1).value
            for j, h in enumerate(head, 1):
                if isinstance(h, str) and h.startswith("M_") and h in kd.get(rid, {}):
                    ws.cell(row=i, column=j).value = kd[rid][h]
    wb.save(a.out)
    print(f"machine labels copied -> {a.out}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("first", help=f"{CODES[0]} workbook, or the reconciled workbook with --unseal")
    ap.add_argument("second", nargs="?", help=f"{CODES[1]} workbook")
    ap.add_argument("reconciliation", nargs="?", help="Reconciliation_and_Scoring.xlsx (main import only)")
    ap.add_argument("--calibration", action="store_true", help="compare the two calibration workbooks")
    ap.add_argument("--unseal", default=None, help="sealed key workbook; use only after adjudication")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    if a.unseal:
        unseal(a)
    elif a.calibration:
        calibration(a)
    else:
        main_import(a)
