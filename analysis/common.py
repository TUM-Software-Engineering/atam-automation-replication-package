import json
import os
from pathlib import Path
import re
import sys

import pandas as pd

# Expert data of the replication package (see ../expert-ratings/README.md).
# EXPERT_RATINGS_DIR selects other data, e.g., the synthetic example in
# ../expert-ratings/synthetic/ (see make_synthetic_ratings.py).
DATA_DIR = Path(os.environ.get("EXPERT_RATINGS_DIR")
                or Path(__file__).resolve().parent.parent / "expert-ratings").resolve()
SYNTHETIC = (DATA_DIR / "SYNTHETIC").is_file()
if SYNTHETIC:
    print(f"WARNING: using SYNTHETIC expert ratings from {DATA_DIR}. "
          "All results are random and NOT the results of the paper.", file=sys.stderr)
CSV_PATH = DATA_DIR / "round-1-survey-export.csv"
ROUND_2_DIR = DATA_DIR / "round-2"
QUESTION_PATTERN = re.compile(r"ADR(\d+)(SC|P|A|D)(\d+)(EVAL|CONF|RISK|TEXT)")


def map_id_to_ground_truth(skill_id: str) -> str:
    split = skill_id.split("-")
    if split[0] == "ADR":
        return skill_id
    elif split[0] == "QA":
        raise ValueError("Cannot translate QA, use refinement instead")
    elif split[0] == "RF":
        if split[1] == "2.1":
            return "P"
        elif split[1] == "5.1":
            return "A"
        elif split[1] == "5.2":
            return "D"
        elif split[1] == "8.1":
            return "SC"
        else:
            raise ValueError(f"Unknown refinement {skill_id}")
    elif split[0] == "S":
        scenario = split[1].split(".")
        number = int(scenario[1])
        refinement_id = int(1 + (number - 1) / 3)
        refinement = map_id_to_ground_truth(f"RF-{scenario[0]}.{refinement_id}")
        scenario_number = (number - 1) % 3 + 1
        return f"{refinement}-{scenario_number}"
    elif split[0] == "SP":
        return f"{map_id_to_ground_truth("ADR-" + split[1])}/{map_id_to_ground_truth("S-" + split[2])}"
    elif split[0] == "T":
        return f"Tradeoff ADR-{split[1]}"
    elif split[0] == "RA":
        return f"{map_id_to_ground_truth("ADR-" + split[1])}/{map_id_to_ground_truth("RF-" + split[2])}"
    else:
        raise ValueError("Unknown ID prefix")

