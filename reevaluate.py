"""Re-run the current extractor on the SAME articles as the baseline evaluation.

Comparing two different samples proves nothing (PubMed relevance ranking changes
over time), so this script reuses the PMIDs from data/eval_sample.xlsx:
  - value unchanged -> the baseline score is carried over
  - value changed   -> the ok_ cell is left empty, to be scored by hand

Usage:  python reevaluate.py iter2   ->  data/eval_sample_iter2.xlsx
Then:   python evaluate.py eval_sample_iter2.xlsx
"""

import sys

from openpyxl import load_workbook

from extractor import extract
from main import DATA_DIR, PICO_FIELDS, eval_columns, save_excel
from pubmed import fetch_articles


def normalise(value):
    """Treat None, "" and whitespace as equal, and compare numbers as text."""
    return "" if value is None else str(value).strip()


def main():
    name = sys.argv[1] if len(sys.argv) > 1 else "new"
    target = DATA_DIR / f"eval_sample_{name}.xlsx"
    if target.exists():
        print(f"{target.name} already exists: choose another name to avoid losing scores.")
        return

    rows = list(load_workbook(DATA_DIR / "eval_sample.xlsx").active.iter_rows(values_only=True))
    baseline = [dict(zip(rows[0], r)) for r in rows[1:] if r[0]]
    articles = {a["pmid"]: a for a in fetch_articles([str(b["pmid"]) for b in baseline])}
    print(f"{len(baseline)} articles from the baseline evaluation.")

    output, changes = [], 0
    for i, old in enumerate(baseline, 1):
        art = articles[str(old["pmid"])]
        print(f"[{i}/{len(baseline)}] {art['title'][:70]}...")
        pico = extract(art)

        row = {"pmid": art["pmid"], "link": old["link"], "title": art["title"],
               "study_type_source": pico["study_type_source"], "abstract": art["abstract"]}
        for f in PICO_FIELDS:
            row[f] = pico.get(f)
            if normalise(pico.get(f)) == normalise(old[f]):
                row[f"ok_{f}"] = old[f"ok_{f}"]
            else:
                row[f"ok_{f}"] = ""
                changes += 1
                print(f"   CHANGED {f}: {old[f]!r} -> {pico.get(f)!r}")
        output.append(row)

    save_excel(target, output, eval_columns(extra=["study_type_source"]))
    print(f"\n{changes} values changed; only those ok_* cells are empty.")
    print(f"Score them in data/{target.name}, then run:  python evaluate.py {target.name}")


if __name__ == "__main__":
    main()
