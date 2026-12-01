"""Extract PICO fields from an abstract with a local LLM (Ollama) and a JSON schema."""

import json

import requests

OLLAMA_URL = "http://localhost:11434/api/chat"
MODEL = "llama3.2:3b"

STUDY_TYPES = ["RCT", "observational", "diagnostic_accuracy", "systematic_review",
               "meta_analysis", "narrative_review", "other"]

# Nullable fields: without null the model is forced to invent missing values.
SCHEMA = {
    "type": "object",
    "properties": {
        "study_type": {"type": "string", "enum": STUDY_TYPES},
        "population": {"type": ["string", "null"]},
        "sample_size": {"type": ["integer", "null"]},
        "intervention": {"type": ["string", "null"]},
        "comparison": {"type": ["string", "null"]},
        "outcome": {"type": ["string", "null"]},
        "main_result": {"type": ["string", "null"]},
    },
    "required": ["study_type", "population", "sample_size", "intervention",
                 "comparison", "outcome", "main_result"],
}

SYSTEM_PROMPT = """You extract PICO information from biomedical abstracts.
Rules:
- Use ONLY information written in the abstract. Never invent.
- If a field is not mentioned, use null.
- population: who was studied (short phrase).
- sample_size: total number of participants as an integer, or null.
- intervention: what was tested (device, drug, method).
- comparison: what it was compared against, or null if there is no comparison.
- outcome: what was measured.
- main_result: the key finding in one sentence, with numbers if given.
- Keep each field short (under 25 words)."""

EMPTY_VALUES = {"null", "none", "n/a", "na", "not mentioned", "not reported", ""}

# PubMed Publication Type -> our study type, most specific first
# (a meta-analysis is usually also tagged "Review").
PUBMED_TYPE_MAP = [
    ("Meta-Analysis", "meta_analysis"),
    ("Systematic Review", "systematic_review"),
    ("Randomized Controlled Trial", "RCT"),
    ("Observational Study", "observational"),
    ("Review", "narrative_review"),
]


def extract_pico(abstract):
    """Ask the LLM for the PICO fields of one abstract."""
    r = requests.post(
        OLLAMA_URL,
        json={
            "model": MODEL,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": f'Abstract:\n"""\n{abstract}\n"""'},
            ],
            "format": SCHEMA,
            "stream": False,
            "options": {"temperature": 0},
        },
        timeout=300,
    )
    r.raise_for_status()
    return clean(json.loads(r.json()["message"]["content"]))


def clean(data):
    """Turn placeholder strings such as "null" or "n/a" into real None values.
    The schema accepts them as valid strings, so they must be fixed in code."""
    for field, value in data.items():
        if isinstance(value, str) and value.strip().lower() in EMPTY_VALUES:
            data[field] = None
    return data


def study_type_from_pubmed(publication_types):
    """Return the study type given by PubMed metadata, or None if it is not specific."""
    for pubmed_type, study_type in PUBMED_TYPE_MAP:
        if pubmed_type in publication_types:
            return study_type
    return None


def extract(article):
    """Full extractor: LLM for all fields, study_type overridden by PubMed when available."""
    pico = extract_pico(article["abstract"])
    study_type = study_type_from_pubmed(article.get("publication_types", []))
    if study_type:
        pico["study_type"] = study_type
    pico["study_type_source"] = "pubmed" if study_type else "llm"
    return pico


if __name__ == "__main__":
    example = ("BACKGROUND: Smartwatches can detect irregular pulse. METHODS: 419,297 "
               "participants used a smartwatch app; those notified of an irregular pulse "
               "received an ECG patch. RESULTS: 0.52% received notifications; the positive "
               "predictive value was 0.84.")
    print(json.dumps(extract_pico(example), indent=2, ensure_ascii=False))
