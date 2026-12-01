"""Report accuracy per field from a manually scored evaluation file.

Usage:  python evaluate.py [file.xlsx]     (default: data/eval_sample.xlsx)
Scores: 1 = correct, 0 = incorrect. Empty cells are ignored, so partial files work.
"""

import sys
from pathlib import Path

from openpyxl import load_workbook

from main import DATA_DIR, PICO_FIELDS


def main():
    name = sys.argv[1] if len(sys.argv) > 1 else "eval_sample.xlsx"
    rows = list(load_workbook(DATA_DIR / name).active.iter_rows(values_only=True))
    data = [dict(zip(rows[0], r)) for r in rows[1:] if r[0]]

    print(f"File: {name}  ({len(data)} articles)\n")
    print(f"{'Field':<15}{'Correct':>8}{'Scored':>8}{'Accuracy':>10}")
    print("-" * 41)

    total_correct = total_scored = 0
    for field in PICO_FIELDS:
        # Excel may store 1 as a number or as text: normalise before counting.
        scores = [str(r[f"ok_{field}"]).strip() for r in data]
        scores = [s for s in scores if s in ("0", "1")]
        correct = scores.count("1")
        total_correct += correct
        total_scored += len(scores)
        accuracy = f"{correct / len(scores):.0%}" if scores else "-"
        print(f"{field:<15}{correct:>8}{len(scores):>8}{accuracy:>10}")

    print("-" * 41)
    if total_scored:
        print(f"{'TOTAL':<15}{total_correct:>8}{total_scored:>8}"
              f"{total_correct / total_scored:>10.0%}")
    else:
        print("No ok_* cells filled in yet (use 1 or 0).")


if __name__ == "__main__":
    main()
