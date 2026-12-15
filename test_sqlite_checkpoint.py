"""Integration test: pause a case, close the database, reopen it, resume.

Uses a temporary SQLite file and fictional data only.
"""
import copy
import os
import sqlite3
import tempfile
import unittest

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.types import Command

from workflow import build_graph

OFFER_LETTER = [
    {"field": "duration_weeks", "value": 10, "source": "offer_letter"},
    {"field": "hours_per_week", "value": 30, "source": "offer_letter"},
]


def open_graph(db_path):
    conn = sqlite3.connect(db_path, check_same_thread=False)
    return conn, build_graph(SqliteSaver(conn))


class SqliteCheckpointTests(unittest.TestCase):

    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.tmpdir.name, "checkpoints.sqlite")

    def tearDown(self):
        self.tmpdir.cleanup()

    def test_pause_close_reopen_resume_same_thread(self):
        config = {"configurable": {"thread_id": "review-NB-001"}}
        original = copy.deepcopy(OFFER_LETTER)

        # Connection 1: start the case and let it pause.
        conn1, graph1 = open_graph(self.db_path)
        first = graph1.invoke({"case_id": "NB-001", "evidence": copy.deepcopy(OFFER_LETTER)}, config)
        self.assertIn("__interrupt__", first)
        self.assertEqual(graph1.get_state(config).next, ("ask_student",))
        conn1.close()
        del graph1

        # Connection 2: a fresh connection to the same file.
        conn2, graph2 = open_graph(self.db_path)
        try:
            paused = graph2.get_state(config)
            self.assertEqual(paused.next, ("ask_student",))
            self.assertEqual(paused.values["evidence"], original)

            answer = {"stipend": {"status": "paid", "amount": 15000, "period": "month"}}
            final = graph2.invoke(Command(resume=answer), config)
        finally:
            conn2.close()

        self.assertEqual(final["evidence"][:2], original)
        self.assertEqual(final["evidence"][2]["source"], "student_answer")
        self.assertEqual(final["recommendation"], "eligible")

    def test_other_thread_id_finds_nothing(self):
        conn, graph = open_graph(self.db_path)
        try:
            graph.invoke({"case_id": "NB-001", "evidence": copy.deepcopy(OFFER_LETTER)},
                         {"configurable": {"thread_id": "review-NB-001"}})
            other = graph.get_state({"configurable": {"thread_id": "review-NB-999"}})
            self.assertEqual(other.values, {})
        finally:
            conn.close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
