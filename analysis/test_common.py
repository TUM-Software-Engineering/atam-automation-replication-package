"""Regression checks for tradeoff reference semantics and independent risks."""
import unittest

import pandas as pd

from common import (
    analyze_ground_truth, build_risk_reference, build_tradeoff_reference, ground_truth, risk_analysis,
    risk_constant_baselines, risk_predictions, score_risk_run, score_tradeoff_run, tradeoff_analysis,
    tradeoff_predictions,
)


def ratings(rows):
    return pd.DataFrame(rows, columns=[
        "adr", "qa", "scenario", "min_impact", "max_impact", "min_risk", "max_risk",
    ]).convert_dtypes()


def paired_ratings(rows):
    frame = pd.DataFrame(rows, columns=["adr", "qa", "scenario", "EVAL1", "EVAL2", "RISK1", "RISK2"])
    for field in ("RATER", "CONF", "TEXT"):
        for slot in (1, 2):
            frame[f"{field}{slot}"] = pd.NA
    return frame.convert_dtypes()


class TradeoffReferenceTests(unittest.TestCase):
    def test_neutral_and_one_sided_decisions_remain_negative_candidates(self):
        frame = ratings([(1, "A", 1, 1, 2, None, None), (1, "P", 1, 0, 0, None, None)])
        original = frame.copy(deep=True)
        universe, supported, disputed, rejected = build_tradeoff_reference(frame)
        self.assertEqual(universe["decision"], {"ADR-1"})
        self.assertEqual(rejected["scenario"], universe["scenario"])
        self.assertFalse(supported["decision"] | disputed["decision"])
        summary, details = tradeoff_analysis(frame)
        self.assertEqual(summary.loc[1, "total"], 2)
        self.assertEqual(summary.loc[1, "neutral"], 1)
        self.assertEqual(summary.loc[1, "decision_status"], "rejected")
        self.assertEqual(len(details), len(frame))
        pd.testing.assert_frame_equal(frame, original)

    def test_zero_endpoint_disputes_sign_and_parent_gates_associations(self):
        frame = ratings([(1, "A", 1, 0, 2, 0, 0), (1, "P", 1, -2, -1, 1, 2)])
        _, supported, disputed, rejected = build_tradeoff_reference(frame)
        self.assertEqual(disputed["decision"], {"ADR-1"})
        self.assertFalse(supported["scenario"])
        self.assertIn(("ADR-1", "P-1", "negative"), disputed["scenario"])
        self.assertIn(("ADR-1", "A-1", "negative"), rejected["scenario"])

    def test_opposing_witnesses_must_be_in_different_qas(self):
        frame = ratings([(1, "A", 1, 1, 2, 0, 0), (1, "A", 2, -2, -1, 1, 2)])
        self.assertEqual(build_tradeoff_reference(frame)[3]["decision"], {"ADR-1"})
        frame.loc[1, "qa"] = "P"
        self.assertEqual(build_tradeoff_reference(frame)[1]["decision"], {"ADR-1"})

    def test_qa_support_aggregates_before_classification(self):
        frame = ratings([
            (1, "A", 1, 1, 2, 0, 0), (1, "A", 2, -1, 1, 0, 1),
            (1, "P", 1, -2, -1, 1, 2),
        ])
        _, supported, disputed, _ = build_tradeoff_reference(frame)
        self.assertIn(("ADR-1", "A", "positive"), supported["qa"])
        self.assertIn(("ADR-1", "A-2", "positive"), disputed["scenario"])

    def test_invalid_reference_rejected(self):
        valid = ratings([(1, "A", 1, 1, 2, 0, 0)])
        for invalid in (pd.concat([valid, valid]), valid.assign(min_impact=3),
                        valid.assign(max_impact=pd.NA)):
            with self.subTest(frame=invalid), self.assertRaises(ValueError):
                build_tradeoff_reference(invalid)

    def test_negative_only_decision_keeps_risks_and_unknowns(self):
        frame = ground_truth(paired_ratings([
            (1, "A", 1, -2, -1, 1, 2), (1, "A", 2, -1, 0, None, None),
            (1, "P", 1, -1, 0, 0, 0), (2, "A", 1, 0, 0, None, None),
            (2, "P", 1, 0, 2, None, None),
        ]))
        result = analyze_ground_truth(frame)
        self.assertEqual(result["tradeoff_summary"].loc[1, "decision_status"], "rejected")
        self.assertEqual(len(result["risk_details"]), 5)
        self.assertEqual(list(result["risk_candidates"].index), [(1, "A", 1), (1, "A", 2)])
        self.assertTrue(pd.isna(result["risk_details"].loc[(1, "A", 2), "max_risk"]))
        pd.testing.assert_frame_equal(risk_analysis(result["tradeoff_details"])[1],
                                      result["risk_details"])


