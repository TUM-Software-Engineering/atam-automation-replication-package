"""Generate the numbers used in the paper as LaTeX macros and table rows.

Usage (from any directory):
    .venv/Scripts/python.exe paper_numbers.py [output.tex]

The default output is ../Paper/generated/results.tex. Rerun after new runs or
after the second Delphi round; the paper only references the macros.
"""
import re
import sys
from math import comb
from pathlib import Path

import numpy as np
import pandas as pd

from common import build_tradeoff_reference, risk_analysis, ground_truth, load_run, load_survey, map_to_keys, pair_responses, merge_sensitivities_risks, update_with_round_2, SYNTHETIC

ROOT = Path(__file__).parent
RUNS_DIR = ROOT.parent / "agent-runs"
# Results from synthetic expert ratings never go to the file of the real results.
DEFAULT_OUT = ROOT / "output" / ("results-SYNTHETIC.tex" if SYNTHETIC else "results.tex")
EXPERTS = "SYNTHETIC experts" if SYNTHETIC else "Experts"
KEYS = ["adr", "qa", "scenario"]
MODEL_NAMES = {
    "claude-haiku-5.5": "Claude Haiku 5.5",
    "claude-sonnet-5.5": "Claude Sonnet 5.5",
    "claude-opus-5.5": "Claude Opus 5.5",
    "gpt-luna-6": "GPT Luna 6",
    "gpt-sol-6.1": "GPT Sol 6.1",
    "gpt-terra-6.1": "GPT Terra 6.1",
    "gpt-astra-6": "GPT Astra 6",
    "google-gemma-4-31b": "Gemma 4 31B",
    "qwen-flash-next-3.8": "Qwen 3.8 Flash Next",
}
NUMBER_WORDS = {2: "two", 3: "three", 4: "four", 5: "five"}
THINKING_NAMES = {"off": "off", "medium": "medium", "extra-high": "extra high"}


def effort_label(model, thinking, names=THINKING_NAMES):
    """Return the effort label; "off" means thinking was not enabled."""
    return names.get(thinking, thinking)

macros = {}


def macro(name, value):
    macros[name] = value


def pct(series):
    return f"{100 * series.mean():.0f}"


def kripp_alpha_ordinal(pairs):
    """Krippendorff's alpha (ordinal metric) for units with two ratings each."""
    pairs = np.asarray(pairs)
    cats = sorted(set(pairs.flatten()))
    idx = {c: i for i, c in enumerate(cats)}
    o = np.zeros((len(cats), len(cats)))
    for a, b in pairs:
        o[idx[a], idx[b]] += 1
        o[idx[b], idx[a]] += 1
    n_c = o.sum(axis=1)
    n = n_c.sum()
    d = np.zeros_like(o)
    for i in range(len(cats)):
        for j in range(len(cats)):
            lo, hi = min(i, j), max(i, j)
            d[i, j] = (n_c[lo:hi + 1].sum() - (n_c[lo] + n_c[hi]) / 2) ** 2
    return 1 - ((o * d).sum() / n) / ((np.outer(n_c, n_c) * d).sum() / (n * (n - 1)))


def sign_test(below, above):
    """Two-sided exact binomial sign test on the direction of deviations."""
    n = below + above
    if n == 0:
        return 1.0
    k = min(below, above)
    return min(1.0, 2 * sum(comb(n, i) for i in range(k + 1)) / 2 ** n)


# Ground truth
survey = update_with_round_2(map_to_keys(load_survey()))
paired = pair_responses(survey)
truth = ground_truth(paired)
lo, hi = truth["min_impact"].astype(int), truth["max_impact"].astype(int)
width = hi - lo
consensus = width.eq(0)
r1, r2 = paired["EVAL1"].astype(int), paired["EVAL2"].astype(int)

macro("nPoints", len(truth))
macro("nADRs", truth["adr"].nunique())
macro("nQAs", truth["qa"].nunique())
macro("nScenarios", len(truth[["qa", "scenario"]].drop_duplicates()))
macro("nRaters", survey["RATER"].nunique())
macro("nRatings", len(survey))
per_rater = survey.groupby("RATER").size()
macro("ratingsPerRaterMin", int(per_rater.min()))
macro("ratingsPerRaterMax", int(per_rater.max()))
macro("nConsensus", int(consensus.sum()))
macro("nWidthOne", int(width.eq(1).sum()))
macro("nWidthTwoPlus", int(width.ge(2).sum()))
macro("nOppositeSign", int(((lo < 0) & (hi > 0)).sum()))
macro("raterExactPct", pct(consensus))
macro("raterWithinOnePct", pct(width.le(1)))
macro("raterMAD", f"{(r1 - r2).abs().mean():.2f}")
macro("alphaOrdinal", f"{kripp_alpha_ordinal(np.column_stack([r1, r2])):.2f}")
conf = survey["CONF"].astype(float)
macro("confHighPct", pct(conf.eq(2)))
macro("confMidPct", pct(conf.eq(1)))
macro("confLowPct", pct(conf.eq(0)))
human = pd.concat([r1, r2])
macro("humanPlusTwoPct", pct(human.eq(2)))
macro("humanNegPct", pct(human.lt(0)))
macro("humanZeroPct", pct(human.eq(0)))
macro("humanPosPct", pct(human.gt(0)))
macro("humanMean", f"{human.mean():.2f}")
has_risk = paired[["RISK1", "RISK2"]].notna().any(axis=1)
macro("nRiskPoints", int(has_risk.sum()))

# Round 1 (independent judgments) and the feedback round. The macros above
# describe the final reference after round 2.
survey_first = map_to_keys(load_survey())
paired_first = pair_responses(survey_first)
f1, f2 = paired_first["EVAL1"].astype(int), paired_first["EVAL2"].astype(int)
first_width = (f1 - f2).abs()
macro("firstConsensus", int(first_width.eq(0).sum()))
macro("firstExactPct", pct(first_width.eq(0)))
macro("firstWithinOnePct", pct(first_width.le(1)))
macro("firstMAD", f"{first_width.mean():.2f}")
macro("firstAlphaOrdinal", f"{kripp_alpha_ordinal(np.column_stack([f1, f2])):.2f}")
macro("firstOppositeSign", int(((np.minimum(f1, f2) < 0) & (np.maximum(f1, f2) > 0)).sum()))
macro("nReviewedPoints", int(first_width.ge(2).sum()))
first_keys = paired_first.set_index(KEYS)
final_keys = paired.set_index(KEYS)
reviewed = first_width.ge(2).to_numpy()
response_keys = ["RATER", *KEYS]
changes = survey_first[response_keys + ["EVAL"]].merge(
    survey[response_keys + ["EVAL"]], on=response_keys, suffixes=("_first", "_final"), validate="one_to_one",
)
changed = changes["EVAL_first"].astype(int).ne(changes["EVAL_final"].astype(int))
reviewed_points = set(map(tuple, paired_first.loc[reviewed, KEYS].itertuples(index=False)))
in_reviewed = changes[KEYS].apply(tuple, axis=1).isin(reviewed_points)
macro("nRatingsChanged", int(changed.sum()))
macro("nRatingsChangedOutsideReview", int((changed & ~in_reviewed).sum()))
final_width_reviewed = (
    final_keys.loc[list(reviewed_points), "EVAL1"].astype(int)
    - final_keys.loc[list(reviewed_points), "EVAL2"].astype(int)
).abs()
macro("nReviewedStillWide", int(final_width_reviewed.ge(2).sum()))
macro("nReviewedNowConsensus", int(final_width_reviewed.eq(0).sum()))

