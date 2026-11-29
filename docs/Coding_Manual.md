# Coding manual: validation of the automated classifiers

**Study:** How glioma research press releases describe the evidence: experimental model disclosure, numerical traceability, and readability
**Version:** {{VERSION}}
**Main coder:** Sunisha Pamnani (SP), Department of Neurosurgery, Jena University Hospital
**Second coder:** Nurettin Nusret Curabaz (NNC)
**Study lead and adjudicator:** Aaron Lawson McLean (answers queries, chairs the meetings, decides disagreements that remain after reconciliation, holds the sealed automated labels; does not code)

This manual is reproduced in full in sheet `01_MANUAL` of each workbook, so the workbook is all you need. Read it in full before you start; it takes about 30 minutes.

## 1. Purpose

The study measured properties of 608 glioma research press releases with rule-based text classifiers. The two results that matter most are:

1. **Cohort membership.** Does the source abstract report an outcome measured in living people? Releases without one form the analysis cohort.
2. **Early disclosure.** Does the release name the experimental system (mice, cultured cells, and so on) within the first 60 words of its body?

Your coding is the reference standard for these and the other decisions. You both code the same rows independently. You then reconcile disagreements, the adjudicator decides any that remain, and only after that are the automated answers revealed. The paper will report the human-coded estimates next to the automated ones, with sensitivity, specificity, predictive values and your agreement before reconciliation.

## 2. Roles

| Role | Person | Task |
|---|---|---|
| Main coder (SP) | Sunisha Pamnani | Codes all rows in both workbooks, including all 40 extraction-audit releases |
| Second coder (NNC) | Nurettin Nusret Curabaz | Codes all rows in both workbooks, including the first 20 extraction-audit releases |
| Study lead and adjudicator | Aaron Lawson McLean | Sends the workbooks, answers and logs queries, chairs the calibration and reconciliation meetings, decides disagreements left after reconciliation from the source text only, holds the sealed automated labels and opens them only after adjudication, runs the scoring |

## 3. Sequence

| Step | What happens | Who | File |
|---|---|---|---|
| 1 | Read this manual | SP, NNC | `1_Calibration_...xlsx`, sheet `01_MANUAL` |
| 2 | Code the calibration rows alone (about 2 hours) | SP, NNC | `1_Calibration_...xlsx` |
| 3 | Return the calibration workbook | SP, NNC | email to the study lead |
| 4 | Calibration meeting (about 60 to 90 minutes): discuss calibration rows only; agree rulings | SP, NNC, study lead | |
| 5 | Study lead enters the rulings in the main workbooks and sends them; the manual is then frozen | study lead | `2_Main_Coding_...xlsx`, sheet `04_CALIBRATION_RULINGS` |
| 6 | Main coding alone (about 40 hours), in the order given in section 5 | SP, NNC | `2_Main_Coding_...xlsx` |
| 7 | Return the main workbook | SP, NNC | email to the study lead |
| 8 | Reconciliation meeting: discuss only rows on which you disagree | SP, NNC, study lead | |
| 9 | Adjudication of rows still in disagreement; then the automated labels are unsealed and scored | study lead | |

Do not start the main workbook before the calibration meeting, even if you receive it early.

## 4. Rules

1. **Code alone.** Do not discuss any row of the main workbook with the other coder until both main workbooks have been returned. Disagreements are expected; they are measured, not avoided. Calibration rows are discussed openly at the meeting.
2. **Use only the text in the workbook.** Do not look up the articles, the releases online, or anything else. For the full-text decisions, the article text is in sheet `08_FULLTEXT_DOCUMENTS`.
3. **Code what the text says, not what you know.** If a release describes mouse work without saying so, the model is not named, even if you know the paper.
4. **Answer every yellow cell** with the dropdown lists; scoring matches exact text. If a row cannot be decided, choose `U` (or `cannot_assess`) and give the reason in NOTES.
5. **Ask the study lead, not each other.** Each question and ruling is logged before it is answered and sent to both coders at the same time. A ruling applies from that point; do not change earlier answers unless the ruling says so.
6. **Rulings take precedence.** In the main workbook, the rulings in sheet `04_CALIBRATION_RULINGS` and any later rulings sent by email take precedence over this manual where they differ.
7. **Do not change an answer after the workbook is returned.** Your original answers are kept as submitted; reconciled answers are recorded separately.

