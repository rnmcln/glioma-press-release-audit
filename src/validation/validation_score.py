"""Score the coded validation sample. All estimates are design-weighted; unweighted values are printed for contrast only.

Usage: python validation_score.py consensus.xlsx key.xlsx
"""
import sys, numpy as np, pandas as pd
from openpyxl import load_workbook
from validation_design import weighted_confusion, bootstrap_ci

def read(path, sheet, idcol=2):
    wb=load_workbook(path, data_only=True); ws=wb[sheet]
    hdr=[c.value for c in ws[1]]
    return pd.DataFrame([[c.value for c in r] for r in ws.iter_rows(min_row=2)], columns=hdr)

def yn(s): return s.astype(str).str.strip().str.upper().map({"Y":True,"N":False})

if __name__=="__main__":
    cons=sys.argv[1] if len(sys.argv)>1 else "Validation_Consensus.xlsx"
    key=sys.argv[2] if len(sys.argv)>2 else "Validation_KEY.xlsx"
    R=read(cons,"01_RELEASES"); K=read(key,"01_RELEASES_MACHINE")
    d=R.merge(K,left_on="ID",right_on="id")
    pairs=[("D1_glioma_YN","m_d1","D1 disease eligibility"),
           ("D2_living_human_YN","m_d2","D2 living-human outcome"),
           ("D3a_model_in_sentence1_YN","m_d3a","D3a model in first sentence"),
           ("D3_model_in_first60_YN","m_d3","D3 model in first 60 words (primary)"),
           ("D3b_model_anywhere_YN","m_d3b","D3b model anywhere"),
           ("D5_further_work_YN","m_d5","D5 remaining steps")]
    rows=[]
    for c,mc,lab in pairs:
        sub=d[[c,mc,"weight","stratum"]].dropna()
        t=yn(sub[c]); p=yn(sub[mc]); ok=t.notna()&p.notna()
        sub=sub[ok]; t,p=t[ok],p[ok]
        w=weighted_confusion(t.values,p.values,sub.weight.values.astype(float))
        u=weighted_confusion(t.values,p.values,np.ones(len(sub)))
        ci=bootstrap_ci(sub.assign(_t=t.values,_p=p.values),"_t","_p")
        rows.append({"decision":lab,"n_coded":len(sub),
            "prevalence_wtd":w["prevalence"],
            "sensitivity":w["sensitivity"],"sens_lo":ci["sensitivity"][0],"sens_hi":ci["sensitivity"][1],
            "specificity":w["specificity"],"spec_lo":ci["specificity"][0],"spec_hi":ci["specificity"][1],
            "ppv":w["ppv"],"npv":w["npv"],"kappa_wtd":w["kappa"],
            "sensitivity_UNWEIGHTED_do_not_report":u["sensitivity"]})
    out=pd.DataFrame(rows); out.to_csv("validation_results.csv",index=False)
    print(out.to_string(index=False,float_format=lambda v:f"{v:.3f}"))
