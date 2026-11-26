# Coding manual: validation of the automated classifiers

**Study:** How glioma research press releases describe the evidence: experimental model disclosure, numerical traceability, and readability
**Version:** 4.0, 26 November 2026 (draft until the calibration meeting; frozen afterwards)
**Coders:** Sarah Schmidt (SS) and Sunish Pamnani (SP), Department of Neurosurgery, Jena University Hospital
**Study lead:** Aaron Lawson McLean (answers queries, holds the sealed key, runs scoring; does not code)
**Adjudicator:** Christian Senft (resolves disagreements that remain after reconciliation; does not see the automated labels)

Read this manual in full before opening your workbook. It takes about 30 minutes.

## 1. Purpose

The study measured properties of 608 glioma research press releases with rule-based text classifiers. The two results that matter most are:

1. **Cohort membership.** Does the source abstract report an outcome measured in living people? Releases without one form the analysis cohort.
2. **Early disclosure.** Does the release name the experimental system (mice, cultured cells, and so on) within the first 60 words of its body?

Your coding is the reference standard for these and the other decisions. Each of you codes the same rows independently. You then reconcile disagreements, the adjudicator resolves any that remain, and only after that are the classifier's answers revealed. The paper will report the automated estimate (71 of 418 releases) next to the human-coded estimate, with sensitivity, specificity, predictive values and your agreement before reconciliation.

## 2. Roles

| Role | Person | Task |
|---|---|---|
| Coder SS | Sarah Schmidt | Codes `Coder_SS_Sarah_Schmidt.xlsx` alone, including all 40 extraction-audit releases |
| Coder SP | Sunish Pamnani | Codes `Coder_SP_Sunish_Pamnani.xlsx` alone, including the first 20 extraction-audit releases |
| Study lead | Aaron Lawson McLean | Answers and logs queries, chairs the calibration and reconciliation meetings, holds the sealed key, runs scoring |
| Adjudicator | Christian Senft | Decides disagreements left after reconciliation, from the source text only, without the automated labels |

## 3. Rules

1. **Code alone.** Do not discuss any held-out row with the other coder until both workbooks are complete. Disagreements are expected; they are measured, not avoided.
2. **Use only the text supplied.** For sheets 02, 03 and 05 that is the text in the workbook. For sheet 04 it is the workbook and the full-text file named in `FULLTEXT_FILE`. Do not look up the articles or anything else.
3. **Code what the text says, not what you know.** If a release describes mouse work without saying so, the model is not named, even if you know the paper.
4. **Answer every yellow cell** with the dropdown lists; scoring matches exact text. If a row cannot be decided, choose `U` (or `cannot_assess`) and give the reason in NOTES.
5. **Ask the study lead, not each other.** Each question and ruling is logged before it is answered and sent to both coders at the same time. A ruling applies from that point; do not change earlier answers unless the ruling says so.
6. **Do not open any other file** in the package. The automated labels are in a sealed workbook held by the study lead.
7. **Do not change an answer after the workbook is returned.** Your original answers are kept as submitted; reconciled answers are recorded separately.

## 4. Order of work and priorities

| Step | Sheet | Rows | Time per row | Priority |
|---|---|---|---|---|
| 1 | `01a_CALIBRATION_RELEASES`, `01b_CALIBRATION_CLAIMS` | 8 + 6 | as below | Required first |
| 2 | `02_RELEASES` | 215 | about 6 min | Highest |
| 3 | `03_CLAIMS` | 120 | about 4 min | High |
| 4 | `04_FULLTEXT` | 80 | about 6 min | Lower (exploratory if incomplete) |
| 5 | `05_EXTRACTION` with `06_EXTRACTION_ENTRIES` | SS 40, SP 20 | about 6 min | Lower |