def load_run(folder: str | Path) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Return (sensitivity_points, risks) as a tuple of DataFrames.

    Concatenate sensitivity_points/ADR-n.json arrays in ADR-number order.
    Preserve values in the selected columns, including lists of related IDs.
    Add survey keys adr/qa/scenario to sensitivity points. Extract adr from
    decision_id; scenario_mapping supplies scenario_id/qa/scenario columns.
    Unmapped or unfilled qa/scenario values remain NA.
    """
    folder = Path(folder)
    sensitivity_points = []
    point_files = sorted(
        (folder / "sensitivity_points").glob("ADR-*.json"),
        key=lambda path: int(path.stem.removeprefix("ADR-")),
    )
    for path in point_files:
        with path.open(encoding="utf-8") as file:
            sensitivity_points.extend(json.load(file))

    sensitivity_points = pd.DataFrame(
        sensitivity_points,
        columns=["id", "decision_id", "scenario_id", "impact", "reasoning"],
    )
    sensitivity_points["adr"] = sensitivity_points["decision_id"].str.extract(
        r"^ADR-(\d+)$", expand=False
    ).astype("Int64")
    scenario_mapping = pd.DataFrame(
        [
            ("S-2.1", "P", 1),
            ("S-2.2", "P", 2),
            ("S-2.3", "P", 3),
            ("S-5.1", "A", 1),
            ("S-5.2", "A", 2),
            ("S-5.3", "A", 3),
            ("S-5.4", "D", 1),
            ("S-5.5", "D", 2),
            ("S-5.6", "D", 3),
            ("S-8.1", "SC", 1),
            ("S-8.2", "SC", 2),
            ("S-8.3", "SC", 3),
        ],
        columns=["scenario_id", "qa", "scenario"],
    ).astype({"scenario_id": "string", "qa": "string", "scenario": "Int64"})
    sensitivity_points = sensitivity_points.merge(
        scenario_mapping[["scenario_id", "qa", "scenario"]],
        on="scenario_id", how="left", sort=False, validate="many_to_one",
    )
    sensitivity_points = sensitivity_points.astype({"qa": "string", "scenario": "Int64"})

    with (folder / "risks.json").open(encoding="utf-8") as file:
        risks = json.load(file)

    risks = pd.DataFrame(
        risks,
        columns=[
            "id", "decision_id", "refinement_id", "sensitivity_point_ids",
            "risk_level", "description", "reasoning", "mitigating_decision_ids",
            "importance",
        ],
    )

    with (folder / "tradeoffs.json").open(encoding="utf-8") as file:
        tradeoffs = json.load(file)

    tradeoffs = pd.DataFrame(
        tradeoffs,
        columns=[
            "id", "decision_id", "positive_impacts", "negative_impacts"
        ]
    )
    tradeoffs["positive_impacts"] = tradeoffs["positive_impacts"].map(
        lambda x: [map_id_to_ground_truth(i).split("/")[1] for i in x]
    )
    tradeoffs["negative_impacts"] = tradeoffs["negative_impacts"].map(
        lambda x: [map_id_to_ground_truth(i).split("/")[1] for i in x]
    )

    return sensitivity_points, tradeoffs, risks


def merge_sensitivities_risks(
        sensitivities: pd.DataFrame, tradeoffs: pd.DataFrame, risks: pd.DataFrame,
) -> pd.DataFrame:
    """Join load_run results on sensitivity-point IDs.

    Keep every sensitivity point, with one row per matching risk and missing
    risk fields when none matches. Risk descriptions become risk_reasoning;
    sensitivity reasoning becomes impact_reasoning. Inputs are not modified.
    """
    risk_points = (
        risks[["sensitivity_point_ids", "risk_level", "description"]]
        .explode("sensitivity_point_ids")
        .dropna(subset=["sensitivity_point_ids"])
        .rename(columns={
            "sensitivity_point_ids": "id",
            "risk_level": "risk",
            "description": "risk_reasoning",
        })
    )
    result = sensitivities[
        ["id", "adr", "qa", "scenario", "impact", "reasoning"]
    ].rename(columns={"reasoning": "impact_reasoning"}).merge(
        risk_points, on="id", how="left", sort=False,
    )
    return result[
        ["id", "adr", "qa", "scenario", "impact", "impact_reasoning", "risk", "risk_reasoning"]
    ]


def load_survey(path: str | Path = CSV_PATH) -> pd.DataFrame:
    """Return one row per respondent, retaining metadata and timing columns.

    Drop INTRO and EXPL columns, including their corresponding timing fields.
    Empty cells are missing values. EVAL ratings are shifted by -10.
    """
    dataframe = pd.read_csv(
        path,
        encoding="utf-8-sig",
        keep_default_na=False,
        na_values=[""],
        usecols=lambda name: name not in {"INTRO", "INTROTime"}
                             and not name.endswith(("EXPL", "EXPLTime")),
    ).convert_dtypes()
    eval_columns = dataframe.columns[dataframe.columns.str.endswith("EVAL")]
    dataframe[eval_columns] = dataframe[eval_columns] - 10
    dataframe["RATER"] = dataframe["firstname"] + " " + dataframe["lastname"]
    if dataframe["RATER"].duplicated().any():
        raise ValueError("Rater full names must be unique for named exports.")
    return dataframe


def map_to_keys(wide: pd.DataFrame) -> pd.DataFrame:
    """Return one row per respondent/group with at least one response.

    Groups with no ratings or comment are omitted; zero counts as a response.
    EVAL, CONF, RISK, and TEXT are retained for each group.
    Raise ValueError if any group defined in the CSV has other than two rows.

    adr and scenario are the n and m in ADR{n}{qa}{m}. Metadata and
    timings remain in the wide DataFrame and can be joined using id.
    """
    groups = {}
    for column in wide.columns:
        match = QUESTION_PATTERN.fullmatch(column)
        if match:
            adr, qa, scenario, measure = match.groups()
            key = (int(adr), qa, int(scenario))
            groups.setdefault(key, {})[column] = measure

    frames = []
    for (adr, qa, scenario), columns in groups.items():
        frame = wide[["id", "RATER", *columns]].rename(columns=columns).copy()
        frame = frame.dropna(subset=list(columns.values()), how="all")
        frame.insert(1, "adr", adr)
        frame.insert(2, "qa", qa)
        frame.insert(3, "scenario", scenario)
        frames.append(frame)

    if not frames:
        raise ValueError("No ADR response columns found in the survey.")
    grouped = pd.concat(frames, ignore_index=True).convert_dtypes()

    # assert each group is there two times
    keys = ["adr", "qa", "scenario"]
    expected_groups = pd.MultiIndex.from_tuples(list(groups), names=keys)
    counts = (
        grouped.groupby(keys).size()
        .reindex(expected_groups, fill_value=0)
        .rename("response_count")
    )
    invalid = counts[counts != 2]
    if not invalid.empty:
        raise ValueError(
            "Expected exactly 2 responses per adr/qa/scenario group. "
            "Unexpected counts:\n" + invalid.to_string()
        )
    return grouped


def pair_responses(grouped: pd.DataFrame) -> pd.DataFrame:
    """Put two participants side by side with RATER1/EVAL1, RATER2/EVAL2, etc.

    RATER contains the full name. Within each group, participant ID determines
    the order of slots 1 and 2; a slot is not a fixed participant across groups.
    """
    keys = ["adr", "qa", "scenario"]
    measures = ["EVAL", "CONF", "RISK", "TEXT"]
    responses = grouped.copy()
    if responses["RATER"].isna().any():
        raise ValueError("Some responses have no matching participant name.")
    if responses.duplicated(keys + ["id"]).any():
        raise ValueError("A participant has multiple responses for the same group.")
    if responses.groupby(keys).size().ne(2).any():
        raise ValueError("Expected exactly two participants per group.")

    responses = responses.sort_values(keys + ["id"])
    responses["slot"] = responses.groupby(keys).cumcount() + 1
    fields = ["RATER", *measures]
    paired = responses.pivot(index=keys, columns="slot", values=fields)
    paired.columns = [f"{field}{slot}" for field, slot in paired.columns]
    paired = paired.reindex(columns=[f"{field}{slot}" for field in fields for slot in (1, 2)])
    return paired.reset_index().convert_dtypes()


def ground_truth(paired: pd.DataFrame) -> pd.DataFrame:
    """Return impact bounds, observed risk severity, and risk-presence judgments.

    Survey protocol: nonnegative impact implies no risk. After negative impact,
    an explicit risk rating is required; a missing rating is unknown, not zero.
    min_risk/max_risk summarize ONLY observed ratings after negative impacts.
    They describe conditional severity, not risk presence or expert consensus.
    Raw ratings, eligibility, and assessment flags retain their provenance.
    Effective bounds require two known judgments; risk_status distinguishes
    supported/rejected/disputed presence from genuinely unknown assessments.
    Impact bounds retain their existing definition. Input is not modified.
    """
    keys = ["adr", "qa", "scenario"]
    if paired[keys].isna().any().any() or paired.duplicated(keys).any():
        raise ValueError("Ground truth requires complete, unique survey keys.")
    result = paired.drop(columns=[
        f"{field}{slot}"
        for field in ("RATER", "CONF", "TEXT", "EVAL", "RISK")
        for slot in (1, 2)
    ]).copy()
    impact = paired[["EVAL1", "EVAL2"]]
    result["min_impact"] = impact.min(axis=1)
    result["max_impact"] = impact.max(axis=1)
    severity = pd.DataFrame(index=paired.index)
    for slot in (1, 2):
        evaluation = pd.to_numeric(paired[f"EVAL{slot}"], errors="raise").astype("Float64")
        risk = pd.to_numeric(paired[f"RISK{slot}"], errors="raise").astype("Float64")
        invalid = (risk.lt(0) | risk.mod(1).ne(0)).fillna(False)
        contradictory = (evaluation.ge(0) & risk.gt(0)).fillna(False)
        if invalid.any() or contradictory.any():
            raise ValueError("Risk ratings must be nonnegative integers and cannot be positive after nonnegative impact.")
        eligible = evaluation.lt(0)
        effective = risk.where(eligible).mask(evaluation.ge(0).fillna(False), 0)
        result[f"impact_rating{slot}"] = evaluation
        result[f"risk_rating{slot}"] = risk
        result[f"risk_assessed{slot}"] = risk.notna()
        result[f"risk_eligible{slot}"] = eligible
        result[f"effective_risk{slot}"] = effective
        result[f"risk_present{slot}"] = effective.gt(0)
        severity[slot] = risk.where(eligible.fillna(False))
    result["risk_severity_count"] = severity.notna().sum(axis=1)
    result["min_risk"] = severity.min(axis=1)
    result["max_risk"] = severity.max(axis=1)
    effective = result[["effective_risk1", "effective_risk2"]]
    complete = effective.notna().all(axis=1)
    result["min_effective_risk"] = effective.min(axis=1).where(complete)
    result["max_effective_risk"] = effective.max(axis=1).where(complete)
    result["risk_status"] = "unknown"
    result.loc[complete, "risk_status"] = "disputed"
    result.loc[complete & effective.gt(0).all(axis=1), "risk_status"] = "supported"
    result.loc[complete & effective.eq(0).all(axis=1), "risk_status"] = "rejected"
    return result.convert_dtypes()


def build_tradeoff_reference(
    ratings: pd.DataFrame,
) -> tuple[dict[str, set], dict[str, set], dict[str, set], dict[str, set]]:
    """Return all candidates and supported/disputed/rejected sets by level.

    Strict signs require both ratings to be nonzero with the same sign.
    Possible signs require at least one rating with that sign. Decisions
    require opposing witnesses in different QAs; associations also require
    their parent decision. Neutral cases remain rejected candidates.
    Missing/reversed bounds or duplicate keys raise ValueError.
    """
    keys = ["adr", "qa", "scenario"]
    bounds = ["min_impact", "max_impact"]
    if ratings[keys + bounds].isna().any().any() or ratings.duplicated(keys).any():
        raise ValueError("Reference needs unique keys and complete impact bounds.")
    if ratings["min_impact"].gt(ratings["max_impact"]).any():
        raise ValueError("Reference impact bounds are reversed.")
    universe = {level: set() for level in ("decision", "qa", "scenario")}
    certain = {"qa": set(), "scenario": set()}
    possible = {"qa": set(), "scenario": set()}
    for row in ratings.itertuples(index=False):
        decision, scenario = f"ADR-{row.adr}", f"{row.qa}-{row.scenario}"
        universe["decision"].add(decision)
        for sign in ("positive", "negative"):
            scenario_item = (decision, scenario, sign)
            qa_item = (decision, str(row.qa), sign)
            universe["scenario"].add(scenario_item)
            universe["qa"].add(qa_item)
            is_certain = row.min_impact > 0 if sign == "positive" else row.max_impact < 0
            is_possible = row.max_impact > 0 if sign == "positive" else row.min_impact < 0
            if is_certain:
                certain["scenario"].add(scenario_item)
                certain["qa"].add(qa_item)
            if is_possible:
                possible["scenario"].add(scenario_item)
                possible["qa"].add(qa_item)

    def competing_decisions(qa_items):
        # Opposing signs must have witnesses in different quality attributes.
        return {
            decision for decision in universe["decision"]
            if any(
                positive[1] != negative[1]
                for positive in qa_items if positive[0] == decision and positive[2] == "positive"
                for negative in qa_items if negative[0] == decision and negative[2] == "negative"
            )
        }

    supported_decisions = competing_decisions(certain["qa"])
    possible_decisions = competing_decisions(possible["qa"])
    supported = {"decision": supported_decisions}
    possible_items = {"decision": possible_decisions}
    for level in ("qa", "scenario"):
        # Associations describe tradeoffs, so their decision must also qualify.
        supported[level] = {item for item in certain[level] if item[0] in supported_decisions}
        possible_items[level] = {item for item in possible[level] if item[0] in possible_decisions}
    disputed = {level: possible_items[level] - supported[level] for level in universe}
    rejected = {level: universe[level] - possible_items[level] for level in universe}
    return universe, supported, disputed, rejected



def tradeoff_analysis(ratings: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return an all-ADR summary and all scenario details, without filtering.

    Counts describe strict positive/negative signs, neutral intervals, and
    other (disputed-sign) intervals. decision_status and the two signed
    association status columns follow build_tradeoff_reference, including
    parent-decision gating. Details are indexed by adr/rating_group/qa/scenario.
    The input is not modified.
    """
    _, supported, disputed, _ = build_tradeoff_reference(ratings)

    def status(item, level):
        if item in supported[level]:
            return "supported"
        return "disputed" if item in disputed[level] else "rejected"

    details = ratings.copy()
    details["rating_group"] = "other"
    details.loc[details["min_impact"].gt(0), "rating_group"] = "positive"
    details.loc[details["max_impact"].lt(0), "rating_group"] = "negative"
    details.loc[
        details["min_impact"].eq(0) & details["max_impact"].eq(0), "rating_group"
    ] = "neutral"
    details["decision_status"] = [
        status(f"ADR-{adr}", "decision") for adr in details["adr"]
    ]
    for sign in ("positive", "negative"):
        details[f"{sign}_status"] = [
            status((f"ADR-{row.adr}", f"{row.qa}-{row.scenario}", sign), "scenario")
            for row in details.itertuples(index=False)
        ]
    summary = (
        details.groupby(["adr", "rating_group"]).size()
        .unstack("rating_group", fill_value=0)
        .reindex(columns=["positive", "negative", "neutral", "other"], fill_value=0)
    )
    summary["total"] = summary.sum(axis=1)
    summary["decision_status"] = [
        status(f"ADR-{adr}", "decision") for adr in summary.index
    ]
    return summary, details.set_index(
        ["adr", "rating_group", "qa", "scenario"]
    ).sort_index()


