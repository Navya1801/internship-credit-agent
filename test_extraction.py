"""Tests for the extraction layer. All companies, people and offers are fictional."""
import unittest

from extraction import FakeExtractor, extract_evidence, run_case
from workflow import build_graph

LETTER_PAID = {
    "doc_id": "NB-002/offer_letter", "kind": "offer_letter",
    "text": ("Lumen Robotics is pleased to offer you a Software Intern role for 12 weeks "
             "starting 5 January. You will work 30 hours per week. "
             "A stipend of ₹15,000 per month will be paid."),
}
LETTER_NO_PAY = {
    "doc_id": "NB-003/offer_letter", "kind": "offer_letter",
    "text": ("Saffron Analytics offers you a Data Intern role for 10 weeks. "
             "You will work 30 hours per week."),
}
EMAIL_CORRECTION = {
    "doc_id": "NB-002/email_hr", "kind": "email",
    "text": "Quick correction: the internship will run for 6 weeks, not 12.",
}
LETTER_UNPAID = {
    "doc_id": "NB-005/offer_letter", "kind": "offer_letter",
    "text": ("Kestrel Labs offers you a Research Intern role for 10 weeks at 30 hours per week. "
             "This is an unpaid internship and the stipend is ₹0."),
}
LETTER_HEDGED = {
    "doc_id": "NB-006/offer_letter", "kind": "offer_letter",
    "text": "The stipend may be ₹10,000 per month, to be confirmed after joining.",
}

PAID_CLAIMS = [
    {"field": "duration_weeks", "value": 12, "quote": "for 12 weeks"},
    {"field": "hours_per_week", "value": 30, "quote": "30 hours per week"},
    {"field": "stipend", "value": {"status": "paid", "amount": 15000, "period": "month"},
     "quote": "A stipend of ₹15,000 per month"},
]


def graph_config(name):
    return build_graph(), {"configurable": {"thread_id": f"test-{name}"}}


class ExtractionTests(unittest.TestCase):

    # ----- the original four -----

    def test_stated_pay_is_accepted(self):
        out = extract_evidence([LETTER_PAID], FakeExtractor({LETTER_PAID["doc_id"]: PAID_CLAIMS}))
        self.assertEqual(out.rejected, [])
        stipend = [e for e in out.accepted if e["field"] == "stipend"]
        self.assertEqual(stipend[0]["value"], {"status": "paid", "amount": 15000, "period": "month"})
        self.assertEqual(stipend[0]["source"], "NB-002/offer_letter")
        self.assertEqual(stipend[0]["quote"], "A stipend of ₹15,000 per month")

        graph, cfg = graph_config("stated")
        state, _ = run_case(graph, "NB-002", [LETTER_PAID],
                            FakeExtractor({LETTER_PAID["doc_id"]: PAID_CLAIMS}), cfg)
        self.assertEqual(state["recommendation"], "eligible")

    def test_unstated_pay_stays_missing(self):
        claims = {LETTER_NO_PAY["doc_id"]: [
            {"field": "duration_weeks", "value": 10, "quote": "for 10 weeks"},
            {"field": "hours_per_week", "value": 30, "quote": "30 hours per week"},
        ]}
        graph, cfg = graph_config("unstated")
        state, out = run_case(graph, "NB-003", [LETTER_NO_PAY], FakeExtractor(claims), cfg)
        self.assertFalse(any(e["field"] == "stipend" for e in out.accepted))
        self.assertIn("__interrupt__", state)
        self.assertEqual(state["check"]["outcome"], "waiting_on_info")
        self.assertIn("stipend", state["check"]["missing"])

    def test_conflicting_duration_across_two_sources(self):
        claims = {
            LETTER_PAID["doc_id"]: PAID_CLAIMS,
            EMAIL_CORRECTION["doc_id"]: [
                {"field": "duration_weeks", "value": 6, "quote": "run for 6 weeks"}],
        }
        graph, cfg = graph_config("conflict")
        state, out = run_case(graph, "NB-002", [LETTER_PAID, EMAIL_CORRECTION],
                              FakeExtractor(claims), cfg)
        durations = [(e["value"], e["source"]) for e in out.accepted if e["field"] == "duration_weeks"]
        self.assertEqual(durations, [(12, "NB-002/offer_letter"), (6, "NB-002/email_hr")])
        self.assertEqual(state["recommendation"], "needs_human_review")

    def test_claim_with_no_matching_quote_is_rejected(self):
        claims = {LETTER_PAID["doc_id"]: [
            {"field": "stipend", "value": {"status": "paid", "amount": 20000, "period": "month"},
             "quote": "A stipend of ₹20,000 per month"}]}
        out = extract_evidence([LETTER_PAID], FakeExtractor(claims))
        self.assertEqual(out.accepted, [])
        self.assertEqual(out.rejected[0]["reason"], "quote not found in the source document")

    # ----- new for step 5 -----

    def test_negated_number_does_not_validate(self):
        claims = {EMAIL_CORRECTION["doc_id"]: [
            {"field": "duration_weeks", "value": 12, "quote": "12"},
            {"field": "duration_weeks", "value": 6, "quote": "6 weeks"},
        ]}
        out = extract_evidence([EMAIL_CORRECTION], FakeExtractor(claims))
        self.assertEqual([e["value"] for e in out.accepted], [6])
        self.assertEqual(len(out.rejected), 1)
        self.assertEqual(out.rejected[0]["claim"]["value"], 12)
        self.assertIn("negates 12", out.rejected[0]["reason"])

    def test_zero_rupees_is_explicitly_unpaid(self):
        claims = {LETTER_UNPAID["doc_id"]: [
            {"field": "stipend", "value": {"status": "unpaid", "amount": 0},
             "quote": "the stipend is ₹0"},
            {"field": "stipend", "value": {"status": "paid", "amount": 0, "period": "month"},
             "quote": "₹0"},
        ]}
        out = extract_evidence([LETTER_UNPAID], FakeExtractor(claims))
        self.assertEqual(out.accepted[0]["value"], {"status": "unpaid", "amount": 0})
        self.assertEqual(len(out.rejected), 1)
        self.assertIn("unpaid", out.rejected[0]["reason"])

    def test_ambiguous_wording_is_rejected(self):
        claims = {LETTER_HEDGED["doc_id"]: [
            {"field": "stipend", "value": {"status": "paid", "amount": 10000, "period": "month"},
             "quote": "₹10,000 per month"}]}
        out = extract_evidence([LETTER_HEDGED], FakeExtractor(claims))
        self.assertEqual(out.accepted, [])
        self.assertIn("hedged or ambiguous", out.rejected[0]["reason"])

    def test_wrong_unit_is_rejected(self):
        doc = {"doc_id": "NB-007/offer_letter", "kind": "offer_letter",
               "text": "The internship lasts 3 months."}
        claims = {doc["doc_id"]: [{"field": "duration_weeks", "value": 3, "quote": "3 months"}]}
        out = extract_evidence([doc], FakeExtractor(claims))
        self.assertEqual(out.accepted, [])
        self.assertIn("months", out.rejected[0]["reason"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
