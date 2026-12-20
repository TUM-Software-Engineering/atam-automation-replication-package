"""Generate SYNTHETIC expert ratings with the structure of the real ones.

The real expert ratings are available on request only (see
../expert-ratings/README.md). This script writes random ratings in the same
file formats to ../expert-ratings/synthetic/, so that the analysis can be run
without them. The ratings are drawn at random; they do not resemble the experts'
ratings, and every number computed from them differs from the paper.

Usage:
    python make_synthetic_ratings.py
    EXPERT_RATINGS_DIR=../expert-ratings/synthetic python paper_numbers.py
"""
import csv
from pathlib import Path
import random

import pandas as pd

OUT = Path(__file__).resolve().parent.parent / "expert-ratings" / "synthetic"
SEED = 2026
ADRS = [2, 4, 6, 7, 8]
QAS = ["P", "A", "D", "SC"]
SCENARIOS = [1, 2, 3]
MEASURES = ["EVAL", "CONF", "RISK", "TEXT"]
# Each QA is rated by two raters, as in the study (but not the same assignment).
ASSIGNMENT = {"S1": ["P", "A"], "S2": ["P"], "S3": ["A", "D"], "S4": ["D"], "S5": ["SC"], "S6": ["SC"]}
RATIONALE = "Synthetic rationale, not an expert's text."


def rate(rng):
    impact = rng.randint(-2, 2)  # uniform, unlike the real ratings
    return {"EVAL": impact, "CONF": rng.randint(0, 2), "RISK": rng.randint(0, 2) if impact < 0 else None,
            "TEXT": RATIONALE if rng.random() < 0.5 else None}


def main():
    rng = random.Random(SEED)
    ratings = {rater: {(adr, qa, sc): rate(rng) for qa in qas for adr in ADRS for sc in SCENARIOS}
               for rater, qas in ASSIGNMENT.items()}

    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "SYNTHETIC").write_text(
        "The expert ratings in this folder are SYNTHETIC random data, not the ratings of the study.\n"
        "Numbers computed from them are NOT the results of the paper.\n", encoding="utf-8")

    # Round 1: LimeSurvey export, one row per rater; EVAL is coded as 8 to 12.
    questions = [f"ADR{adr}{qa}{sc}{m}" for qa in QAS for adr in ADRS for sc in SCENARIOS for m in MEASURES]
    header = ["id", "submitdate", "lastpage", "firstname", "lastname", "attribute_1", *questions]
    with (OUT / "round-1-survey-export.csv").open("w", newline="", encoding="utf-8-sig") as fh:
        writer = csv.writer(fh)
        writer.writerow(header)
        for number, (rater, items) in enumerate(ratings.items(), start=1):
            row = {"id": number, "submitdate": "2000-01-01 00:00:00", "lastpage": 61, "firstname": "Synthetic",
                   "lastname": rater, "attribute_1": "|" + "|".join(ASSIGNMENT[rater]) + "|"}
            for (adr, qa, sc), answer in items.items():
                for m in MEASURES:
                    value = answer[m]
                    if m == "EVAL":
                        value += 10
                    row[f"ADR{adr}{qa}{sc}{m}"] = "" if value is None else value
            writer.writerow([row.get(column, "") for column in header])

    # Round 2: one workbook per rater with the ADR-scenario pairs whose ratings
    # differ by two or more steps; in half of them, the rater moves one step
    # toward the other rating.
    (OUT / "round-2").mkdir(exist_ok=True)
    for rater, items in ratings.items():
        rows = []
        for key, answer in items.items():
            other = next(ratings[r][key] for r in ratings if r != rater and key in ratings[r])
            if abs(answer["EVAL"] - other["EVAL"]) < 2:
                continue
            revised = dict(answer)
            if rng.random() < 0.5:
                revised["EVAL"] += 1 if other["EVAL"] > answer["EVAL"] else -1
                revised["RISK"] = revised["RISK"] if revised["EVAL"] < 0 else None
                if revised["EVAL"] < 0 and revised["RISK"] is None:
                    revised["RISK"] = rng.randint(0, 2)
            rows.append([*key, revised["EVAL"], revised["CONF"], revised["RISK"], revised["TEXT"],
                         other["EVAL"], other["CONF"], other["RISK"], other["TEXT"]])
        pd.DataFrame(rows, columns=["ADR", "QA", "Scenario", "Rating", "Confidence", "Risk", "Rationale",
                                    "Other Rating", "Other Confidence", "Other Risk", "Other Rationale"]
                     ).to_excel(OUT / "round-2" / f"Synthetic {rater}.xlsx", index=False)
    print(f"Wrote SYNTHETIC expert ratings to {OUT}")


if __name__ == "__main__":
    main()