def risk_analysis(
    ratings: pd.DataFrame,
) -> tuple[dict[tuple[int, str], pd.DataFrame], pd.DataFrame]:
    """Return ALL surveyed risk judgments, grouped by ADR/QA, without filtering.

    Requires the provenance/status fields produced by ground_truth; legacy
    bounds alone cannot distinguish conditional severity from risk absence.
    Supported witnesses establish group presence; all rejected establishes
    absence. Otherwise unknown assessments take precedence over disagreement.
    No severity aggregation across scenarios or tradeoff gating is performed.
    Details retain all reference fields and are indexed by adr/qa/scenario.
    """
    keys = ["adr", "qa", "scenario"]
    remaining = ratings.copy() if set(keys).issubset(ratings.columns) else ratings.reset_index()
    required = {*keys, "risk_status", "risk_present1", "risk_present2", "risk_severity_count"}
    if not required.issubset(remaining.columns):
        raise ValueError("Risk analysis requires the complete reference from ground_truth(); rebuild legacy bounds.")
    if remaining[keys].isna().any().any() or remaining.duplicated(keys).any():
        raise ValueError("Risk analysis requires complete, unique survey keys.")
    if not remaining["risk_status"].isin(["supported", "rejected", "disputed", "unknown"]).all():
        raise ValueError("Invalid risk status.")
    remaining = remaining.sort_values(keys).reset_index(drop=True)

    def aggregate_status(statuses):
        values = set(statuses)
        if "supported" in values:
            return "supported"
        if values == {"rejected"}:
            return "rejected"
        return "unknown" if "unknown" in values else "disputed"

    remaining["qa_risk_status"] = remaining.groupby(["adr", "qa"])["risk_status"].transform(aggregate_status)
    remaining["decision_risk_status"] = remaining.groupby("adr")["risk_status"].transform(aggregate_status)
    # A tradeoff detail's rating_group is unrelated to risk presence.
    remaining = remaining.drop(
        columns=["rating_group", "decision_status", "positive_status", "negative_status"],
        errors="ignore",
    )
    by_adr_qa = {
        (adr, qa): group.drop(columns=["adr", "qa"]).reset_index(drop=True)
        for (adr, qa), group in remaining.groupby(["adr", "qa"], sort=True)
    }
    return by_adr_qa, remaining.set_index(keys)