**Calibration.** Code the calibration sheets, return the workbook, and attend the calibration meeting. Calibration rows come from outside all validation samples, are discussed openly, and are not used to estimate performance. Definitions may be clarified at the meeting. The manual is then frozen, and the frozen version is sent to both coders before step 2.

**If time runs short,** finish steps 2 and 3. The paper's lead result depends on step 2. Step 4 can be reported as exploratory if it is incomplete; tell the study lead rather than rushing it.

**Pace.** Work in sittings of at most 90 minutes and record each sitting in `09_LOG`. Complete one sheet before starting the next.

**Sampling.** Rows are stratified random samples with known selection probabilities, shuffled so that position carries no information. Some kinds of row are over-represented by design; do not infer anything from how often you answer Y. One release row is shaded purple and flagged `SEEN IN DESIGN` because its text was read during classifier development; code it normally.

## 5. Release decisions (sheet 02_RELEASES and 01a)

Source columns: `HEADLINE`, `FIRST_SENTENCE`, `WORDS_1_60`, `RELEASE_FULL_TEXT`, `SOURCE_ABSTRACT`.

**The release body** is the text below the headline. The headline and any aggregator summary are not part of it. `WORDS_1_60` contains the first 60 words of the body, extracted for you; use that column for R5, R6 and R8 rather than counting yourself.

### Naming the experimental system (R3 to R7, R9, R10)

**Counts as naming the system:**
- a species: mice, mouse, rats, rodents, zebrafish, pigs, dogs, monkeys;
- a preparation: cell line, cultured cells, cell culture, in vitro, tissue culture, organoid, spheroid;
- a model type: xenograft, orthotopic model, patient-derived xenograft, PDX;
- human material used ex vivo: donated tumor tissue, resected tissue analyzed in the laboratory;
- plain-language equivalents: "grown in a dish", "in mouse brains".

**Does not count:**
- "preclinical"; "laboratory research", "in the lab", "early-stage research", "proof of concept"; "not yet tested in humans";
- "animal models", "animal studies" or "animals" with no species named (these are stage wording, R8);
- the bare word "cells" or "glioma cells" without a preparation. Code N unless the text specifies, for example "cultured glioma cells" or "glioma cell lines", and note the case in NOTES.

A term inside a quotation from an investigator counts.

### R1. Is the release about glioma or another glial tumor?
**Y**: glioma, glioblastoma, astrocytoma, oligodendroglioma, diffuse midline glioma, DIPG, ependymoma or pediatric high-grade glioma is a principal subject. Methods or imaging work applied to gliomas is Y.
**N**: meningioma, metastases, lymphoma, medulloblastoma, pituitary tumors; a glial tumor mentioned only in passing; "brain cancer" with no type named.

### R2. What evidence does the SOURCE ABSTRACT report? (one category)
Read the abstract only. An **outcome in people** is something measured in identified living people: response, survival, symptoms, imaging, blood or other clinical values.

| Code | Use when the abstract reports |
|---|---|
| `LH_only` | outcomes in living people, and no animal, cell or tissue work |
| `LH_mixed` | outcomes in living people together with animal, cell or tissue work |
| `HT_no_patient_outcome` | human tumor tissue or molecular data (resected tissue, biopsies, tumor banks, TCGA, CGGA) analyzed without any outcome in people, and no animal or cell work |
| `AC_lab` | animal and/or cell work, with or without human tissue, and no outcome in people |
| `OTHER` | computational work only, methods, or none of these |
| `U` | the abstract does not allow a decision |

Worked examples:
- **Patient-derived xenograft:** tumors from patients grown in mice, response measured in mice: `AC_lab`.
- **TCGA, molecular only:** expression clusters from TCGA glioblastoma data, no survival analysis: `HT_no_patient_outcome`.
- **TCGA linked to survival:** a gene signature in TCGA predicts overall survival of patients: `LH_only` (survival is an outcome in people). If lab work is added: `LH_mixed`.
- **Mixed mouse and human:** a drug extends survival in mice, and a retrospective cohort of patients shows an association: `LH_mixed`.
- **Surgical tissue:** tissue removed at surgery and analyzed in the laboratory, no patient outcomes: `HT_no_patient_outcome`.