## 5. The workbooks

**Calibration workbook** (`1_Calibration_<initials>_<name>.xlsx`)

| Sheet | Rows | Decisions | Time per row |
|---|---|---|---|
| `00_START_HERE` | | Steps for this workbook | |
| `01_MANUAL` | | This manual | |
| `02_DEFINITIONS`, `03_WORKED_EXAMPLES` | | Definitions and examples | |
| `04_CAL_RELEASES` | 8 | R1 to R12 | about 6 min |
| `05_CAL_NUMBERS_ABSTRACT` | 6 | C1 to C5 | about 4 min |
| `06_CAL_NUMBERS_FULLTEXT` | 6 (same numbers) | F1 to F3 | about 6 min |
| `07_CAL_FULLTEXT_DOCUMENTS` | | Full texts for sheet 06 | |
| `08_CAL_EXTRACTION`, `09_CAL_EXTRACTION_ENTRIES` | 2 | E1, E2 and entries | about 6 min |
| `10_LOG` | | Record of each sitting | |

**Main workbook** (`2_Main_Coding_<initials>_<name>.xlsx`), in this order of work and priority:

| Order | Sheet | Rows | Decisions | Time per row | Priority |
|---|---|---|---|---|---|
| | `00_START_HERE`, `01_MANUAL`, `02_DEFINITIONS`, `03_WORKED_EXAMPLES` | | Reference | | |
| | `04_CALIBRATION_RULINGS` | | Rulings agreed at the calibration meeting; read before starting | | |
| 1 | `05_RELEASES` | 215 | R1 to R12 | about 6 min | Highest |
| 2 | `06_NUMBERS_ABSTRACT` | 120 | C1 to C5 | about 4 min | High |
| 3 | `07_NUMBERS_FULLTEXT` with `08_FULLTEXT_DOCUMENTS` | 80 | F1 to F3 | about 6 min | Lower |
| 4 | `09_EXTRACTION` with `10_EXTRACTION_ENTRIES` | SP 40, NNC 20 | E1, E2 and entries | about 6 min | Lower |
| | `11_LOG` | | Record of each sitting | | |

Grey cells contain source text and are read only. Yellow cells are yours. One release row in `05_RELEASES` is shaded purple and flagged `SEEN IN DESIGN` because its text was read while the classifiers were developed; code it normally.

**If time runs short,** finish sheets 05 and 06. The paper's lead result depends on sheet 05. Tell the study lead rather than rushing the later sheets.

**Pace.** Work in sittings of at most 90 minutes and record each sitting in the log sheet. Complete one sheet before starting the next.

**Sampling.** Rows are stratified random samples with known selection probabilities, shuffled so that position carries no information. Some kinds of row are over-represented by design; do not infer anything from how often you answer Y.

## 6. Release decisions (sheets 04_CAL_RELEASES and 05_RELEASES)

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
Type the phrase as written, for example `in mouse models of glioma`. Leave blank if R7 is N.

### R11. Does the release state that further work is needed before clinical use?
**Y**: further studies, trials, testing or validation are needed; something must happen before use in patients; not yet tested in people; "a clinical trial is now under way".
**N**: no such statement. An aspiration alone ("we hope this will lead to new treatments") or institutional boilerplate is N.

### R12. Does the release state any limitation or caveat of the study?
**Y**: a small sample, preliminary findings, an explicit limitation, caution about interpretation, "does not prove", "it is not yet clear whether".
**N**: none. An R11 statement alone does not count.

## 7. Numbers against the abstract (sheets 05_CAL_NUMBERS_ABSTRACT and 06_NUMBERS_ABSTRACT)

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