# Tradeoff and risk reference: items both experts support, items only one
# expert supports (disputed), and items neither supports (rejected).
_, to_supported, to_disputed, to_rejected = build_tradeoff_reference(truth)
for level, word in (("decision", "Decision"), ("qa", "QA"), ("scenario", "Scenario")):
    macro(f"toSupported{word}", len(to_supported[level]))
    macro(f"toDisputed{word}", len(to_disputed[level]))
    macro(f"toRejected{word}", len(to_rejected[level]))
_, risk_details = risk_analysis(truth)
risk_levels = {
    "Decision": risk_details.groupby("adr")["decision_risk_status"].first(),
    "QA": risk_details.groupby(["adr", "qa"])["qa_risk_status"].first(),
    "Scenario": risk_details["risk_status"],
}
for word, statuses in risk_levels.items():
    for status in ("supported", "disputed", "rejected", "unknown"):
        macro(f"risk{status.title()}{word}", int(statuses.eq(status).sum()))
macro("nRiskRatings", int(truth["risk_severity_count"].sum()))
macro("nRiskRatedPoints", int(truth["risk_severity_count"].gt(0).sum()))

# Naive baselines
for name, value in (("Zero", 0), ("One", 1), ("Two", 2), ("MinusOne", -1)):
    inside = (lo <= value) & (value <= hi)
    macro(f"base{name}Pct", pct(inside))
    macro(f"base{name}ConsPct", pct(inside[consensus]))
macro("baseZeroCount", int(((lo <= 0) & (0 <= hi)).sum()))
# The constant 0 measured with the same metrics as the agents.
macro("baseZeroDist", f"{(lo.clip(lower=0) + (-hi).clip(lower=0)).mean():.2f}")
macro("baseZeroBelow", int((lo > 0).sum()))
macro("baseZeroAbove", int((hi < 0).sum()))
_first = pair_responses(map_to_keys(load_survey()))
_fa, _fb = _first["EVAL1"].astype(int), _first["EVAL2"].astype(int)
_zero = np.zeros(len(_first), dtype=int)
macro("baseZeroMAD", f"{((_fa.abs() + _fb.abs()) / 2).mean():.2f}")
macro("baseZeroAlpha", f"{(kripp_alpha_ordinal(np.column_stack([_zero, _fa])) + kripp_alpha_ordinal(np.column_stack([_zero, _fb]))) / 2:.2f}".replace("-", r"\textminus{}"))

# Runs
records = []
run_frames = {}
for folder in sorted(p for p in RUNS_DIR.iterdir() if p.is_dir() and not p.name.startswith("_")):
    model, thinking, number = folder.name.rsplit("_", 2)
    run = merge_sensitivities_risks(*load_run(folder))
    merged = (
        paired[KEYS + ["EVAL1", "EVAL2", "RISK1", "RISK2"]]
        .merge(run, on=KEYS, how="outer", validate="one_to_one", indicator=True)
    )
    if merged["_merge"].ne("both").any():
        raise ValueError(f"{folder.name}: run keys do not match the ground truth")
    merged = merged.drop(columns="_merge").merge(truth, on=KEYS, validate="one_to_one")
    impact = merged["impact"].astype(int)
    # The agent is compared as one more rater with the independent first-round
    # ratings; the feedback round made the experts' ratings dependent.
    first = merged[KEYS].merge(paired_first[KEYS + ["EVAL1", "EVAL2"]], on=KEYS, validate="one_to_one")
    a, b = first["EVAL1"].astype(int), first["EVAL2"].astype(int)
    inside = (impact >= merged["min_impact"]) & (impact <= merged["max_impact"])
    distance = (merged["min_impact"] - impact).clip(lower=0) + (impact - merged["max_impact"]).clip(lower=0)
    below = int((impact < merged["min_impact"]).sum())
    above = int((impact > merged["max_impact"]).sum())
    run_frames[folder.name] = merged.assign(impact=impact)
    records.append({
        "run": folder.name, "model": model, "thinking": thinking, "number": int(number),
        "agree": 100 * inside.mean(),
        "agree_cons": 100 * inside[merged["min_impact"].eq(merged["max_impact"])].mean(),
        "distance": distance.mean(),
        "below": below, "above": above, "sign_p": sign_test(below, above),
        "mad_rater": (((impact - a).abs() + (impact - b).abs()) / 2).mean(),
        "alpha_rater": (kripp_alpha_ordinal(np.column_stack([impact, a]))
                        + kripp_alpha_ordinal(np.column_stack([impact, b]))) / 2,
        "neg": 100 * impact.lt(0).mean(), "zero": 100 * impact.eq(0).mean(),
        "pos": 100 * impact.gt(0).mean(), "plus2": 100 * impact.eq(2).mean(),
        "mean": impact.mean(),
    })
runs = pd.DataFrame(records).set_index("run")

# Runs outside the study design (e.g., thinking turned off) are not part of the
# paper; they must not be in RUNS_DIR.
EXCLUDED_EFFORTS = {"off"}
if runs["thinking"].isin(EXCLUDED_EFFORTS).any():
    raise ValueError(f"runs outside the study design in {RUNS_DIR}: "
                     f"{list(runs.index[runs['thinking'].isin(EXCLUDED_EFFORTS)])}")

macro("nRuns", len(runs))
# The tables omit a Runs column and state the number once; this fails if it differs.
runs_per_config = runs.groupby(["model", "thinking"]).size()
if runs_per_config.nunique() != 1:
    raise ValueError(f"configurations differ in their number of runs: {runs_per_config.to_dict()}")
