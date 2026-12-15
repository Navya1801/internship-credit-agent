"""Tests for the LangGraph workflow. All data is fictional."""
import copy
import unittest

from langgraph.types import Command

from workflow import build_graph

OFFER_LETTER = [
    {"field": "duration_weeks", "value": 10, "source": "offer_letter"},
    {"field": "hours_per_week", "value": 30, "source": "offer_letter"},
]


class WorkflowTests(unittest.TestCase):

    def test_missing_stipend_pauses_then_resumes_on_same_thread(self):
        graph = build_graph()
        config = {"configurable": {"thread_id": "review-NB-001"}}
        original = copy.deepcopy(OFFER_LETTER)

        # First run: no stipend in the evidence, so the graph should pause.
        first = graph.invoke({"case_id": "NB-001", "evidence": copy.deepcopy(OFFER_LETTER)}, config)
        self.assertIn("__interrupt__", first)
        paused = graph.get_state(config)
        self.assertEqual(paused.next, ("ask_student",))
        self.assertEqual(paused.values["check"]["outcome"], "waiting_on_info")
        self.assertNotIn("recommendation", paused.values)

        # Resume the same case with the student's answer.
        answer = {"stipend": {"status": "paid", "amount": 15000, "period": "month"}}
        final = graph.invoke(Command(resume=answer), config)

        evidence = final["evidence"]
        self.assertEqual(evidence[:2], original)            # original untouched
        self.assertEqual(len(evidence), 3)
        self.assertEqual(evidence[2]["source"], "student_answer")
        self.assertEqual(evidence[2]["value"]["amount"], 15000)
        self.assertEqual(final["check"]["rules"]["stipend"]["result"], "pass")
        self.assertEqual(final["recommendation"], "eligible")

    def test_conflict_goes_to_review_without_pausing(self):
        graph = build_graph()
        config = {"configurable": {"thread_id": "review-NB-004"}}
        evidence = [
            {"field": "duration_weeks", "value": 12, "source": "offer_letter"},
            {"field": "duration_weeks", "value": 6, "source": "email"},
            {"field": "hours_per_week", "value": 30, "source": "offer_letter"},
            {"field": "stipend", "value": {"status": "paid", "amount": 15000}, "source": "offer_letter"},
        ]
        final = graph.invoke({"case_id": "NB-004", "evidence": evidence}, config)
        self.assertNotIn("__interrupt__", final)
        self.assertEqual(final["recommendation"], "needs_human_review")
        self.assertEqual(len(final["check"]["conflicts"][0]["values"]), 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