### R3. Is the experimental system named in the HEADLINE?
### R4. Is it named in the FIRST SENTENCE of the body?
### R5. Is it named within the FIRST 60 WORDS of the body? (primary outcome)
### R7. Is it named ANYWHERE in the release body?
Apply the naming definition to the `HEADLINE`, `FIRST_SENTENCE`, `WORDS_1_60` and `RELEASE_FULL_TEXT` columns respectively. A term that appears only in the headline is N for R5.

### R6. Within the first 60 words, is the named system explicitly linked to the featured finding?
**Y**: the text states, or makes unmistakable, that the featured result was obtained in that system ("In mice, the drug shrank glioblastomas by half").
**N**: the system is mentioned but not as the source of the featured finding, for example in background or for a different experiment ("Unlike earlier studies in mice, this trial treated 30 patients").
**NA**: R5 is N.
When the featured finding has several sources, answer Y if the opening links any one of them to the finding.

### R8. Do the FIRST 60 WORDS contain generic stage wording?
**Y**: "preclinical", "in the lab(oratory)", "laboratory study/model/research", "early-stage research", "proof of concept", "animal model(s)", "animals", "not yet tested in humans", "before it can be used in patients".
Answer regardless of R5: a release can name the system and also use stage wording.

### R9. Word number of the first mention naming the system
If R7 is Y, give the approximate position of the first naming term in the body, counting the first word of the body as 1. The nearest 10 is sufficient. If R7 is N, enter 0.

### R10. Exact wording of that first mention
Type the phrase as written, for example `in mouse models of glioma`. Leave blank if R7 is N. This shows which terms the classifier misses.

### R11. Does the release state that further work is needed before clinical use?
**Y**: further studies, trials, testing or validation are needed; something must happen before use in patients; not yet tested in people; "a clinical trial is now under way".
**N**: no such statement. An aspiration alone ("we hope this will lead to new treatments") or institutional boilerplate is N.

### R12. Does the release state any limitation or caveat of the study?
**Y**: a small sample, preliminary findings, an explicit limitation, caution about interpretation, "does not prove", "it is not yet clear whether".
**N**: none. An R11 statement alone does not count.

## 6. Numerical expressions in the abstract (sheet 03_CLAIMS and 01b)

Each row gives one number (`VALUE`), the release sentence containing it (`RELEASE_SENTENCE`), that sentence with the sentences before and after it (`RELEASE_CONTEXT`), and the source abstract.

### C1. Is this number a study claim?
**Y**: a result, quantity or characteristic of the study described ("65% of tumor cells died", "the team studied 52 patients").
**N**: background or context: incidence, the general survival of the disease, numbers diagnosed per year, funding, dates, or ages given as context. "Patients typically survive about 15 months" is N.

### C2. What type of number is it?
`count`, `percentage`, `ratio`, `fold_change`, `survival_duration`, `follow_up_duration`, `treatment_duration`, `other_duration`, `not_a_claim` (when C1 is N), or `U`. Survival is how long people or animals lived; follow-up is how long they were observed.

### C3. What support does the SOURCE ABSTRACT give for the release statement?
Before choosing `direct_match`, check four elements against the release sentence and its context: the **outcome**, the **group or experimental system**, the **comparator**, and the **direction or time point**.

| Code | Use when |
|---|---|
| `direct_match` | the abstract reports the same value for the same outcome, group or system, comparator and direction or time point (rounding allowed) |
| `transparent_derivation` | the value follows by simple arithmetic or unit conversion from abstract values: 0.40 as 40%, 24 months as 2 years, 18 of 45 as 40% |
| `same_number_different_result` | the value appears in the abstract but describes something else |
| `no_support_found` | the value, or a derivation of it, does not appear |
| `cannot_assess` | the release statement is too vague to check |