macro("nRunsPerConfig", NUMBER_WORDS.get(int(runs_per_config.iloc[0]), str(runs_per_config.iloc[0])))
macro("nModels", runs["model"].nunique())
macro("nConfigs", len(runs.groupby(["model", "thinking"])))
macro("agreeMin", f"{runs['agree'].min():.0f}")
macro("agreeMax", f"{runs['agree'].max():.0f}")
macro("agreeConsMin", f"{runs['agree_cons'].min():.0f}")
macro("agreeConsMax", f"{runs['agree_cons'].max():.0f}")
macro("nRunsBelowZeroBaseline", int(runs["agree"].lt(float(macros["baseZeroPct"])).sum()))
macro("nRunsEqualZeroBaseline", int(runs["agree"].round(1).eq(float(macros["baseZeroPct"])).sum()))
macro("nRunsAboveZeroBaseline",int(runs["agree"].gt(float(macros["baseZeroPct"])).sum()))
macro("belowMin", int(runs["below"].min()))
macro("belowMax", int(runs["below"].max()))
macro("aboveMax", int(runs["above"].max()))
macro("signPMax", f"{runs['sign_p'].max():.3f}")
# Agent vs. individual expert, both on independent first-round judgments.
first_gap = first_width.mean()
first_alpha = kripp_alpha_ordinal(np.column_stack([f1, f2]))
macro("madRaterMin", f"{runs['mad_rater'].min():.2f}")
macro("madRaterMax", f"{runs['mad_rater'].max():.2f}")
macro("madRaterMedian", f"{runs['mad_rater'].median():.2f}")
macro("nRunsCloserThanRaters", int(runs["mad_rater"].lt(first_gap).sum()))
macro("alphaRaterMin", f"{runs['alpha_rater'].min():.2f}")
macro("alphaRaterMax", f"{runs['alpha_rater'].max():.2f}")
macro("alphaRaterMedian", f"{runs['alpha_rater'].median():.2f}")
macro("nRunsAlphaAtLeastRaters", int(runs["alpha_rater"].ge(first_alpha).sum()))
macro("modelPlusTwoMin", f"{runs['plus2'].min():.0f}")
macro("modelPlusTwoMax", f"{runs['plus2'].max():.0f}")
macro("modelNegMin", f"{runs['neg'].min():.0f}")
macro("modelNegMax", f"{runs['neg'].max():.0f}")
macro("modelMeanMin", f"{runs['mean'].min():.2f}".replace("-", r"\textminus{}"))
macro("modelMeanMax", f"{runs['mean'].max():.2f}".replace("-", r"\textminus{}"))
# Preserve LaTeX macro/table compatibility, but retire the misleading interval
# risk score. Dedicated presence/severity evaluation will supply these results.
macro("riskAgreeMin", "--")
macro("riskAgreeMax", "--")
best = runs["agree"].idxmax()
macro("bestRunModel", MODEL_NAMES.get(runs.loc[best, "model"], runs.loc[best, "model"]))
macro("bestRunThinking", THINKING_NAMES.get(runs.loc[best, "thinking"], runs.loc[best, "thinking"]))

# Breakdowns by QA and ADR (range over runs)
all_rows = pd.concat([f.assign(run=name) for name, f in run_frames.items()])
all_rows["inside"] = (all_rows["impact"] >= all_rows["min_impact"]) & (all_rows["impact"] <= all_rows["max_impact"])
by_qa = all_rows.groupby(["qa", "run"])["inside"].mean().mul(100).groupby("qa").agg(["min", "max"])
by_adr = all_rows.groupby(["adr", "run"])["inside"].mean().mul(100).groupby("adr").agg(["min", "max"])
for qa, row in by_qa.iterrows():
    macro(f"qa{qa}AgreeMin", f"{row['min']:.0f}")
    macro(f"qa{qa}AgreeMax", f"{row['max']:.0f}")
for adr, row in by_adr.iterrows():
    word = {2: "Two", 4: "Four", 6: "Six", 7: "Seven", 8: "Eight"}[int(adr)]
    macro(f"adr{word}AgreeMin", f"{row['min']:.0f}")
    macro(f"adr{word}AgreeMax", f"{row['max']:.0f}")

# Pooled over all runs (each run weighs equally, since all runs rate all pairs)
for qa, value in all_rows.groupby("qa")["inside"].mean().mul(100).items():
    macro(f"qa{qa}AgreePooled", f"{value:.0f}")
for adr, value in all_rows.groupby("adr")["inside"].mean().mul(100).items():
    word = {2: "Two", 4: "Four", 6: "Six", 7: "Seven", 8: "Eight"}[int(adr)]
    macro(f"adr{word}AgreePooled", f"{value:.0f}")

# Configuration level: metrics averaged over the runs of each configuration
OPEN_WEIGHT = ("google-", "qwen-")
configs = runs.groupby(["model", "thinking"]).agg(
    agree=("agree", "mean"), agree_cons=("agree_cons", "mean"), below=("below", "mean"),
    above=("above", "mean"), mad_rater=("mad_rater", "mean"), alpha_rater=("alpha_rater", "mean"),
    plus2=("plus2", "mean"), neg=("neg", "mean"), mean=("mean", "mean"),
)
commercial = configs.loc[[not model.startswith(OPEN_WEIGHT) for model, _ in configs.index]]
zero_inside = (lo <= 0) & (0 <= hi)
zero_base, zero_cons = 100 * zero_inside.mean(), 100 * zero_inside[consensus].mean()
macro("cfgAgreeMin", f"{configs['agree'].min():.0f}")
macro("cfgAgreeMax", f"{configs['agree'].max():.0f}")
macro("cfgAgreeConsMin", f"{configs['agree_cons'].min():.0f}")
macro("cfgAgreeConsMax", f"{configs['agree_cons'].max():.0f}")
macro("nCfgAboveZeroBaseline", int(configs["agree"].gt(zero_base + 1e-9).sum()))
macro("nCfgAboveZeroConsBaseline", int(configs["agree_cons"].gt(zero_cons + 1e-9).sum()))
macro("cfgAgreeAboveZeroMax", f"{configs['agree'].max() - zero_base:.0f}")
macro("cfgConsAboveZeroMax", f"{configs['agree_cons'].max() - zero_cons:.0f}")
macro("nCfgCloserThanRaters", int(configs["mad_rater"].lt(first_gap).sum()))
macro("nCfgAlphaAtLeastRaters", int(configs["alpha_rater"].ge(first_alpha).sum()))
macro("cfgMadMin", f"{configs['mad_rater'].min():.2f}")
macro("cfgMadMax", f"{configs['mad_rater'].max():.2f}")
macro("cfgAlphaMin", f"{configs['alpha_rater'].min():.2f}")
macro("cfgAlphaMax", f"{configs['alpha_rater'].max():.2f}")
macro("cfgBelowMin", f"{configs['below'].min():.0f}")
macro("cfgBelowMax", f"{configs['below'].max():.0f}")
macro("cfgAboveMax", f"{configs['above'].max():.0f}")
macro("nCfgMoreBelow", int(configs["below"].gt(configs["above"]).sum()))
macro("nCfgBelowAtLeastZero", int(configs["below"].ge(float(macros["baseZeroBelow"])).sum()))
macro("cfgPlusTwoMin", f"{configs['plus2'].min():.0f}")
macro("cfgPlusTwoMax", f"{configs['plus2'].max():.0f}")
macro("cfgNegMin", f"{configs['neg'].min():.0f}")
macro("cfgNegMax", f"{configs['neg'].max():.0f}")
macro("cfgMeanMin", f"{configs['mean'].min():.2f}".replace("-", r"\textminus{}"))
macro("cfgMeanMax", f"{configs['mean'].max():.2f}".replace("-", r"\textminus{}"))
macro("nCfgMadBelowZero", int(configs["mad_rater"].lt(float(macros["baseZeroMAD"])).sum()))
macro("nCommercialCfgs", len(commercial))