def analyze_ground_truth(
    ratings: pd.DataFrame,
) -> dict[str, pd.DataFrame | dict[tuple[int, str], pd.DataFrame]]:
    """Return the complete reference, tradeoff classifications, and risks.

    Every surveyed ADR/scenario remains in ground_truth and tradeoff_details.
    risk_details/risk_groups retain all surveyed cases, including rejected and
    unknown risks. risk_candidates is the non-rejected view for inspection.
    """
    tradeoff_summary, tradeoff_details = tradeoff_analysis(ratings)
    risk_groups, risk_details = risk_analysis(ratings)
    return {
        "ground_truth": ratings.copy(),
        "tradeoff_summary": tradeoff_summary,
        "tradeoff_details": tradeoff_details,
        "risk_groups": risk_groups,
        "risk_details": risk_details,
        "risk_candidates": risk_details.loc[risk_details["risk_status"].ne("rejected")].copy(),
    }


def update_with_round_2(
        dataframe: pd.DataFrame,
        input_dir: str | Path = ROUND_2_DIR,
) -> pd.DataFrame:
    """Return a copy with round-2 answers from each RATER.xlsx workbook.

    Read the first sheet, with a header row. Columns A:C identify
    adr/qa/scenario; D:G replace EVAL/CONF/RISK/TEXT, including blanks.
    Ignore later columns (the other rater's answers) and Excel lock files.
    Rows absent from the workbooks stay unchanged; no new rows are added.
    Reject missing keys, duplicates, and keys not present in dataframe.
    """
    keys = ["RATER", "adr", "qa", "scenario"]
    measures = ["EVAL", "CONF", "RISK", "TEXT"]
    missing = set(keys + measures) - set(dataframe.columns)
    if missing:
        raise ValueError(f"Missing dataframe columns: {sorted(missing)}")
    if dataframe[keys].isna().any().any() or dataframe.duplicated(keys).any():
        raise ValueError("Dataframe needs complete, unique RATER/ADR/QA/Scenario keys.")

    input_dir = Path(input_dir)
    if not input_dir.is_dir():
        raise FileNotFoundError(f"Review directory not found: {input_dir}")
    files = sorted(
        path for path in input_dir.iterdir()
        if path.is_file() and path.suffix.lower() == ".xlsx"
        and not path.name.startswith("~$")
    )
    if not files:
        raise FileNotFoundError(f"No reviewed .xlsx files found in {input_dir}")

    frames = []
    for path in files:
        review = pd.read_excel(path, sheet_name=0, keep_default_na=False, na_values=[""])
        if review.shape[1] < 7:
            raise ValueError(f"{path.name}: expected at least seven columns.")
        review = review.iloc[:, :7].copy()
        review.columns = keys[1:] + measures
        review = review.dropna(how="all")
        review.insert(0, "RATER", path.stem)
        if review[keys].isna().any().any():
            raise ValueError(f"{path.name}: missing ADR/QA/Scenario keys.")
        for field in ["adr", "scenario", *measures[:3]]:
            review[field] = pd.to_numeric(review[field], errors="raise")
        # The exporter uses this label to display missing rationale text.
        review["TEXT"] = review["TEXT"].replace("<No Rationale Given>", pd.NA)
        frames.append(review)

    updates = pd.concat(frames, ignore_index=True).convert_dtypes()
    if updates.duplicated(keys).any():
        raise ValueError("Reviewed workbooks contain duplicate RATER/ADR/QA/Scenario keys.")
    original_keys = pd.MultiIndex.from_frame(dataframe[keys])
    update_keys = pd.MultiIndex.from_frame(updates[keys])
    unknown = update_keys.difference(original_keys)
    if len(unknown):
        raise ValueError(f"Reviewed keys not found in dataframe: {unknown.tolist()}")

    # Reindex by keys, not workbook row order or the dataframe's index labels.
    aligned = updates.set_index(keys).reindex(original_keys)
    matched = original_keys.isin(update_keys)
    result = dataframe.copy()
    for field in measures:
        values = result[field].astype(object).to_numpy(copy=True)
        values[matched] = aligned[field].to_numpy()[matched]
        result[field] = pd.Series(values, index=result.index).convert_dtypes()
    return result


