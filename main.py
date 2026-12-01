"""Pipeline: search PubMed -> extract PICO with the LLM -> save results -> draw an evaluation sample.

Usage:  python main.py
Then fill the yellow ok_* columns of data/eval_sample.xlsx with 1/0 and run evaluate.py.
"""

import csv
import random
import time
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from extractor import extract
from pubmed import fetch_articles, search

TOPIC = "EEG AND seizure detection"  # any PubMed query
N_ARTICLES = 20
N_EVAL = 10
DATA_DIR = Path(__file__).parent / "data"

PICO_FIELDS = ["study_type", "population", "sample_size", "intervention",
               "comparison", "outcome", "main_result"]


def save_csv(path, rows, columns):
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=columns, delimiter=";", extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def save_excel(path, rows, columns):
    """Excel for humans: wrapped text, bold header, yellow ok_* columns to fill in."""
    wb = Workbook()
    ws = wb.active
    ws.append(columns)
    for row in rows:
        ws.append([row.get(c) for c in columns])

    widths = {"pmid": 11, "link": 14, "title": 40, "abstract": 100}
    yellow = PatternFill("solid", fgColor="FFF2CC")
    for i, name in enumerate(columns, 1):
        letter = get_column_letter(i)
        ws.column_dimensions[letter].width = widths.get(name, 8 if name.startswith("ok_") else 30)
        ws[f"{letter}1"].font = Font(bold=True)
        if name.startswith("ok_"):
            for cell in ws[letter]:
                cell.fill = yellow

    for row in ws.iter_rows(min_row=2):
        for cell in row:
            cell.alignment = Alignment(wrap_text=True, vertical="top")
    ws.freeze_panes = "B2"
    wb.save(path)


def eval_columns(extra=()):
    """Each PICO field followed by its ok_ column, for side-by-side scoring."""
    paired = [x for f in PICO_FIELDS for x in (f, f"ok_{f}")]
    return ["pmid", "link", "title"] + paired + list(extra) + ["abstract"]


def main():
    DATA_DIR.mkdir(exist_ok=True)

    print(f"Searching PubMed: '{TOPIC}'...")
    articles = fetch_articles(search(TOPIC, N_ARTICLES))
    print(f"{len(articles)} articles with an abstract.\n")

    results = []
    start = time.time()
    for i, art in enumerate(articles, 1):
        print(f"[{i}/{len(articles)}] {art['title'][:70]}...")
        try:
            pico = extract(art)
        except Exception as error:  # one failed article should not stop the run
            print(f"   ERROR: {error}")
            pico = {f: None for f in PICO_FIELDS}
        results.append({
            "pmid": art["pmid"],
            "link": f"https://pubmed.ncbi.nlm.nih.gov/{art['pmid']}/",
            "title": art["title"],
            "year": art["year"],
            **pico,
            "abstract": art["abstract"],
        })
    print(f"\nExtraction took {time.time() - start:.0f} s.")

    columns = ["pmid", "link", "title", "year"] + PICO_FIELDS + ["study_type_source", "abstract"]
    save_csv(DATA_DIR / "results.csv", results, columns)
    save_excel(DATA_DIR / "results.xlsx", results, columns)

    # Random sample with a fixed seed: no cherry-picking, and reproducible.
    random.seed(42)
    sample = random.sample(results, min(N_EVAL, len(results)))
    for row in sample:
        for f in PICO_FIELDS:
            row[f"ok_{f}"] = ""

    # Never overwrite an existing (possibly already scored) evaluation file.
    target = DATA_DIR / "eval_sample.xlsx"
    if target.exists():
        target = DATA_DIR / f"eval_sample_{time.strftime('%Y%m%d_%H%M')}.xlsx"
        print(f"\nNOTE: eval_sample.xlsx already exists and was not changed. "
              f"New sample saved as {target.name}")
    save_excel(target, sample, eval_columns())

    print(f"\nSaved in {DATA_DIR}:")
    print("  results.csv / results.xlsx    (all articles)")
    print(f"  {target.name:<29} (sample to score by hand)")
    print(f"\nNext: fill the ok_* columns with 1/0, save, close Excel and run:"
          f"  python evaluate.py {target.name}")


if __name__ == "__main__":
    main()