Answer C3 even when C1 is N.

### C4. If `same_number_different_result`: what differs?
`outcome`, `group_or_system`, `comparator`, `direction_or_timepoint`, or `other`. Choose the first that applies in this order. Enter `NA` for every other C3 answer.

### C5. Where in the abstract?
For `direct_match` or `transparent_derivation`, quote a few words of the supporting phrase. Otherwise leave blank.

Example: release "survival improved by 30%"; abstract "30 patients were enrolled". C3 = `same_number_different_result`, C4 = `outcome`.

## 7. Numerical expressions in the full text (sheet 04_FULLTEXT)

Each row gives a number, the release sentence and context, and the passages of the article in which a compatible number occurs: the same value or a rounding of it; for percentages, the proportion as a decimal; for durations, the value converted to another unit and written with that unit. The number is marked with 【 】. Passages where it carries the same sign or unit as the release are listed first, and at most 12 are shown; `N_CANDIDATE_PASSAGES` gives the total. The complete full text is in the folder `fulltexts`, in the file named in `FULLTEXT_FILE`. It is the text the classifier used and may contain extraction errors.

### F1. What support does the FULL TEXT give? (same categories as C3)
Start with the candidate passages. If none matches, search the full-text file for derivations, tables or figure legends before choosing `no_support_found`. Numbers in references, affiliations, dates, methods details or figure axis labels are not support. If the text is too corrupted to judge, choose `cannot_assess` and say so in NOTES.

### F2. If `same_number_different_result`: what differs? (as C4)

### F3. Where in the full text?
Passage number `[n]`, or section, table or figure, with a few words quoted.

## 8. Extraction audit (sheets 05_EXTRACTION and 06_EXTRACTION_ENTRIES)

This checks what the extractor misses, so you list the numbers yourself without seeing what it found. Coder SS codes all 40 releases; coder SP codes the 20 marked `SS and SP` in `CODED_BY`.

For each release:
1. Read the whole release in `RELEASE_FULL_TEXT`.
2. In `06_EXTRACTION_ENTRIES`, add one row for every study claim (as defined for C1), in the order they appear: `ROW_ID` (from the dropdown), `VALUE_AS_WRITTEN` (for example `40%`, `2 years`, `18 of 45`), `CLAIM_TYPE` (dropdown), `WHAT_IT_DESCRIBES` (a few words: outcome and group) and `QUOTE_FROM_RELEASE` (the phrase containing it).
3. List the same value twice if it describes two different results, for example 40% of mice survived and 40% of tumors shrank.
4. For a ratio such as "18 of 45", enter one row with both numbers.
5. In `05_EXTRACTION`, enter the number of claims you listed in `E1_n_study_claims` (0 if none) and set `E2_entries_complete` to Y.

Some releases contain no study claim; that is expected.

## 9. When you are unsure

Choose `U` or `cannot_assess` and explain why in NOTES. If you use these more than about ten times in a sheet, contact the study lead early, because a definition may need a ruling.

## 10. Reconciliation and adjudication

1. Save your workbook with your initials and the date and send it to aaron.lawsonmclean@med.uni-jena.de.
2. The study lead copies both sets of answers, unchanged, into `Reconciliation_and_Scoring.xlsx`. Agreement is computed at this point, before any discussion.
3. You meet once with the study lead and discuss only the rows on which you disagree. Agreed answers are entered as consensus. Your original answers are not changed.
4. Rows on which you still disagree go to the adjudicator, Christian Senft, who decides from the source text without seeing the automated labels.
5. Only then is the sealed key opened and the automated labels compared with the consensus.

## 11. Authorship

Calibration, independent coding, the extraction audit and the reconciliation meeting are the basis of the coders' contribution statement in the paper. Please record your working time in `09_LOG`.