# RQ2: run-to-run spread within a configuration and effort differences per model
run_spread = runs.groupby(["model", "thinking"])["agree"].agg(lambda s: s.max() - s.min() if len(s) > 1 else np.nan)
macro("maxRunRange", f"{run_spread.max():.0f}")
effort = configs["agree"].unstack("thinking")
both = effort.dropna(subset=["medium", "extra-high"])
effort_diff = both["extra-high"] - both["medium"]
signed = lambda value: (f"+{value:.0f}" if value > 0 else f"{value:.0f}".replace("-", r"\textminus{}"))
macro("nModelsBothEfforts", len(both))
macro("nEffortHigher", int(effort_diff.gt(0).sum()))
macro("nEffortLower", int(effort_diff.lt(0).sum()))
macro("effortDiffMin", signed(effort_diff.min()))
macro("effortDiffMax", signed(effort_diff.max()))
macro("comBelowMin", f"{commercial['below'].min():.1f}")
macro("comBelowMax", f"{commercial['below'].max():.1f}")
macro("comAboveMax", f"{commercial['above'].max():.1f}")
macro("comPlusTwoMin", f"{commercial['plus2'].min():.0f}")
macro("comPlusTwoMax", f"{commercial['plus2'].max():.0f}")
macro("comNegMin", f"{commercial['neg'].min():.0f}")
macro("comNegMax", f"{commercial['neg'].max():.0f}")
macro("comMeanMin", f"{commercial['mean'].min():.2f}".replace("-", r"\textminus{}"))
macro("comMeanMax", f"{commercial['mean'].max():.2f}".replace("-", r"\textminus{}"))
for model, key in (("google-gemma-4-31b", "Gemma"), ("qwen-flash-next-3.8", "Qwen")):
    rows = configs.loc[model] if model in configs.index.get_level_values(0) else None
    if rows is None:
        continue
    for thinking, row in rows.iterrows():
        tkey = key + thinking.title().replace("-", "")
        macro(f"cfg{tkey}Below", f"{row['below']:.0f}")
        macro(f"cfg{tkey}Above", f"{row['above']:.0f}")
        macro(f"cfg{tkey}PlusTwo", f"{row['plus2']:.0f}")
        macro(f"cfg{tkey}Neg", f"{row['neg']:.0f}")
        macro(f"cfg{tkey}Mean", f"{row['mean']:.2f}")
        macro(f"cfg{tkey}Agree", f"{row['agree']:.0f}")
macro("humanMeanFinal", f"{human.mean():.2f}")
# Gemma rates much like the experts; ranges for all other configurations.
others = configs.loc[[not model.startswith("google-gemma") for model, _ in configs.index]]
macro("nOtherCfgs", len(others))
for column, key, digits in (("plus2", "PlusTwo", 0), ("neg", "Neg", 0), ("mean", "Mean", 2)):
    macro(f"other{key}Min", f"{others[column].min():.{digits}f}".replace("-", r"\textminus{}"))
    macro(f"other{key}Max", f"{others[column].max():.{digits}f}".replace("-", r"\textminus{}"))

# Points every run misses, and points where every run agrees
miss = all_rows.groupby(KEYS)["inside"].agg(["sum", "size"])
macro("nAlwaysMissed", int(miss["sum"].eq(0).sum()))
macro("nAlwaysHit", int(miss["sum"].eq(miss["size"]).sum()))
all_rows["below"] = all_rows["impact"] < all_rows["min_impact"]
per_pair = all_rows.groupby(KEYS)[["inside", "below"]].mean()
rarely = per_pair["inside"].lt(0.2)
macro("nRarelyHit", int(rarely.sum()))
macro("rarelyMaxRuns", int(miss.loc[rarely, "sum"].max()))
example = all_rows.set_index(KEYS).loc[(6, "P", 1)]
macro("exampleRunsZero", int(example["impact"].eq(0).sum()))
macro("exampleExpertLow", int(example["min_impact"].iloc[0]))
macro("exampleExpertHigh", int(example["max_impact"].iloc[0]))
macro("nRarelyHitMostlyBelow", int((rarely & per_pair["below"].gt(0.5)).sum()))
macro("nRarelyHitADRSix", int(rarely.loc[6].sum()))

# Repeatability (configurations with repeated runs)
for (model, thinking), group in runs.groupby(["model", "thinking"]):
    if len(group) < 2:
        continue
    ratings = pd.concat([run_frames[name].set_index(KEYS)["impact"] for name in group.index], axis=1)
    identical = ratings.nunique(axis=1).eq(1)
    # LaTeX macro names may only contain letters.
    model_key = {"claude-haiku-5.5": "Haiku", "gpt-sol-6.1": "Sol"}.get(
        model, "".join(part.title() for part in re.split(r"[^A-Za-z]+", model) if part)
    )
    key = model_key + thinking.title().replace("-", "")
    macro(f"rep{key}Runs", len(group))
    macro(f"rep{key}Identical", int(identical.sum()))
    macro(f"rep{key}AgreeMin", f"{group['agree'].min():.0f}")
    macro(f"rep{key}AgreeMax", f"{group['agree'].max():.0f}")
    macro(f"rep{key}MaxSpread", int((ratings.max(axis=1) - ratings.min(axis=1)).max()))

