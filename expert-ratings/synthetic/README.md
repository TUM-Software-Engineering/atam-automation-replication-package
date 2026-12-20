# SYNTHETIC expert ratings – not the data of the study

**The ratings in this folder are random. They are not the experts' ratings, and every number, table, and figure computed from them differs from the paper.**

They exist only so that the analysis can be run without the real ratings, which are available on request, for example to check that the code works. `analysis/make_synthetic_ratings.py` generates them with a fixed seed:

- the same file formats as the real ratings (`round-1-survey-export.csv` and one workbook per rater in `round-2/`, see `../README.md`);
- six raters "Synthetic S1" to "Synthetic S6", each QA rated by two of them (a different assignment than in the study);
- impact ratings drawn uniformly from −2 to +2, independently for both raters, unlike the real ratings;
- confidence and risk drawn at random, the rationale is a placeholder text;
- round 2: the pairs whose ratings differ by two or more steps; in half of them, the rater moves one step toward the other rating.

The file `SYNTHETIC` marks the folder. When the analysis reads ratings from a folder with this file, it prints a warning, `paper_numbers.py` writes to `analysis/output/results-SYNTHETIC.tex` instead of `results.tex`, adds a warning to the file header, and labels the raters "SYNTHETIC experts" in the tables and figures.

## Use

In `analysis/`:

```
EXPERT_RATINGS_DIR=../expert-ratings/synthetic python paper_numbers.py
```

(In PowerShell: `$env:EXPERT_RATINGS_DIR = "../expert-ratings/synthetic"; python paper_numbers.py`.) The variable also applies to the notebooks when it is set before Jupyter starts.