class RiskReferenceTests(unittest.TestCase):
    def setUp(self):
        self.paired = paired_ratings([
            (1, "A", 1, -1, -2, 1, 2),
            (1, "A", 2, 0, -1, None, 2),
            (1, "P", 1, -1, 0, None, None),
            (2, "A", 1, 1, 0, None, None),
            (2, "P", 1, -1, 0, 0, None),
            (3, "A", 1, -1, -1, 0, 1),
        ])

    def test_observed_severity_is_separate_from_presence(self):
        original = self.paired.copy(deep=True)
        truth = ground_truth(self.paired)
        self.assertEqual(list(truth.risk_status), ["supported", "disputed", "unknown", "rejected", "rejected", "disputed"])
        row = truth.iloc[1]
        self.assertEqual((row.min_risk, row.max_risk, row.risk_severity_count), (2, 2, 1))
        self.assertEqual((row.effective_risk1, row.effective_risk2), (0, 2))
        self.assertTrue(pd.isna(row.risk_rating1))
        self.assertFalse(row.risk_assessed1)
        self.assertFalse(row.risk_eligible1)
        self.assertTrue(pd.isna(truth.iloc[2].min_effective_risk))
        self.assertTrue(pd.isna(truth.iloc[3].min_risk))
        self.assertEqual(truth.iloc[3].max_effective_risk, 0)
        self.assertEqual(truth.iloc[4].max_risk, 0)
        pd.testing.assert_frame_equal(self.paired, original)

    def test_complete_universe_and_group_statuses(self):
        truth = ground_truth(self.paired)
        groups, details = risk_analysis(truth)
        self.assertEqual(len(details), len(truth))
        self.assertEqual(len(groups), 5)
        self.assertEqual(details.loc[(1, "A", 2), "qa_risk_status"], "supported")
        self.assertEqual(details.loc[(1, "P", 1), "qa_risk_status"], "unknown")
        self.assertEqual(details.loc[(2, "P", 1), "decision_risk_status"], "rejected")
        self.assertEqual(details.loc[(3, "A", 1), "decision_risk_status"], "disputed")

    def test_invalid_ratings_and_legacy_bounds_fail_explicitly(self):
        for invalid in (self.paired.assign(RISK1=-1), self.paired.assign(RISK1=0.5),
                        self.paired.assign(EVAL1=1, RISK1=1),
                        pd.concat([self.paired, self.paired])):
            with self.subTest(), self.assertRaises(ValueError):
                ground_truth(invalid)
        with self.assertRaisesRegex(ValueError, "rebuild legacy bounds"):
            risk_analysis(ratings([(1, "A", 1, -1, 0, 0, 1)]))

    def test_missing_impact_is_not_interpreted_as_no_risk(self):
        truth = ground_truth(self.paired.iloc[[0]].assign(EVAL1=pd.NA))
        self.assertEqual(truth.iloc[0].risk_status, "unknown")
        self.assertTrue(pd.isna(truth.iloc[0].risk_present1))