# RQ3: stability measured with the mean absolute difference between two runs,
# the same scale as the comparison with individual experts (RQ1).
from itertools import combinations

ratings_by_config = {
    config: [run_frames[name].set_index(KEYS)["impact"].sort_index().to_numpy() for name in group.index]
    for config, group in runs.groupby(["model", "thinking"])
}
repeated = {config: ratings for config, ratings in ratings_by_config.items() if len(ratings) > 1}


def pair_mad(a, b):
    return np.abs(a - b).mean()


within_mad = {config: np.mean([pair_mad(a, b) for a, b in combinations(ratings, 2)])
              for config, ratings in repeated.items()}
between_by_config = {
    config: np.mean([pair_mad(a, b) for a in ratings
                     for other, others in repeated.items() if other != config for b in others])
    for config, ratings in repeated.items()
}
between_pairs = [(c1, c2, pair_mad(a, b)) for c1, c2 in combinations(repeated, 2)
                 for a in repeated[c1] for b in repeated[c2]]
vendor = lambda config: config[0].split("-")[0]
identical_by_config = {config: int((np.ptp(np.column_stack(ratings), axis=1) == 0).sum())
                       for config, ratings in repeated.items()}
spreads = np.concatenate([np.ptp(np.column_stack(ratings), axis=1) for ratings in repeated.values()])
macro("nCfgRepeated", len(repeated))
macro("withinMadMin", f"{min(within_mad.values()):.2f}")
macro("withinMadMax", f"{max(within_mad.values()):.2f}")
macro("withinMad", f"{np.mean(list(within_mad.values())):.2f}")
macro("betweenMad", f"{np.mean([d for _, _, d in between_pairs]):.2f}")
macro("betweenWithinRatio", f"{np.mean([d for _, _, d in between_pairs]) / np.mean(list(within_mad.values())):.1f}")
macro("nCfgBetweenHigher", int(sum(between_by_config[c] > within_mad[c] for c in repeated)))
macro("sameVendorMad", f"{np.mean([d for c1, c2, d in between_pairs if vendor(c1) == vendor(c2)]):.2f}")
macro("otherVendorMad", f"{np.mean([d for c1, c2, d in between_pairs if vendor(c1) != vendor(c2)]):.2f}")
macro("identMin", min(identical_by_config.values()))
macro("identMax", max(identical_by_config.values()))
macro("identPctMin", f"{100 * min(identical_by_config.values()) / len(truth):.0f}")
macro("identPctMax", f"{100 * max(identical_by_config.values()) / len(truth):.0f}")
macro("twoStepPct", f"{100 * (spreads >= 2).mean():.0f}")
macro("maxSpreadAll", int(spreads.max()))
# Standard deviations, reported once in the method to show the same pattern.
macro("sdWithin", f"{np.mean([np.column_stack(r).std(axis=1, ddof=1).mean() for r in repeated.values()]):.2f}")
_sd_between = []
for config, ratings in repeated.items():
    others = [o for o in repeated if o != config]
    for o1, o2 in combinations(others, 2):
        for a in ratings:
            for b in repeated[o1]:
                for c in repeated[o2]:
                    _sd_between.append(np.column_stack([a, b, c]).std(axis=1, ddof=1).mean())
macro("sdBetween", f"{np.mean(_sd_between):.2f}")

# Impact distribution per source (experts pooled, each configuration pooled over its runs)
# Families ordered by vendor, models by size within a family (ordinal only).
CONFIG_ORDER = [
    "claude-haiku-5.5", "claude-sonnet-5.5", "claude-opus-5.5",
    "gpt-luna-6", "gpt-terra-6.1", "gpt-sol-6.1", "gpt-astra-6",
    "google-gemma-4-31b", "qwen-flash-next-3.8",
]
THINKING_ORDER = ["off", "medium", "extra-high"]
SHORT_NAMES = {
    "claude-haiku-5.5": "Haiku", "claude-sonnet-5.5": "Sonnet", "claude-opus-5.5": "Opus",
    "gpt-luna-6": "Luna", "gpt-terra-6.1": "Terra", "gpt-sol-6.1": "Sol", "gpt-astra-6": "Astra",
    "google-gemma-4-31b": "Gemma", "qwen-flash-next-3.8": "Qwen",
}
SHORT_EFFORT = {"off": "off", "medium": "med.", "extra-high": "x-high"}
sources = [(EXPERTS, human)]
for (model, thinking), group in sorted(
    runs.groupby(["model", "thinking"]),
    key=lambda item: (CONFIG_ORDER.index(item[0][0]) if item[0][0] in CONFIG_ORDER else len(CONFIG_ORDER),
                      THINKING_ORDER.index(item[0][1]) if item[0][1] in THINKING_ORDER else 9),
):
    pooled = pd.concat([run_frames[name]["impact"] for name in group.index])
    short = SHORT_NAMES.get(model, model)
    sources.append((f"{short} {effort_label(model, thinking, SHORT_EFFORT)}", pooled))
labels = [label for label, _ in sources]
level_names = {-2: "MinusTwo", -1: "MinusOne", 0: "Zero", 1: "One", 2: "Two"}
# Diverging bars: each bar is shifted so that the middle of its 0 segment lies
# on x = 0 (negative ratings to the left, positive to the right). The experts'
# bar sits on top, separated from the configurations by a small gap.
dist_y = [0.0] + [1.5 + i for i in range(len(sources) - 1)]
dist_offsets = [
    -100 * (values.lt(0).mean() + values.eq(0).mean() / 2) for _, values in sources
]

# Table rows: one row per configuration, metrics averaged over its runs.
# Per-run values are part of the replication package (see the notebooks).
def alpha_cell(value):
    """Alpha with a real or an invisible minus sign, so all values line up."""
    if value < 0:
        return f"\\textminus{{}}{abs(value):.2f}"
    return f"\\phantom{{\\textminus{{}}}}{value:.2f}"