# ---------------------------------------------------------------------------
# Scoring of agent tradeoffs and risks against the expert reference (RQ4).
# Shared by rq4-tradeoff-risk-analysis.ipynb and paper_numbers.py.
# ---------------------------------------------------------------------------

LEVELS = ("decision", "qa", "scenario")


def set_scores(reference: set, predicted: set) -> dict:
    """Return TP/FP/FN and precision/recall/F1; undefined scores are 0."""
    tp, fp, fn = len(reference & predicted), len(predicted - reference), len(reference - predicted)
    return {
        "reference": len(reference), "predicted": len(predicted),
        "tp": tp, "fp": fp, "fn": fn,
        "precision": tp / (tp + fp) if tp + fp else 0.0,
        "recall": tp / (tp + fn) if tp + fn else 0.0,
        "f1": 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else 0.0,
    }


def tradeoff_predictions(
        tradeoffs: pd.DataFrame,
        positive_column: str = "positive_impacts",
        negative_column: str = "negative_impacts",
) -> dict[str, set]:
    """Return a run's tradeoffs as decision, signed ADR/QA, and signed scenario items.

    Complete prediction lists are aggregated before any reference mask is
    applied. Scenario IDs must look like "A-1" (as produced by load_run).
    """
    if tradeoffs["decision_id"].isna().any():
        raise ValueError("Tradeoffs contain missing decision IDs.")
    items = {"decision": set(tradeoffs["decision_id"]), "qa": set(), "scenario": set()}
    for _, row in tradeoffs.iterrows():
        for sign, column in (("positive", positive_column), ("negative", negative_column)):
            if not isinstance(row[column], (list, tuple)):
                raise ValueError(f"{row.decision_id}: {column} must contain a list.")
            for scenario in row[column]:
                if not isinstance(scenario, str) or not re.fullmatch(r"[A-Z]+-[1-9][0-9]*", scenario):
                    raise ValueError(f"Invalid scenario ID: {scenario!r}")
                items["scenario"].add((row.decision_id, scenario, sign))
                items["qa"].add((row.decision_id, scenario.rsplit("-", 1)[0], sign))
    return items


