"""Tests for the Northbridge University internship credit rule checker.

Written before the checker itself. All data is fictional.
"""
import unittest

from rule_checker import check_rules


def facts(duration=None, hours=30, stipend_status="paid", amount=15000, sponsor=None):
    """Build a facts dict. duration is a list of (weeks, source) pairs."""
    if duration is None:
        duration = [(10, "offer_letter")]
    return {
        "duration_weeks": [{"value": w, "source": s} for w, s in duration],
        "hours_per_week": hours,
        "stipend": {"status": stipend_status, "amount": amount},
        "faculty_sponsor": sponsor,
    }


class NorthbridgeRuleTests(unittest.TestCase):

    def test_1_confirmed_paid_is_eligible(self):
        result = check_rules(facts())
        self.assertEqual(result["rules"]["duration"]["result"], "pass")
        self.assertEqual(result["rules"]["hours"]["result"], "pass")
        self.assertEqual(result["rules"]["stipend"]["result"], "pass")
        self.assertEqual(result["outcome"], "eligible")

    def test_2_stipend_missing_waits_on_info(self):
        result = check_rules(facts(stipend_status=None, amount=None))
        self.assertEqual(result["rules"]["duration"]["result"], "pass")
        self.assertEqual(result["rules"]["hours"]["result"], "pass")
        self.assertEqual(result["rules"]["stipend"]["result"], "unknown")
        self.assertEqual(result["outcome"], "waiting_on_info")
        self.assertIn("stipend", result["missing"])

    def test_3_explicitly_unpaid_no_sponsor_not_eligible(self):
        result = check_rules(facts(stipend_status="unpaid", amount=0, sponsor=False))
        self.assertEqual(result["rules"]["duration"]["result"], "pass")
        self.assertEqual(result["rules"]["hours"]["result"], "pass")
        self.assertEqual(result["rules"]["stipend"]["result"], "fail")
        self.assertEqual(result["outcome"], "not_eligible")
        self.assertEqual(result["missing"], [])

    def test_4_conflicting_duration_needs_human_review(self):
        result = check_rules(facts(duration=[(12, "offer_letter"), (6, "email")]))
        self.assertEqual(result["rules"]["duration"]["result"], "conflict")
        self.assertEqual(result["rules"]["hours"]["result"], "pass")
        self.assertEqual(result["rules"]["stipend"]["result"], "pass")
        self.assertEqual(result["outcome"], "needs_human_review")
        self.assertEqual(
            result["conflicts"][0]["values"],
            [{"value": 12, "source": "offer_letter"}, {"value": 6, "source": "email"}],
        )

    def test_5_conflict_plus_missing_goes_to_review_and_keeps_missing(self):
        result = check_rules(facts(duration=[(12, "offer_letter"), (6, "email")],
                                   stipend_status=None, amount=None))
        self.assertEqual(result["rules"]["duration"]["result"], "conflict")
        self.assertEqual(result["rules"]["stipend"]["result"], "unknown")
        self.assertEqual(result["outcome"], "needs_human_review")
        self.assertIn("stipend", result["missing"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
