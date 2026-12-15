"""Opt-in live demo of the LLM extractor on synthetic offers only.

  ANTHROPIC_API_KEY=... ANTHROPIC_MODEL=... python3 live_demo.py --live

Without --live, or without both environment variables, it makes no API call.
"""
import json
import os
import sys

SYNTHETIC_DOCS = [
    {"doc_id": "DEMO-1/offer_letter", "kind": "offer_letter",
     "text": ("Orbit Health offers you a Backend Intern role for 10 weeks. "
              "You will work 25 hours per week. The stipend is ₹12,000 per month.")},
    {"doc_id": "DEMO-1/email_hr", "kind": "email",
     "text": "Quick correction: the internship will run for 6 weeks, not 10."},
]


def main(argv):
    if "--live" not in argv:
        print("Live demo is off. Re-run with --live to call the API on synthetic data.")
        return 0
    missing = [v for v in ("ANTHROPIC_API_KEY", "ANTHROPIC_MODEL") if not os.environ.get(v)]
    if missing:
        print("Not running: set " + " and ".join(missing) + " first.")
        return 1

    import anthropic
    from extraction import run_case
    from llm_extractor import LLMExtractor
    from workflow import build_graph

    extractor = LLMExtractor(anthropic.Anthropic(), os.environ["ANTHROPIC_MODEL"])
    state, out = run_case(build_graph(), "DEMO-1", SYNTHETIC_DOCS, extractor,
                          {"configurable": {"thread_id": "live-demo-DEMO-1"}})
    for label, items in (("Accepted", out.accepted), ("Rejected", out.rejected),
                         ("Errors", out.errors), ("Warnings", out.warnings)):
        print(f"\n{label}:")
        print(json.dumps(items, indent=2, ensure_ascii=False) if items else "  (none)")
    print("\nRecommendation:", state.get("recommendation") or state.get("check", {}).get("outcome"))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
