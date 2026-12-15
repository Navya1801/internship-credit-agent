"""Demo: pause in one Python run, resume in another. Fictional data only.

  python3 demo.py start            # starts case NB-001, pauses, exits
  python3 demo.py status           # shows where the case is
  python3 demo.py resume 15000     # answers the stipend question, finishes
  python3 demo.py reset            # deletes the demo database
"""
import json
import os
import sqlite3
import sys

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.types import Command

from workflow import build_graph

DB_PATH = "demo_checkpoints.sqlite"
CONFIG = {"configurable": {"thread_id": "review-NB-001"}}
OFFER_LETTER = [
    {"field": "duration_weeks", "value": 10, "source": "offer_letter"},
    {"field": "hours_per_week", "value": 30, "source": "offer_letter"},
]


def main(argv):
    cmd = argv[1] if len(argv) > 1 else "status"
    if cmd == "reset":
        if os.path.exists(DB_PATH):
            os.remove(DB_PATH)
        print("Demo database removed.")
        return

    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    graph = build_graph(SqliteSaver(conn))
    try:
        if cmd == "start":
            result = graph.invoke({"case_id": "NB-001", "evidence": OFFER_LETTER}, CONFIG)
            for intr in result.get("__interrupt__", []):
                print("Paused. Question:", intr.value["question"])
        elif cmd == "resume":
            amount = int(argv[2]) if len(argv) > 2 else 15000
            answer = {"stipend": {"status": "paid", "amount": amount, "period": "month"}}
            result = graph.invoke(Command(resume=answer), CONFIG)
            print("Recommendation:", result["recommendation"])
            print("Evidence:", json.dumps(result["evidence"], indent=2))
        state = graph.get_state(CONFIG)
        print("Next step:", state.next or "(finished)")
    finally:
        conn.close()


if __name__ == "__main__":
    main(sys.argv)