def score_tradeoff_run(
        predicted: dict[str, set],
        universe: dict[str, set],
        supported: dict[str, set],
        disputed: dict[str, set],
        run_name: str = "run",
) -> tuple[list[dict], list[dict]]:
    """Score one run per level; disputed items are neither credited nor penalized.

    Returns (score rows, match rows). Predictions outside the surveyed
    universe raise ValueError. Prediction coverage is NaN without predictions.
    """
    scores, matches = [], []
    for level in LEVELS:
        unknown = predicted[level] - universe[level]
        if unknown:
            raise ValueError(f"{run_name}: {level} predictions outside surveyed universe: {unknown}")
        disputed_selected = predicted[level] & disputed[level]
        scored = predicted[level] - disputed[level]
        scores.append({
            "level": level,
            **set_scores(supported[level], scored),
            "raw_predicted": len(predicted[level]),
            "disputed_selected": len(disputed_selected),
            "prediction_coverage": len(scored) / len(predicted[level]) if predicted[level] else float("nan"),
        })
        matches.append({
            "level": level,
            "matched": sorted(supported[level] & scored),
            "extra": sorted(scored - supported[level]),
            "missing": sorted(supported[level] - scored),
            "disputed_selected": sorted(disputed_selected),
        })
    return scores, matches


