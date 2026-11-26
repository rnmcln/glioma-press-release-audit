"""Copy both coders' answers, unchanged, into the reconciliation workbook.

Usage:
  python import_coder_workbooks.py Coder_SS_Sarah_Schmidt.xlsx Coder_SP_Sunisha_Pamnani.xlsx \
      Reconciliation_and_Scoring.xlsx --out Reconciliation_filled.xlsx

Answers are matched by ROW_ID and decision code, so column order in the coder workbooks does not
matter. Where both coders gave the same answer, it is copied into the CON_ column as a starting
point for reconciliation; CON_ cells for disagreements are left empty. SS_ and SP_ columns hold
the original decisions and are not edited afterwards. Extraction counts and entries are copied
into sheets 04a and 04b.

After reconciliation and adjudication are complete, run once more with --unseal KEY.xlsx on the
reconciled workbook to copy the machine labels (M_ columns, and the extraction count) by ROW_ID:
  python import_coder_workbooks.py --unseal KEY_machine_labels_SEALED.xlsx Reconciliation_filled.xlsx --out Reconciliation_scored.xlsx
"""
import argparse

import openpyxl

SHEETS = {"01_RELEASES": "02_RELEASES", "02_CLAIMS": "03_CLAIMS", "03_FULLTEXT": "04_FULLTEXT"}


def coder_answers(path):
    wb = openpyxl.load_workbook(path, data_only=True)
    out = {}
    for rec_sheet, cod_sheet in SHEETS.items():
        ws = wb[cod_sheet]
        head = [c.value for c in ws[1]]
        rows = {}
        for r in ws.iter_rows(min_row=2, values_only=True):
            d = dict(zip(head, r))
            # decision columns are named like R5_model_first60; key on the code before the first underscore
            rows[d["ROW_ID"]] = {h.split("_")[0]: d[h] for h in head
                                 if h and h[0] in "RCF" and h.split("_")[0][1:].isdigit()}
        out[rec_sheet] = rows
    ex = wb["05_EXTRACTION"]
    head = [c.value for c in ex[1]]
    out["counts"] = {dict(zip(head, r))["ROW_ID"]: dict(zip(head, r))["E1_n_study_claims"]
                     for r in ex.iter_rows(min_row=2, values_only=True)}
    en = wb["06_EXTRACTION_ENTRIES"]
    out["entries"] = [r for r in en.iter_rows(min_row=2, values_only=True) if r[0]]
    return out


def unseal(a):
    key = openpyxl.load_workbook(a.unseal)
    wb = openpyxl.load_workbook(a.ss)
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


def main(a):
    if a.unseal:
        return unseal(a)
    ss, sp = coder_answers(a.ss), coder_answers(a.sp)
    wb = openpyxl.load_workbook(a.reconciliation)
    n_dis = 0
    for sheet in SHEETS:
        ws = wb[sheet]
        head = [c.value for c in ws[1]]
        col = {h: j + 1 for j, h in enumerate(head)}
        for i in range(2, ws.max_row + 1):
            rid = ws.cell(row=i, column=1).value
            for h in head:
                if not (isinstance(h, str) and h.startswith("SS_")):
                    continue
                d = h[3:]
                x, y = ss[sheet].get(rid, {}).get(d), sp[sheet].get(rid, {}).get(d)
                ws.cell(row=i, column=col[h]).value = x
                ws.cell(row=i, column=col["SP_" + d]).value = y
                if x is not None and x == y:
                    ws.cell(row=i, column=col["CON_" + d]).value = x
                elif x is not None or y is not None:
                    n_dis += 1
    c = wb["04a_EXTRACTION_COUNTS"]
    for i in range(2, c.max_row + 1):
        rid = c.cell(row=i, column=1).value
        c.cell(row=i, column=4).value = ss["counts"].get(rid)
        c.cell(row=i, column=5).value = sp["counts"].get(rid)
    e = wb["04b_EXTRACTION_ENTRIES"]
    for coder, ans in (("SS", ss), ("SP", sp)):
        for r in ans["entries"]:
            e.append([coder] + list(r[:5]))
    wb.save(a.out)
    print(f"copied; {n_dis} decision cells differ between coders -> {a.out}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("ss", help="coder SS workbook, or the reconciled workbook with --unseal")
    ap.add_argument("sp", nargs="?")
    ap.add_argument("reconciliation", nargs="?")
    ap.add_argument("--unseal", default=None, help="sealed key workbook; use only after adjudication")
    ap.add_argument("--out", default="Reconciliation_filled.xlsx")
    main(ap.parse_args())
