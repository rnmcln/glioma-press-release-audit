# Glioma research press releases: model disclosure, numerical traceability and readability

Analysis code and derived data for an automated content analysis of glioma research press releases indexed by ScienceDaily between 2011 and 2026, linked by DOI to their source publications.

## Summary

**Question.** When a press release describes glioma research, can a non-specialist reader (a) tell what kind of evidence it reports, (b) check its numbers in a source they can obtain, and (c) read that source?

**Data.** 608 release–article pairs (596 unique articles, 287 issuing institutions). Releases came from the ScienceDaily brain-tumour archive (harvested 6 August 2026). Source abstracts came from Europe PMC or Crossref. Full texts came from Europe PMC or open-access locations listed by Unpaywall. A subset was paired one-to-one with the same institution's release on EurekAlert!.

**Measures.**

| Domain | Operational definition |
|---|---|
| Evidence scope | Multi-label rules on the source abstract (living-human, animal, in vitro, ex vivo human tissue, computational). Cohort: no detected living-human outcome (n = 418). |
| Model disclosure | Release names the experimental system (species, cell line, organoid, xenograft, ex vivo tissue). Recorded in nested windows: headline, first sentence, first 60 words (primary), first 100 words, anywhere. Generic stage wording ("preclinical") is recorded separately. |
| Traceability | Quantitative claims (percentages, durations, counts, fold changes, ratios) are matched by value *and* type to the free abstract and, where obtained, the full text. A cross-article negative control estimates the chance-match rate, and a chance-corrected proportion is reported. |
| Readability | Flesch–Kincaid grade (primary), SMOG and Gunning Fog. Dictionary-based syllable counts are used as a sensitivity analysis. |
| Republication | ScienceDaily versus EurekAlert! versions of the same release, compared with exact McNemar tests. |

**Main estimates** (from `results/statistics.json`)

| Quantity | Estimate |
|---|---|
| Cohort releases naming the model in the first 60 words | 17.0% (95% CI 13.6–20.8) |
| Cohort releases naming the model anywhere | 66.5% |
| Claims present in the free abstract, type-matched | 18.2% (15.9–20.6); chance rate 0.9% |
| Abstract-absent claims located in the full text, type-matched | 51.1% (46.7–55.4); chance rate 20.1%; chance-corrected 38.7% |
| Same, value-only matching | 95.4%; chance rate 92.9% |
| Articles with a free full-text rendition | 94.1% |
| Median Flesch–Kincaid grade, release / abstract | 15.0 / 17.2 |
| Model in first 60 words, ScienceDaily vs EurekAlert! (n = 182 pairs) | 20.3% vs 22.5%, P = 0.62 |

Value-only number matching (any number in the source, its percentage transform, or a rounding of it) matched more than 90% of claims to unrelated articles' full texts, so it cannot distinguish an article's own text from noise. The type-matched rule is the primary measure for this reason.

**Validation.** The classifiers are rule-based and frozen. Stratified random samples with known inclusion probabilities (215 releases, 120 claims for the abstract layer, 80 claims for the full-text layer) are being coded independently by two coders. Performance will be estimated on design-weighted counts. `src/validation/` contains the sampling design (`validation_design.py`), the workbook builder (`build_workbooks.py`) and the scorer (`validation_score.py`).

## Repository layout

```
src/
  retrieval/        harvesting and retrieval scripts (network access required)
  textmeasures.py   lexicons, claim extraction, type-matched traceability, readability
  build_features.py derived datasets from the retrieved texts
  analyse.py        all reported statistics -> results/statistics.json
  validation/       sampling design and design-weighted scoring
data/
  derived/          release features, claims, matched pairs, access status, corpus flow
  validation/       validation sample with strata and design weights
results/
  statistics.json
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