class TradeoffScoringTests(unittest.TestCase):
    def setUp(self):
        frame = ratings([
            (1, "A", 1, 1, 2, None, None), (1, "P", 1, -1, -1, None, None),
            (1, "D", 1, -1, 1, None, None), (2, "A", 1, 0, 0, None, None),
        ])
        self.universe, self.supported, self.disputed, _ = build_tradeoff_reference(frame)

    def test_predictions_cover_all_levels_with_signs(self):
        tradeoffs = pd.DataFrame([{"decision_id": "ADR-1", "positive_impacts": ["A-1"],
                                   "negative_impacts": ["P-1", "D-1"]}])
        predicted = tradeoff_predictions(tradeoffs)
        self.assertEqual(predicted["decision"], {"ADR-1"})
        self.assertEqual(predicted["qa"], {("ADR-1", "A", "positive"), ("ADR-1", "P", "negative"),
                                           ("ADR-1", "D", "negative")})
        self.assertIn(("ADR-1", "D-1", "negative"), predicted["scenario"])

    def test_disputed_items_are_neither_credited_nor_penalized(self):
        predicted = {"decision": {"ADR-1", "ADR-2"},
                     "qa": {("ADR-1", "A", "positive"), ("ADR-1", "D", "negative")},
                     "scenario": set()}
        scores, matches = score_tradeoff_run(predicted, self.universe, self.supported, self.disputed)
        qa = next(row for row in scores if row["level"] == "qa")
        self.assertEqual((qa["tp"], qa["fp"], qa["fn"], qa["disputed_selected"]), (1, 0, 1, 1))
        decision = next(row for row in scores if row["level"] == "decision")
        self.assertEqual((decision["tp"], decision["fp"]), (1, 1))
        self.assertTrue(pd.isna(next(row for row in scores if row["level"] == "scenario")["prediction_coverage"]))
        self.assertEqual(next(row for row in matches if row["level"] == "qa")["disputed_selected"],
                         [("ADR-1", "D", "negative")])

    def test_predictions_outside_the_universe_fail(self):
        predicted = {"decision": {"ADR-9"}, "qa": set(), "scenario": set()}
        with self.assertRaisesRegex(ValueError, "outside surveyed universe"):
            score_tradeoff_run(predicted, self.universe, self.supported, self.disputed)


class RiskScoringTests(unittest.TestCase):
    def setUp(self):
        truth = ground_truth(paired_ratings([
            (1, "D", 1, -1, -1, 1, 2),     # both experts report a risk: supported
            (1, "D", 2, -1, 0, 1, None),   # one expert reports a risk: disputed
            (2, "D", 1, 0, 0, None, None),  # no impact, no risk: rejected
        ]))
        self.reference = build_risk_reference(risk_analysis(truth)[1])

    def risks(self, rows):
        return pd.DataFrame(rows, columns=["decision_id", "refinement_id", "sensitivity_point_ids", "risk_level"])

    def test_reference_statuses_and_union(self):
        self.assertEqual(self.reference["sets"]["supported"]["scenario"], {("ADR-1", "D-1")})
        self.assertEqual(self.reference["sets"]["disputed"]["scenario"], {("ADR-1", "D-2")})
        self.assertEqual(self.reference["union"]["scenario"], {("ADR-1", "D-1"), ("ADR-1", "D-2")})
        self.assertEqual(self.reference["sets"]["supported"]["qa"], {("ADR-1", "D")})

    def test_only_positive_risk_levels_are_predictions(self):
        predicted = risk_predictions(self.risks([
            ("ADR-1", "RF-5.2", ["SP-1-5.4", "SP-1-5.5"], 2),
            ("ADR-2", "RF-5.2", ["SP-2-5.4"], 0),
        ]), self.reference)
        self.assertEqual(predicted["scenario"], {("ADR-1", "D-1"), ("ADR-1", "D-2")})
        self.assertEqual(predicted["decision"], {"ADR-1"})

    def test_consensus_ignores_disputed_and_union_counts_them(self):
        predicted = risk_predictions(self.risks([
            ("ADR-1", "RF-5.2", ["SP-1-5.4", "SP-1-5.5"], 2),
            ("ADR-2", "RF-5.2", ["SP-2-5.4"], 1),
        ]), self.reference)
        scores, _ = score_risk_run(predicted, self.reference)
        get = lambda evaluation: next(row for row in scores
                                      if row["level"] == "scenario" and row["evaluation"] == evaluation)
        self.assertEqual((get("consensus")["tp"], get("consensus")["fp"]), (1, 1))
        self.assertEqual((get("expert_union")["tp"], get("expert_union")["fp"]), (2, 1))

    def test_links_must_match_their_record(self):
        with self.assertRaisesRegex(ValueError, "contradicts"):
            risk_predictions(self.risks([("ADR-1", "RF-5.2", ["SP-2-5.4"], 1)]), self.reference)
        with self.assertRaisesRegex(ValueError, "absent sensitivity points"):
            risk_predictions(self.risks([("ADR-1", "RF-5.2", ["SP-1-5.4"], 1)]), self.reference,
                             known_points=set())

    def test_constant_baselines(self):
        rows = risk_constant_baselines(self.reference)
        everything = next(row for row in rows if row["evaluation"] == "consensus"
                          and row["level"] == "scenario" and row["baseline"] == "all candidates")
        self.assertEqual((everything["tp"], everything["fp"]), (1, 1))


if __name__ == "__main__":
    unittest.main()
