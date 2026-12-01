# PubMed PICO Extractor

Extracts structured **PICO** information (Population, Intervention, Comparison, Outcome) from PubMed abstracts using a **local LLM** (Llama 3.2 3B via Ollama), then **evaluates the extraction manually** against the source text.

> Project 1 of my AI engineering learning path, coming from a biomedical engineering background. The point isn't only to get an LLM to extract data, but to **measure how well it does it** and understand **where and why it fails**.

## What it does

```
search term ──► PubMed E-utilities ──► abstracts ──► LLM + JSON schema ──► PICO fields ──► CSV / Excel
                (esearch + efetch)                    (Ollama, temp 0)                        │
                                                                                              ▼
                                                                         manual evaluation (accuracy per field)
```

| File | Role |
|---|---|
| `pubmed.py` | Searches PubMed and downloads titles and abstracts (no LLM) |
| `extrator.py` | Sends each abstract to the LLM with a strict JSON schema and cleans the output |
| `main.py` | Runs the pipeline and writes `dados/resultados.csv/.xlsx` plus a random evaluation sample |
| `avaliar.py` | Reads the manually scored sample and reports accuracy per field |
| `reavaliar.py` | Re-runs the current extractor on the **same** evaluated articles; carries over scores for unchanged values so only changed values need re-scoring |

Extracted fields: `study_type`, `population`, `sample_size`, `intervention`, `comparison`, `outcome`, `main_result`.

## Results

Query `EEG AND seizure detection`: 20 abstracts, extracted in about 70 s on an RTX 3060 laptop GPU. **10 randomly sampled articles** were scored field by field (70 judgements) against the abstract.

| Field | Baseline (LLM only) | Iteration 1 (+ PubMed metadata) |
|---|---|---|
| study_type | 4/10 (40%) | **8/10 (80%)** |
| population | 9/10 (90%) | 9/10 (90%) |
| sample_size | 9/10 (90%) | 9/10 (90%) |
| intervention | 6/10 (60%) | 6/10 (60%) |
| comparison | 9/10 (90%) | 9/10 (90%) |
| outcome | 7/10 (70%) | 7/10 (70%) |
| main_result | 6/10 (60%) | 5/10 (50%) * |
| **Total** | **50/70 (71%)** | **53/70 (76%)** |
| Hard fields only | 23/40 (58%) | 26/40 (65%) |

\* Not caused by the change: at temperature 0 the model still reworded one answer between runs, and the new wording was wrong (see below).

Many of the high scores come from fields that are **correctly empty** (reviews have no sample size or comparison), so the "hard fields" row (`study_type`, `intervention`, `outcome`, `main_result`) is the more honest number.

Full rubric, per-article scores, hard calls and limitations are in **[EVALUATION.md](EVALUATION.md)**.

## Iteration 1: don't ask the LLM what the metadata already knows

**Change → measure → compare.** `study_type` was the weakest field (40%): the model labelled narrative reviews `systematic_review` because they contain the word "review". PubMed already classifies every article (*Publication Type*, assigned by NLM indexers), so the extractor became **hybrid**:

- PubMed says `Meta-Analysis`, `Systematic Review`, `Randomized Controlled Trial`, `Observational Study` or `Review` → use it;
- PubMed only says `Journal Article` → keep the LLM's answer.

Measured on the **same 10 articles** (`reavaliar.py`): 4 `study_type` errors fixed, none introduced. **40% → 80%.**

Two unexpected findings:
- **Temperature 0 is not fully deterministic.** Two fields I did not touch changed wording between runs (GPU floating-point effects). One was harmless; the other flipped the meaning of a result (*"high accuracy for entire records"*, while the abstract reports a record-level PPV of 0.08). This is why a fixed sample and re-scoring of every changed value matter.
- **The rest of the gain has to come from the prompt or the model**: the remaining `study_type` errors are articles PubMed only tags as `Journal Article`.

## What went wrong (the interesting part)

| Error | Example |
|---|---|
| **Reacts to words, not methods** | Narrative reviews labelled `systematic_review` because they contain "we review" (3 of 4 reviews) |
| **Data confused with method** | Intervention = *"scalp EEG signals"* instead of the 1D-CNN that was actually tested |
| **Task instead of metric** | Outcome = *"seizure detection"* instead of sensitivity / FDR / AUC |
| **Clinically dangerous over-generalisation** | *"Wearable sensors **and EEG** detect seizures with >90% sensitivity"*: the abstract limits this to tonic-clonic seizures and says focal seizures remain unsolved |
| **Numbers not in the text** | *"Detected seizures in 8.45%"*: the model added two percentages itself and dropped a third |
| **Silent number corruption** | *"7,924 EEG records"* → `sample_size: 7` (stopped at the thousands separator) |

**Takeaway:** the JSON is always valid and *looks* right. None of these errors would be caught without reading the source. Structured output guarantees **format**, not **truth**.

## Design decisions

| Decision | Why |
|---|---|
| **JSON schema enforced** (`format`) | Guarantees valid, machine-readable output, not just "please answer in JSON" |
| **Nullable fields** (`["string", "null"]`) | Without `null` the model is forced to invent. I reproduced this: a required heart-rate field missing from the text came back as a made-up `100` |
| **Clean `"null"` strings in code** | Small models sometimes write the *text* `"null"`; the schema allows it, so the code normalises it |
| **Temperature 0** | Extraction should be deterministic and reproducible |
| **Prompt in English** | Abstracts are in English, and English uses fewer tokens and is understood better by the model |
| **Local model** | Free, private (relevant for health data), no API key |
| **Random evaluation sample, fixed seed** | Avoids cherry-picking easy cases; reproducible |
| **Excel output for humans, CSV for code** | Opening a CSV in Excel depends on regional settings and broke multi-line abstracts |
| **Metadata before LLM** (`study_type`) | Structured data curated by humans beats a 3B model guessing from text; the LLM is the fallback |
| **Re-evaluate on the same sample** | PubMed relevance ranking changes over time; comparing two different samples would prove nothing |
| **Never overwrite an existing evaluation** | Re-running writes a new timestamped sample file, so manual scores are never lost |

## How to run

Requirements: Python 3.10+, [Ollama](https://ollama.com) running locally.

```bash
pip install -r requirements.txt
ollama pull llama3.2:3b
python main.py                      # retrieve + extract -> dados/
# open dados/para_avaliar.xlsx and fill the yellow ok_* columns with 1/0
python avaliar.py                   # accuracy per field

# after changing the code: same articles, only changed values left blank
python reavaliar.py iter2           # -> dados/para_avaliar_iter2.xlsx
python avaliar.py para_avaliar_iter2.xlsx
```

Change the topic in `main.py` (`TEMA`); PubMed search syntax is supported.

## Next steps

Planned improvements, each to be **measured with the same evaluation**:
- ~~`study_type` from PubMed's *Publication Type* metadata~~ ✅ done (iteration 1)
- prompt asking for **specific metrics** in `outcome`
- automatic check that numbers (e.g. `sample_size`) actually appear in the abstract
- compare against a larger model on the same sample

*Code comments are in Portuguese (written while learning); documentation is in English.*