lines = []
previous_model = None
for (model, thinking), group in sorted(
    runs.groupby(["model", "thinking"]),
    key=lambda item: (CONFIG_ORDER.index(item[0][0]) if item[0][0] in CONFIG_ORDER else len(CONFIG_ORDER),
                      THINKING_ORDER.index(item[0][1]) if item[0][1] in THINKING_ORDER else 9),
):
    ratings = pd.concat([run_frames[name].set_index(KEYS)["impact"] for name in group.index], axis=1)
    identical = str(int(ratings.nunique(axis=1).eq(1).sum())) if len(group) > 1 else "--"
    def with_range(values):
        """Mean with the lowest and highest run; a single run gets an invisible
        placeholder (\\norange, defined in main.tex) so the means line up."""
        if len(values) < 2:
            return f"{values.mean():.0f}\\norange"
        return f"{values.mean():.0f}~({values.min():.0f}--{values.max():.0f})"
    # The model name is centered vertically over all rows of the model.
    model_rows = runs.loc[runs["model"].eq(model), "thinking"].nunique()
    name = (f"\\multirow{{{model_rows}}}{{*}}{{{MODEL_NAMES.get(model, model)}}}"
            if model != previous_model else "")
    if previous_model is not None and model.split("-")[0] != previous_model.split("-")[0]:
        lines.append("\\addlinespace[0.35em]")
    previous_model = model
    run_mad = f"{within_mad[(model, thinking)]:.2f}" if (model, thinking) in within_mad else "--"
    lines.append(
        f"{name} & {effort_label(model, thinking)} & "
        f"{with_range(group['agree'])} & {with_range(group['agree_cons'])} & "
        f"{run_mad} & {identical} & {group['mad_rater'].mean():.2f} & {alpha_cell(group['alpha_rater'].mean())} \\\\"
    )
baseline_lines = [
    # "--" marks metrics that do not apply (no runs for the constant; no agreement
    # with themselves for the experts).
    f"\\multicolumn{{2}}{{@{{}}l}}{{Constant $0$}} & {macros['baseZeroPct']}\\norange & {macros['baseZeroConsPct']}\\norange & -- & -- & "
    f"{macros['baseZeroMAD']} & {macros['baseZeroAlpha']} \\\\",
    f"\\multicolumn{{2}}{{@{{}}l}}{{{EXPERTS} with each other (round 1)}} & \\nodata\\norange & \\nodata\\norange & -- & -- & "
    f"{macros['firstMAD']} & {alpha_cell(first_alpha)} \\\\",
]

# RQ4: tradeoffs and risks, scored with the shared functions in common.py
from collections import Counter

from common import (
    LEVELS, build_risk_reference, risk_predictions, score_risk_run, score_tradeoff_run, tradeoff_predictions,
)

QA_NAMES = {"A": "availability", "D": "data integrity", "P": "performance", "SC": "scalability"}
to_universe, to_supported, to_disputed, to_rejected = build_tradeoff_reference(truth)
risk_reference = build_risk_reference(risk_analysis(truth)[1])
decision_reports = Counter()
to_rows, fp_signs, risk_rows, rejected_risks = [], Counter(), [], Counter()
fp_signs_by_model = {}
for folder in sorted(p for p in RUNS_DIR.iterdir() if p.is_dir() and not p.name.startswith("_")):
    model, thinking, number = folder.name.rsplit("_", 2)
    if thinking in EXCLUDED_EFFORTS:
        continue
    points, tradeoffs, risks = load_run(folder)
    predicted = tradeoff_predictions(tradeoffs)
    decision_reports.update(predicted["decision"])
    scores, matches = score_tradeoff_run(predicted, to_universe, to_supported, to_disputed, folder.name)
    qa = next(row for row in scores if row["level"] == "qa")
    to_rows.append({"run": folder.name, "model": model, "thinking": thinking, **qa})
    run_fp_signs = [item[2] for item in next(m for m in matches if m["level"] == "qa")["extra"]]
    fp_signs.update(run_fp_signs)
    fp_signs_by_model.setdefault(model, Counter()).update(run_fp_signs)
    risk_pred = risk_predictions(risks, risk_reference, known_points=set(points["id"]))
    qa_status = risk_reference["status_by_level"]["qa"]
    statuses = [qa_status[item] for item in risk_pred["qa"]]
    rejected_risks.update(item for item in risk_pred["qa"] if qa_status[item] == "rejected")
    risk_rows.append({"reported": len(risk_pred["qa"]), "supported": statuses.count("supported"),
                      "disputed": statuses.count("disputed"), "rejected": statuses.count("rejected")})
to_runs = pd.DataFrame(to_rows)
risk_runs_frame = pd.DataFrame(risk_rows)

for decision in sorted(to_universe["decision"], key=lambda d: int(d.split("-")[1])):
    word = {2: "Two", 4: "Four", 6: "Six", 7: "Seven", 8: "Eight"}[int(decision.split("-")[1])]
    macro(f"toRunsADR{word}", decision_reports[decision])
# Runs whose tradeoffs are all disputed have undefined precision (scored as 0);
# report them separately and give ranges over the remaining runs.
scored_runs = to_runs.loc[to_runs["predicted"].gt(0)]
macro("nRunsOnlyDisputedTradeoffs", int(to_runs["predicted"].eq(0).sum()))
macro("nRunsScoredTradeoffs", len(scored_runs))
for metric, key in (("precision", "Precision"), ("recall", "Recall"), ("f1", "Fone")):
    macro(f"toQa{key}Mean", f"{scored_runs[metric].mean():.2f}")
    macro(f"toQa{key}Min", f"{scored_runs[metric].min():.2f}")
    macro(f"toQa{key}Max", f"{scored_runs[metric].max():.2f}")
macro("toQaSupportedFoundMean", f"{to_runs['tp'].mean():.1f}")
macro("nRunsAllSupportedTradeoffs", int(to_runs["recall"].eq(1).sum()))
macro("nRunsNoSupportedTradeoff", int(to_runs["tp"].eq(0).sum()))
second = to_runs.loc[to_runs["tp"].gt(0)]
macro("toQaRecallMinFound", f"{second['recall'].min():.2f}")
macro("toQaPrecisionMinFound", f"{second['precision'].min():.2f}")
macro("toQaReportedMean", f"{to_runs['raw_predicted'].mean():.1f}")
macro("toQaUniverse", len(to_universe["qa"]))
macro("toQaAllPrecision", f"{len(to_supported['qa']) / (len(to_supported['qa']) + len(to_rejected['qa'])):.2f}")
macro("toQaDisputedSharePct", f"{100 * to_runs['disputed_selected'].sum() / to_runs['raw_predicted'].sum():.0f}")
macro("toFpNegative", fp_signs["negative"])
macro("toFpPositive", fp_signs["positive"])
macro("toFpTotal", fp_signs["negative"] + fp_signs["positive"])
gemma_fp = fp_signs_by_model.get("google-gemma-4-31b", Counter())
macro("toFpGemmaNegative", gemma_fp["negative"])
macro("toFpGemmaPositive", gemma_fp["positive"])
gemma_to = to_runs.loc[to_runs["model"].eq("google-gemma-4-31b")]
macro("nRunsGemma", len(gemma_to))
macro("nRunsGemmaAllSupported", int(gemma_to["recall"].eq(1).sum()))
# Phrase for the text: "in each of its runs" if true, otherwise "in N of its M runs".
gemma_all = int(gemma_to["recall"].eq(1).sum())
macro("gemmaSupportedPhrase", "in each of its runs" if gemma_all == len(gemma_to)
      else f"in {gemma_all} of its {len(gemma_to)} runs")