def build_risk_reference(risk_details: pd.DataFrame) -> dict:
    """Return risk statuses per level, status sets, and the expert-concern union.

    risk_details is the second result of risk_analysis (indexed or not).
    Items: decision "ADR-n", ADR/QA ("ADR-n", "A"), scenario ("ADR-n", "A-1").
    The union contains every item for which at least one expert reports a risk.
    """
    rows = risk_details.reset_index() if "adr" not in risk_details.columns else risk_details
    status_by_level = {
        "decision": {f"ADR-{adr}": group["decision_risk_status"].iloc[0]
                     for adr, group in rows.groupby("adr")},
        "qa": {(f"ADR-{adr}", qa): group["qa_risk_status"].iloc[0]
               for (adr, qa), group in rows.groupby(["adr", "qa"])},
        "scenario": {(f"ADR-{row.adr}", f"{row.qa}-{row.scenario}"): row.risk_status
                     for row in rows.itertuples(index=False)},
    }
    sets = {
        status: {level: {item for item, label in items.items() if label == status}
                 for level, items in status_by_level.items()}
        for status in ("supported", "rejected", "disputed", "unknown")
    }
    union_scenarios = {
        (f"ADR-{row.adr}", f"{row.qa}-{row.scenario}")
        for row in rows.itertuples(index=False)
        if (pd.notna(row.risk_present1) and row.risk_present1)
        or (pd.notna(row.risk_present2) and row.risk_present2)
    }
    return {
        "status_by_level": status_by_level,
        "universe": {level: set(items) for level, items in status_by_level.items()},
        "sets": sets,
        "union": {
            "scenario": union_scenarios,
            "qa": {(adr, scenario.rsplit("-", 1)[0]) for adr, scenario in union_scenarios},
            "decision": {adr for adr, _ in union_scenarios},
        },
    }


