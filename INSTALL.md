# Installation

The analysis needs Python 3.14 and the packages in `analysis/requirements.txt`. It was tested on Windows 11 with Python 3.14.5; it uses no platform-specific code. Installation takes about five minutes, and every command below runs in seconds.

## 1. Install

From the root of the package:

```sh
python -m venv .venv
# Windows: .venv\Scripts\activate    Linux/macOS: source .venv/bin/activate
pip install -r analysis/requirements.txt
```

`ipykernel` and `ipython` in `requirements.txt` are only needed for the notebooks.

## 2. Test the installation

Run the following in `analysis/`:

```sh
cd analysis
python -m unittest test_common
```

Expected output (the time varies):

```
..................
----------------------------------------------------------------------
Ran 18 tests in 0.350s

OK
```

## 3. Run the analysis on the synthetic ratings

Without the expert ratings, the analysis runs on the synthetic ratings in `expert-ratings/synthetic/`. They are random, so the results are **not** those of the paper.

```sh
# Windows (PowerShell): $env:EXPERT_RATINGS_DIR = "../expert-ratings/synthetic"; python paper_numbers.py
EXPERT_RATINGS_DIR=../expert-ratings/synthetic python paper_numbers.py
```

Expected output (the paths differ):

```
WARNING: using SYNTHETIC expert ratings from .../expert-ratings/synthetic. All results are random and NOT the results of the paper.
Wrote 359 macros and 20 table rows to .../analysis/output/results-SYNTHETIC.tex
```

`output/results-SYNTHETIC.tex` starts with a warning that it was computed from synthetic ratings. It contains all numbers, table rows, and figures of the paper as LaTeX macros, computed from the synthetic ratings and the real agent runs. For example, `\nRuns` is 51 and `\nPoints` is 60, as in the paper, while all comparisons with the experts differ from the paper.

## 4. Reproduce the results of the paper

Request access to the expert ratings on Zenodo (see `expert-ratings/README.md`) and put their files into `expert-ratings/`, so that `expert-ratings/round-1-survey-export.csv` and `expert-ratings/round-2/` exist. Check them with `sha256sum -c SHA256SUMS` in `expert-ratings/`. Then, in `analysis/` and without `EXPERT_RATINGS_DIR`:

```sh
python paper_numbers.py
```

Expected output:

```
Wrote 359 macros and 20 table rows to .../analysis/output/results.tex
```

`output/results.tex` must be identical to `expected/results.tex`, the file from which the paper was built:

```sh
diff output/results.tex expected/results.tex    # Windows: fc output\results.tex expected\results.tex
```

`README.md` (section "Reproducing the paper") shows which macro produces which table and figure.

## Notebooks

The notebooks in `analysis/` need the expert ratings and run with Jupyter or an IDE that uses the `.venv` kernel. They are exploratory and not needed to reproduce the paper.