macro("nRunsNoQaTradeoff", int(to_runs["raw_predicted"].eq(0).sum()))
macro("riskRunsSupported", int(risk_runs_frame["supported"].gt(0).sum()))
macro("riskReportedMean", f"{risk_runs_frame['reported'].mean():.1f}")
macro("riskReportedMin", int(risk_runs_frame["reported"].min()))
macro("riskReportedMax", int(risk_runs_frame["reported"].max()))
macro("riskQaUniverse", len(risk_reference["universe"]["qa"]))
macro("riskSupportedMean", f"{risk_runs_frame['supported'].mean():.1f}")
macro("riskRejectedMean",f"{risk_runs_frame['rejected'].mean():.1f}")
macro("riskDisputedMean", f"{risk_runs_frame['disputed'].mean():.1f}")
supported_risk = next(iter(risk_reference["sets"]["supported"]["qa"]))
macro("riskSupportedLabel", f"{supported_risk[0]} for {QA_NAMES[supported_risk[1]]}")
for rank, ((decision, qa_key), count) in zip(("One", "Two"), rejected_risks.most_common(2)):
    macro(f"riskTop{rank}Label", f"{decision} for {QA_NAMES[qa_key]}")
    macro(f"riskTop{rank}Runs", count)

# Scatter plot data: one marker per configuration at its mean recall and precision.
# Run-level values are coarse (recall in eighths), so runs would mostly overlap.
VENDOR_COLOR = {"claude": "vendorClaude", "gpt": "vendorGPT", "google": "vendorGemma", "qwen": "vendorQwen"}
EFFORT_MARK = {"off": "square*", "medium": "*", "extra-high": "triangle*"}
scatter_plots = []
config_means = to_runs.groupby(["model", "thinking"])[["recall", "precision"]].mean()
for (model, thinking), row in config_means.iterrows():
    scatter_plots.append(
        f"\\addplot[forget plot, only marks, mark={EFFORT_MARK[thinking]}, mark size=2.2pt, "
        f"color={VENDOR_COLOR[model.split('-')[0]]}, fill opacity=0.6, draw opacity=0.9] "
        f"coordinates {{({row['recall']:.3f},{row['precision']:.3f})}};"
    )

# Differences on one scale (RQ1/RQ3): one dot per configuration and row.
# Rows from top to bottom: runs of the same configuration, runs of different
# configurations, agent vs. an individual expert (first round).
vendor_of = lambda model: model.split("-")[0]
difference_rows = [
    (3, {config: value for config, value in within_mad.items()}),
    (2, {config: value for config, value in between_by_config.items()}),
    (1, {config: value for config, value in configs["mad_rater"].items()}),
]
difference_plots = []
for y, values in difference_rows:
    for (model, thinking), value in values.items():
        mark = EFFORT_MARK[thinking]
        difference_plots.append(
            f"\\addplot[forget plot, only marks, mark={mark}, mark size=2pt, color={VENDOR_COLOR[vendor_of(model)]}, "
            f"fill opacity=0.55, draw opacity=0.9] coordinates {{({value:.3f},{y})}};"
        )

# RQ2 chart: interval agreement of every run, models ordered by size within a
# family (ordinal only). Effort is shown by color and shape. No means and no
# connecting lines, so no trend or ranking is implied.
MODEL_POSITION = {
    "claude-haiku-5.5": 1, "claude-sonnet-5.5": 2, "claude-opus-5.5": 3,
    "gpt-luna-6": 5, "gpt-terra-6.1": 6, "gpt-sol-6.1": 7, "gpt-astra-6": 8,
    "google-gemma-4-31b": 10, "qwen-flash-next-3.8": 12,
}
# "off" shares the right slot with "extra-high"; no model has both settings.
EFFORT_STYLE = {"off": ("effortDefault", "square*", 0.17), "medium": ("effortMedium", "*", -0.17),
                "extra-high": ("effortHigh", "triangle*", 0.17)}
model_plots = []
for (model, thinking), group in runs.groupby(["model", "thinking"]):
    if model not in MODEL_POSITION:
        raise ValueError(f"No chart position for {model}")
    color, mark, offset = EFFORT_STYLE[thinking]
    x = MODEL_POSITION[model] + offset
    # Spread runs with the same value sideways without changing their values.
    for value, same in group.groupby(group["agree"].round(3)):
        for i in range(len(same)):
            dx = (i - (len(same) - 1) / 2) * 0.07
            model_plots.append(
                f"\\addplot[forget plot, only marks, mark={mark}, mark size=1.8pt, color={color}, "
                f"fill opacity=0.6, draw opacity=0.9] coordinates {{({x + dx:.3f},{value:.2f})}};"
            )

# Table I: configurations of the study, one row per model with its efforts.
# Open-weight models are listed with their exact model ID, because the name alone
# does not identify the weights (e.g., Qwen is a 4-bit quantization). An ID given as
# several parts is split into lines; the other cells are centered over these lines.
OPEN_WEIGHT_IDS = {
    "google-gemma-4-31b": ["google/gemma-4-31B-it"],
    "qwen-flash-next-3.8": ["cyankiwi/Qwen3.8-Flash-Next-AWQ-INT4"],
}
HARNESS = {"claude": "Claude Code", "gpt": "Codex", "google": "OpenCode", "qwen": "OpenCode"}
config_lines = []
for model in [m for m in CONFIG_ORDER if m in set(runs["model"])]:
    counts = runs.loc[runs["model"].eq(model)].groupby("thinking").size()
    efforts = [t for t in THINKING_ORDER if t in counts.index]
    cells = [
        HARNESS[vendor_of(model)],
        "\\,/\\,".join(SHORT_EFFORT[t] if len(efforts) > 1 else THINKING_NAMES[t] for t in efforts),
    ]
    name_lines = [f"\\url{{{part}}}" for part in OPEN_WEIGHT_IDS[model]] if model in OPEN_WEIGHT_IDS \
        else [MODEL_NAMES.get(model, model)]
    if len(name_lines) == 1:
        config_lines.append(" & ".join([name_lines[0], *cells]) + " \\\\")
    else:
        n = len(name_lines)
        config_lines.append(" & ".join([name_lines[0], *(f"\\multirow{{{n}}}{{*}}{{{c}}}" for c in cells)]) + " \\\\")
        config_lines += [line + " & & \\\\" for line in name_lines[1:]]

out = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_OUT
out.parent.mkdir(parents=True, exist_ok=True)
with out.open("w", encoding="utf-8") as fh:
    fh.write("% Generated by DataAnalysis/paper_numbers.py. Do not edit by hand; rerun the script.\n")
    if SYNTHETIC:
        fh.write("% WARNING: computed from SYNTHETIC random expert ratings (expert-ratings/synthetic/).\n"
                 "% These numbers, tables, and figures are NOT the results of the paper.\n")
    for name, value in macros.items():
        fh.write(f"\\newcommand{{\\{name}}}{{{value}}}\n")
    fh.write("\\newcommand{\\runTableRows}{%\n" + "\n".join(lines) + "\n}\n")
    fh.write("\\newcommand{\\baselineTableRows}{%\n" + "\n".join(baseline_lines) + "\n}\n")
    fh.write("\\newcommand{\\configTableRows}{%\n" + "\n".join(config_lines) + "\n}\n")
    # Stacked bar chart of impact ratings; the paper only places \distFigure.
    fh.write("\\newcommand{\\distFigure}{%\n\\begin{tikzpicture}\n\\begin{axis}[distaxis,\n")
    fh.write("  ytick={" + ",".join(f"{y}" for y in dist_y) + "},\n")
    fh.write("  yticklabels={" + ",".join(labels) + "},\n")
    # Symmetric x range from the data (rounded up to 5), so no bar is clipped.
    dist_extent = max(max(-start, 100 + start) for start in dist_offsets)
    dist_limit = 5 * int(np.ceil((dist_extent + 2) / 5))
    fh.write(f"  xmin={-dist_limit}, xmax={dist_limit},\n")
    fh.write(f"  ymin={dist_y[0] - 0.7}, ymax={dist_y[-1] + 0.7}, y dir=reverse]\n")
    # Each segment is drawn as a rectangle at its exact position, starting at
    # the bar's offset (pgfplots does not stack invisible offset plots).
    half_height = 0.32
    for (_, values), y, start in zip(sources, dist_y, dist_offsets):
        left = start
        for level, name in level_names.items():
            width = 100 * values.eq(level).mean()
            if width > 0:
                fh.write(f"\\fill[imp{name}] (axis cs:{left:.2f},{y - half_height}) rectangle "
                         f"(axis cs:{left + width:.2f},{y + half_height});\n")
            left += width
    fh.write(f"\\draw[black!70] (axis cs:0,{dist_y[0] - 0.7}) -- (axis cs:0,{dist_y[-1] + 0.7});\n")
    for name, label in zip(level_names.values(), ("$-2$", "$-1$", "$0$", "$+1$", "$+2$")):
        fh.write(f"\\addlegendimage{{area legend, draw=none, fill=imp{name}}}\\addlegendentry{{{label}}}\n")
    fh.write("\\end{axis}\n\\end{tikzpicture}}\n")
    # Agreement per run by model and effort (RQ2).
    fh.write("\\newcommand{\\modelFigure}{%\n\\begin{tikzpicture}\n\\begin{axis}[modelaxis]\n")
    for line in model_plots:
        fh.write(line + "\n")
    for separator in (4, 9):
        fh.write(f"\\draw[black!25] (axis cs:{separator},\\pgfkeysvalueof{{/pgfplots/ymin}}) -- "
                 f"(axis cs:{separator},\\pgfkeysvalueof{{/pgfplots/ymax}});\n")
    fh.write("\\addlegendimage{only marks, mark=*, color=effortMedium}\\addlegendentry{medium}\n"
             "\\addlegendimage{only marks, mark=triangle*, color=effortHigh}\\addlegendentry{extra high}\n")
    fh.write("\\end{axis}\n\\end{tikzpicture}}\n")
    # Mean absolute differences on one scale (RQ1/RQ3).
    fh.write("\\newcommand{\\differenceFigure}{%\n\\begin{tikzpicture}\n\\begin{axis}[diffaxis]\n")
    for line in difference_plots:
        fh.write(line + "\n")
    fh.write(f"\\draw[dashed, black!70] (axis cs:{first_gap:.3f},0.5) -- (axis cs:{first_gap:.3f},3.5) "
             f"node[above, inner xsep=1pt, font=\\scriptsize] {{{EXPERTS}}};\n")
    fh.write("\\addlegendimage{only marks, mark=*, color=vendorClaude}\\addlegendentry{Claude}\n"
             "\\addlegendimage{only marks, mark=*, color=vendorGPT}\\addlegendentry{GPT}\n"
             "\\addlegendimage{only marks, mark=*, color=vendorGemma}\\addlegendentry{Gemma}\n"
             "\\addlegendimage{only marks, mark=*, color=vendorQwen}\\addlegendentry{Qwen}\n"
             "\\addlegendimage{only marks, mark=*, color=black!60}\\addlegendentry{medium}\n"
             "\\addlegendimage{only marks, mark=triangle*, color=black!60}\\addlegendentry{extra high}\n")
    fh.write("\\end{axis}\n\\end{tikzpicture}}\n")
    # Precision/recall of tradeoff effects per ADR and QA, one marker per run (RQ4).
    fh.write("\\newcommand{\\tradeoffFigure}{%\n\\begin{tikzpicture}\n\\begin{axis}[tradeoffaxis]\n")
    for line in scatter_plots:
        fh.write(line + "\n")
    fh.write("\\addlegendimage{only marks, mark=*, color=vendorClaude}\\addlegendentry{Claude}\n"
             "\\addlegendimage{only marks, mark=*, color=vendorGPT}\\addlegendentry{GPT}\n"
             "\\addlegendimage{only marks, mark=*, color=vendorGemma}\\addlegendentry{Gemma}\n"
             "\\addlegendimage{only marks, mark=*, color=vendorQwen}\\addlegendentry{Qwen}\n"
             "\\addlegendimage{only marks, mark=*, color=black!60}\\addlegendentry{medium}\n"
             "\\addlegendimage{only marks, mark=triangle*, color=black!60}\\addlegendentry{extra high}\n")
    fh.write("\\end{axis}\n\\end{tikzpicture}}\n")
print(f"Wrote {len(macros)} macros and {len(lines)} table rows to {out}")