## 8. Numbers against the full text (sheets 06_CAL_NUMBERS_FULLTEXT and 07_NUMBERS_FULLTEXT)

Each row gives a number, the release sentence and context, and the passages of the article in which a compatible number occurs: the same value or a rounding of it; for percentages, the proportion as a decimal; for durations, the value converted to another unit and written with that unit. The number is marked with 【 】. Passages where it carries the same sign or unit as the release are listed first, and at most 12 are shown; `N_CANDIDATE_PASSAGES` gives the total.

The complete article text is in the full-text documents sheet of the same workbook (`07_CAL_FULLTEXT_DOCUMENTS` or `08_FULLTEXT_DOCUMENTS`). Filter its `ROW_ID` column to the row you are coding (for example F001), or use Find (Ctrl+F or Cmd+F) within that sheet. Each document is split into numbered blocks in reading order. It is the text the classifier used and may contain extraction errors.

### F1. What support does the FULL TEXT give? (same categories as C3)
Start with the candidate passages. If none matches, search the full-text document for derivations, tables or figure legends before choosing `no_support_found`. Numbers in references, affiliations, dates, methods details or figure axis labels are not support. If the text is too corrupted to judge, choose `cannot_assess` and say so in NOTES.

### F2. If `same_number_different_result`: what differs? (as C4)

### F3. Where in the full text?
Passage number `[n]`, or block number, section, table or figure, with a few words quoted.

## 9. Extraction audit (sheets 08_CAL_EXTRACTION and 09_EXTRACTION, with the entries sheets)

This checks what the automated extractor misses, so you list the numbers yourself without seeing what it found. In the main workbook, the main coder codes all 40 releases and the second coder the 20 releases provided in that workbook.

For each release:
1. Read the whole release in `RELEASE_FULL_TEXT`.
2. In the entries sheet, add one row for every study claim (as defined for C1), in the order they appear: `ROW_ID` (from the dropdown), `VALUE_AS_WRITTEN` (for example `40%`, `2 years`, `18 of 45`), `CLAIM_TYPE` (dropdown), `WHAT_IT_DESCRIBES` (a few words: outcome and group) and `QUOTE_FROM_RELEASE` (the phrase containing it).
3. List the same value twice if it describes two different results, for example 40% of mice survived and 40% of tumors shrank.
4. For a ratio such as "18 of 45", enter one row with both numbers.
5. In the extraction sheet, enter the number of claims you listed in `E1_n_study_claims` (0 if none) and set `E2_entries_complete` to Y.

Some releases contain no study claim; that is expected.

## 10. When you are unsure

Choose `U` or `cannot_assess` and explain why in NOTES. If you use these more than about ten times in a sheet, contact the study lead early, because a definition may need a ruling.

## 11. Calibration meeting

The calibration rows come from outside all the samples used to estimate performance. At the meeting you compare your calibration answers, row by row, with the study lead. For each disagreement the group decides whether it was a slip, genuinely ambiguous text (then `U` is correct), or an unclear definition (then a ruling is written). Automated answers are not shown. Rulings are entered in sheet `04_CALIBRATION_RULINGS` of the main workbooks before they are sent, and the manual is frozen from that point.

## 12. Reconciliation and adjudication

1. Save your main workbook with your initials and the date and send it to aaron.lawsonmclean@med.uni-jena.de.
2. The study lead imports both sets of answers, unchanged, into the reconciliation workbook. Agreement is computed at this point, before any discussion.
3. You meet once with the study lead and discuss only the rows on which you disagree. Agreed answers are recorded as consensus. Your original answers are not changed.
4. Rows on which you still disagree are decided by the adjudicator, Aaron Lawson McLean, from the source text, before the automated labels are opened.
5. Only then are the automated labels unsealed and compared with the consensus.

## 13. Contribution

Calibration, independent coding, the extraction audit and the reconciliation meeting are the basis of the coders' contribution statement in the paper. Please record your working time in the log sheet.