def risk_predictions(risks: pd.DataFrame, reference: dict, known_points: set | None = None) -> dict[str, set]:
    """Return a run's risks (risk_level > 0) per level, with validated links.

    known_points, if given, must contain every linked sensitivity-point ID.
    """
    if known_points is not None:
        referenced = {point for points in risks["sensitivity_point_ids"] for point in points}
        if referenced - known_points:
            raise ValueError(f"Risk links reference absent sensitivity points: {referenced - known_points}")
    if risks[["decision_id", "refinement_id", "risk_level"]].isna().any().any():
        raise ValueError("Risk records require decision/refinement IDs and numeric levels.")
    levels = pd.to_numeric(risks["risk_level"], errors="raise")
    if (levels.lt(0) | levels.mod(1).ne(0)).any():
        raise ValueError("Risk levels must be nonnegative integers.")
    if risks.duplicated(["decision_id", "refinement_id"]).any():
        raise ValueError("Multiple risk records for one ADR/QA require explicit aggregation.")
    universe = reference["universe"]
    predicted = {level: set() for level in LEVELS}
    for row in risks.loc[levels.gt(0)].itertuples(index=False):
        qa = map_id_to_ground_truth(row.refinement_id)
        if (row.decision_id, qa) not in universe["qa"]:
            raise ValueError(f"Unsurveyed risk record: {row.decision_id}/{qa}")
        predicted["decision"].add(row.decision_id)
        predicted["qa"].add((row.decision_id, qa))
        if not isinstance(row.sensitivity_point_ids, (list, tuple)):
            raise ValueError("Risk sensitivity-point links must be lists.")
        for point in row.sensitivity_point_ids:
            adr, scenario = map_id_to_ground_truth(point).split("/")
            if adr != row.decision_id or scenario.rsplit("-", 1)[0] != qa:
                raise ValueError(f"Risk link contradicts its ADR/QA: {point}")
            if (adr, scenario) not in universe["scenario"]:
                raise ValueError(f"Risk link outside surveyed universe: {point}")
            predicted["scenario"].add((adr, scenario))
    return predicted


def _risk_evaluation(reference: dict, level: str, evaluation: str) -> tuple[set, set]:
    """Return (positives, ignored items) for the consensus or expert-union evaluation."""
    sets = reference["sets"]
    if evaluation == "consensus":
        return sets["supported"][level], sets["disputed"][level] | sets["unknown"][level]
    if evaluation == "expert_union":
        positives = reference["union"][level]
        return positives, sets["unknown"][level] - positives
    raise ValueError(f"Unknown evaluation: {evaluation}")


def score_risk_run(predicted: dict[str, set], reference: dict) -> tuple[list[dict], list[dict]]:
    """Score one run per level against the consensus and the expert-concern union."""
    sets = reference["sets"]
    scores, matches = [], []
    for level in LEVELS:
        disputed = predicted[level] & sets["disputed"][level]
        unknown = predicted[level] & sets["unknown"][level]
        for evaluation in ("consensus", "expert_union"):
            positives, ignored = _risk_evaluation(reference, level, evaluation)
            scored = predicted[level] - ignored
            scores.append({
                "level": level, "evaluation": evaluation,
                **set_scores(positives, scored),
                "raw_predicted": len(predicted[level]),
                "excluded_predictions": len(predicted[level] & ignored),
                "disputed_selected": len(disputed), "unknown_selected": len(unknown),
                "prediction_coverage": len(scored) / len(predicted[level]) if predicted[level] else float("nan"),
            })
            matches.append({
                "level": level, "evaluation": evaluation,
                "matched": sorted(positives & scored), "extra": sorted(scored - positives),
                "missing": sorted(positives - scored), "disputed_selected": sorted(disputed),
                "unknown_selected": sorted(unknown),
            })
    return scores, matches


def risk_constant_baselines(reference: dict) -> list[dict]:
    """Score reporting no risks and reporting every scorable candidate."""
    rows = []
    for evaluation in ("consensus", "expert_union"):
        for level in LEVELS:
            positives, ignored = _risk_evaluation(reference, level, evaluation)
            everything = reference["universe"][level] - ignored
            for label, predicted in (("no risks", set()), ("all candidates", everything)):
                rows.append({"evaluation": evaluation, "level": level, "baseline": label,
                             **set_scores(positives, predicted)})
    return rows
