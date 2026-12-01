# Evaluation

This document explains **how** the extractor was evaluated, the **decisions** behind each score, and **what went wrong**. The headline numbers are in the [README](README.md).

## Setup

| | |
|---|---|
| Query | `EEG AND seizure detection` (PubMed, sorted by relevance) |
| Articles retrieved | 20 (all with abstracts) |
| Evaluation sample | 10, drawn at random (`random.seed(42)`) to avoid cherry-picking |
| Model | `llama3.2:3b` via Ollama, temperature 0, JSON schema enforced |
| Ground truth | **The abstract only**, since that is all the model sees |
| Scoring | Each of the 7 fields scored 1 (correct) or 0 (incorrect): 70 judgements in total |
| Evaluators | Scored by me, cross-checked with an LLM-assisted review (Claude); the one disagreement was discussed and resolved |

## Scoring rubric

Rules were fixed **before** scoring and applied identically to every article.

| Situation | Score |
|---|---|
| Correct and captures the essential information | 1 |
| Empty (`null`) **and** the information is not in the abstract | 1 |
| Empty, but the information **is** in the abstract | 0 |
| Value not present in the abstract (invented or computed) | 0 |
| Vague: names the **task** instead of the **measure** (e.g. outcome = "seizure detection") | 0 |
| Confuses the **data or device** with the **method being tested** | 0 |

**`study_type` rule:** a review counts as `systematic_review` only if the abstract describes a search method (databases, inclusion criteria or number of included studies). As a tie-breaker, I checked PubMed's official *Publication Type* for every article.

## Results per article (baseline)

| # | PMID | Title (short) | Score |
|---|---|---|---|
| 1 | 29873833 | Strategies for non-EEG seizure detection… | 5/7 |
| 2 | 40350217 | Updates in Neonatal Seizures | 4/7 |
| 3 | 40456093 | EEG-based seizure onset detection of FLE/TLE using 1DCNN | 4/7 |
| 4 | 38816481 | Predictors of seizure detection… Italian ED | 5/7 |
| 5 | 35158349 | Automatic annotation correction for wearable EEG… | 5/7 |
| 6 | 38328946 | Ambulatory seizure detection | 5/7 |
| 7 | 33049435 | Performance analysis of EEG seizure detection features | 4/7 |
| 8 | 29873826 | Seizure detection using scalp-EEG | 6/7 |
| 9 | 41297117 | EEG in the critical care setting | 7/7 |
| 10 | 35410905 | Seizure detection in continuous inpatient EEG: human vs automated | 5/7 |
| | | **Total** | **50/70 (71%)** |

### Easy vs. hard fields

Many correct `sample_size` and `comparison` values are **correctly empty** (reviews have neither). These are easy wins and inflate the total. On the four "hard" fields (`study_type`, `intervention`, `outcome`, `main_result`), accuracy is **23/40 (58%)**.

## Error analysis

### 1. `study_type` (40%, the weakest field)
- Narrative reviews labelled `systematic_review` (articles 1, 6, 8). The model reacts to the **word** "review", not to the **method**. PubMed lists all three as plain `Review`.
- A narrative review labelled `observational` (article 2).
- A method-evaluation study labelled `observational` (article 7), and a classic diagnostic accuracy study (sensitivity, specificity, PPV and NPV against human review) labelled `other` (article 10).
- The only review the model got right (article 9) literally says *"we conducted a narrative review"*.

### 2. `intervention`: data or device confused with method (60%)
- Article 3: *"scalp EEG signals"*. Those are the **input data**; what was tested is a **parallel 1D-CNN**.
- Article 5: *"wearable EEG devices"*. What was tested is an **automatic annotation-correction method**.
- Articles 2 and 7: left empty although an intervention is described (phenobarbital/cvEEG; the proposed BBDI feature).
- PICO was designed for clinical trials, so it fits algorithm-development papers poorly. This is a limitation of the schema as much as of the model.

### 3. `outcome`: task instead of metrics (70%)
- Articles 3 and 7: *"seizure detection"*, while the abstracts report sensitivity, false detection rate, latency, specificity and AUC.
- Article 2: *"seizure etiology and severity"*. These are **prognostic factors**, not outcomes.

### 4. `main_result`: the most clinically dangerous errors (60%)
- **Over-generalisation (article 6):** *"Wearable sensors and EEG can reliably detect seizures with high sensitivity (>90%)"*. The abstract restricts the >90% to **generalised tonic-clonic seizures** detected by wrist sensors, and states that **no solution yet exists for focal seizures**. A reader would come away with the wrong clinical message.
- **Computed number not in the text (article 4):** *"EmEEG detected seizures in 8.45% of cases"*. 8.45% appears nowhere; the model **added** 5.40% + 3.05% and omitted a third category (3.74%).
- **Introduction context taken as the finding (article 1):** *"may reduce SUDEP risks"* is background, not the review's conclusion.
- **No numbers although requested (article 3):** a correct summary, but the prompt explicitly asked for numbers.

### 5. `sample_size`: thousands separator (90%)
- Article 10: the abstract says **"7,924 EEG records"** and the model returned **`7`**: it stopped at the comma. A plausible-looking, silently wrong integer is the worst kind of error for downstream analysis.

### 6. `population`: assumed diagnosis (90%)
- Article 4: *"admitted patients with epilepsy"*. The study included **all emergency-department patients who had an EEG**; the epilepsy diagnosis was assumed, not stated.

## Hard calls

These are cases where a reasonable evaluator could score differently.

