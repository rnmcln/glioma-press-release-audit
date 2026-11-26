# How glioma research press releases describe the evidence: experimental model disclosure, numerical traceability and readability

Analysis code and derived data for an automated content analysis of glioma research press releases indexed by ScienceDaily between 2011 and 2026, linked by DOI to their source publications.

## Summary

**Question.** When a press release describes glioma research, can a non-specialist reader (a) tell what kind of evidence it reports, (b) check its numbers in a source they can obtain, and (c) read that source?

**Data.** 608 release–article pairs (596 unique articles, 287 issuing institutions). Releases came from the ScienceDaily brain-tumour archive (harvested 6 August 2026). Source abstracts came from Europe PMC or Crossref. Full texts came from Europe PMC or open-access locations listed by Unpaywall. A subset was paired one-to-one with the same institution's release on EurekAlert!.

**Measures.**

| Domain | Operational definition |
|---|---|
| Evidence scope | Multi-label rules on the source abstract (living-human, animal, in vitro, ex vivo human tissue, computational). Cohort: no detected living-human outcome (n = 418). |
| Model disclosure | Release body (headline and aggregator summary excluded) names the experimental system (species, cell line, organoid, xenograft, ex vivo tissue). Recorded in nested windows: headline, first sentence, first 60 words of the body (primary), first 100 and 120 words, anywhere. Generic stage wording ("preclinical") is recorded separately. |
| Traceability | Unique numerical expressions per release (type and value: percentages, durations, counts, fold changes, ratios) are matched by value *and* type to the free abstract and, where obtained, the full text. A cross-article negative control gives the chance-match rate; chance-corrected proportions are a sensitivity analysis. A common-denominator analysis tests all expressions with full text held under both rules. |
| Readability | Formula-based estimates: Flesch–Kincaid grade (primary), SMOG and Gunning Fog; dictionary-based syllable counts as a sensitivity analysis. |
| Republication | ScienceDaily versus EurekAlert! versions of the same release. EurekAlert! page furniture is removed and the body aligned to the ScienceDaily opening; pairs are verified as the same release (aligned body or headline similarity >= 0.9) and issuing institutions are compared. Paired percentage-point differences with Newcombe intervals and exact McNemar tests. |

**Main estimates** (automated coding; from `results/statistics.json`)

| Quantity | Estimate |
|---|---|
| Cohort releases naming the model in the first 60 words | 71/418, 17.0% (95% CI 13.6–20.8) |
| Cohort releases naming the model or using stage wording, first 60 words | 96/418, 23.0% (19.1–27.2) |
| Cohort releases naming the model anywhere | 66.5% |
| Numerical expressions present in the free abstract, type-matched | 181/997, 18.2% (15.9–20.6); chance rate 0.9% |
| Flow | 997 extracted; 181 in abstract; 816 absent; 507 with full text held, of which 259 located; 309 not assessed |
| Common denominator (606 expressions with full text held), full text | type-matched 59.1% (chance 19.8%); value-only 96.5% (chance 92.4%) |
| Articles with a free full-text rendition | 94.1% |
| Median Flesch–Kincaid grade estimate, release / abstract | 15.0 / 17.2 (dictionary syllables 13.5 / 15.3) |
| Model in first 60 words, ScienceDaily vs EurekAlert! (179 verified cohort pairs) | 20.1% vs 19.6%; difference −0.6 percentage points (−2.3 to 1.1) |

Value-only number matching (any number in the source, its percentage transform, or a rounding of it) matched more than 90% of expressions to unrelated articles' full texts, so it cannot distinguish an article's own text from noise. The type-matched rule is the primary measure for this reason. A type-matched occurrence does not establish that the source number describes the same result; this is assessed by human coding.

**Validation.** The classifiers are rule-based and were fixed before sampling. Stratified random samples with known inclusion probabilities are coded independently by two coders after a calibration round, with adjudication blind to the automated labels:

| Sample | Size | Strata |
|---|---|---|
| Releases (cohort membership, model disclosure) | 215 | automated 60-word disclosure positive (85 of 85) and negative (130 of 523); includes releases inside and outside the automated cohort |
| Numerical expressions, abstract layer | 120 | 60 of 297, 60 of 700 |
| Numerical expressions, full-text layer | 80 | 40 of 253, 40 of 227 (frame excludes 27 expressions inspected during rule development) |
| Extraction audit, whole releases | 40 | 10 of 211 with no extracted expression, 30 of 397 with at least one |
| Calibration (not used for estimation) | 8 releases, 6 expressions | drawn from outside all samples |

`src/validation/` contains the sampling design (`validation_design.py`), the workbook builder (`build_workbooks.py`) and the design-weighted scorer (`validation_score.py`, stratified bootstrap intervals). The coding manual is in `docs/Coding_Manual.md`.

## Repository layout

```
src/
  retrieval/        harvesting and retrieval scripts (network access required)
  textmeasures.py   lexicons, claim extraction, type-matched traceability, readability
  build_features.py derived datasets from the retrieved texts
  analyse.py        all reported statistics -> results/statistics.json
  validation/       sampling design, coder workbooks and design-weighted scoring
docs/
  Coding_Manual.md  definitions and procedure for the human validation
data/
  derived/          release features, claims, matched pairs, access status, corpus flow
  validation/       validation and calibration samples with strata and design weights
results/
  statistics.json   all reported statistics
```

## Reproducing the analysis

```bash
pip install -r requirements.txt
./run_analysis.sh          # recomputes results/ from data/derived
```

Rebuilding `data/derived` needs the retrieved texts in `data/raw/`. Source texts (release bodies, abstracts and full texts) are not redistributed. To regenerate them, run the scripts in `src/retrieval/` in this order: `harvest.py`, `abstracts.py`, `enrich.py`, `fix_inst.py`, `unpaywall.py`, `oa_fulltext.py`, `oa_fulltext_epmc.py`, `ek_join.py`, `ek_fetch.py`. `ek_join.py` needs the open EurekAlert! metadata dataset (DataverseNL, doi:10.34894/EZO4JE) at `ek_ds/ek2025.zip`. Online sources change over time, so a new harvest will not reproduce the 2026 corpus exactly.

With the raw texts in place, `build_features.py` and `analyse.py` are deterministic (fixed seeds), and repeated runs give identical outputs. Tested with Python 3.13, pandas 3.0, NumPy 2.5, SciPy 1.18 and statsmodels 0.14.

## Licence

Code: MIT. Derived data: CC BY 4.0.

## Citation

See `CITATION.cff`.