| Article | Field | Decision | Reasoning |
|---|---|---|---|
| 1 | outcome | 1 | Lists the signals analysed (accelerometry, EDA, HR, PGES, ventilation). All are in the abstract and are what the review examines |
| 1 | main_result | 0 | Initially scored 1, then changed: the sentence comes from the introduction, not the conclusion |
| 2 | intervention | 0 | Broad review, but phenobarbital and cvEEG are explicitly discussed, so an empty value loses information |
| 3 | study_type | 1 | `diagnostic_accuracy` is defensible (it evaluates sensitivity and specificity); `other` would also be acceptable |
| 3 | comparison | 1 | Compares strategies and patient groups, not an alternative method, so empty is acceptable |
| 3 | main_result | 0 | Correct, but without the numbers the prompt asked for |
| 5 | comparison | 0 | Captured half the comparison (original vEEG annotations), missed visual correction, and described it as a device |
| 9 | main_result | 1 | A real key finding, though narrower than the abstract's overall message |

## Limitations

- **Small sample:** 10 articles, 70 judgements. Differences of ±10% between fields are not statistically meaningful.
- **Single topic:** results may differ in other domains (e.g. drug trials, where PICO fits better).
- **Evaluator independence:** one human evaluator, cross-checked with an LLM-assisted review. A proper study would use two independent human raters and report agreement (e.g. Cohen's kappa).
- **Abstract-only ground truth:** information present only in the full text is outside the scope.
- **Small model:** `llama3.2:3b` was chosen for local, free, private inference. Larger models will likely perform better.

## Iteration 1: `study_type` from PubMed metadata

### Hypothesis
The model labels study types from **words** ("review") rather than **methods**. PubMed already stores a human-curated *Publication Type* for each article. Using it should fix most `study_type` errors without touching the other fields.

Publication Types of the 10 evaluated articles, checked **before** the change:

| Articles | PubMed Publication Type | Baseline LLM answer |
|---|---|---|
| 1, 6, 8 | Review | `systematic_review` ✗ |
| 2 | Review | `observational` ✗ |
| 9 | Review | `narrative_review` ✓ |
| 3, 4, 5, 7, 10 | Journal Article only | (unchanged, LLM decides) |

Prediction: `study_type` 4/10 → 8/10.

### Change
- `pubmed.py` stores the `PublicationType` list.
- `extractor.py`: `study_type_from_pubmed()` maps, in order of specificity, `Meta-Analysis` → `meta_analysis`, `Systematic Review` → `systematic_review`, `Randomized Controlled Trial` → `RCT`, `Observational Study` → `observational`, `Review` → `narrative_review`. If none match, the LLM's answer is kept. A new column `study_type_source` records the source (`pubmed` / `llm`).

### Measurement procedure
`reevaluate.py` re-downloads the **same 10 PMIDs**, runs the new extractor and compares each field with the baseline:
- same value → baseline score carried over (the same text deserves the same score);
- different value → left blank and re-scored by hand.

6 of 70 values changed. All 6 were re-scored using the same rubric.

### Results

| Article | Field | Baseline → Iteration 1 | Score |
|---|---|---|---|
| 1 | study_type | systematic_review → narrative_review | 0 → **1** |
| 2 | study_type | observational → narrative_review | 0 → **1** |
| 6 | study_type | systematic_review → narrative_review | 0 → **1** |
| 8 | study_type | systematic_review → narrative_review | 0 → **1** |
| 5 | population | "individuals with epilepsy" → "patients with epilepsy" | 1 → **1** |
| 10 | main_result | reworded (see below) | 1 → **0** |

Per-article scores after iteration 1: 6, 5, 4, 5, 5, 6, 4, 7, 7, 4 = **53/70 (76%)**. `study_type` went from **40% to 80%**, matching the prediction exactly; hard fields went from 58% to 65%.

### Unexpected finding: temperature 0 is not fully deterministic
Two fields that the change does not touch (`population` of article 5, `main_result` of article 10) were reworded between runs. Small floating-point differences on the GPU can flip which token is most likely, and once one token differs, the rest of the sentence follows a different path.

Article 10 shows why this matters:
- **Baseline:** *"low accuracy for individual seizures, but high accuracy for entire EEG records, suggesting its utility in triaging low-risk EEGs."*
- **Iteration 1:** *"low accuracy for individual seizures, but high accuracy for entire records, especially for low-risk EEGs."*
- **Abstract:** at record level, sensitivity 0.91 and NPV 0.97, but **PPV 0.08**. The authors conclude the software *cannot accurately identify records that contain seizures*; its value is in **triaging** low-risk EEGs (an absence of detections is reliable).

The new sentence loses the triage conclusion and claims high accuracy, so it was scored 0. **Hard call:** the baseline sentence also says "high accuracy", and in hindsight its score of 1 was generous. It was kept unchanged so that the baseline stays as originally scored. Under a stricter reading the baseline would be 49/70, and iteration 1 would still be +4.

### Lessons
1. **Use structured data before asking an LLM.** The biggest single gain came from not using the model for that decision.
2. **Compare on the same sample.** Re-running the full pipeline could return different articles, since PubMed relevance changes over time.
3. **Re-score every changed value, even ones you didn't mean to change.** Run-to-run variation can silently make a correct answer wrong.
4. The remaining `study_type` errors (articles 7 and 10) are tagged only `Journal Article`, so further gains need a better prompt or model.

## Planned improvements

Each change will be measured on the same evaluation procedure and reported in the README.

| Problem | Proposed fix |
|---|---|
| ~~`study_type`~~ | ✅ Done in iteration 1 (40% → 80%) |
| `outcome` | Prompt: *"list the specific metrics measured (e.g. sensitivity, AUC)"* |
| `sample_size` | Post-check that the extracted number appears in the abstract; handle thousands separators |
| `main_result` | Ask for the conclusion **from the results/conclusion section**, verbatim numbers only |
| `intervention` | Clarify in the prompt: *"the method, algorithm or treatment being tested, not the input data"* |
