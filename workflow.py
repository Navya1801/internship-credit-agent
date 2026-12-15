"""LangGraph workflow around the tested Northbridge rule checker.

The graph holds no policy rules. It turns evidence into facts, calls
check_rules, and routes on the checker's outcome. Only the
waiting_on_info route pauses to ask a question. No LLM, no UI.
"""
import operator
from typing import Annotated, Optional, TypedDict

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from rule_checker import check_rules


class CaseState(TypedDict, total=False):
    case_id: str
    # Append-only: operator.add means nodes can only add evidence, never replace it.
    evidence: Annotated[list, operator.add]
    facts: dict
    check: dict
    question: Optional[str]
    recommendation: Optional[str]


def build_facts(state: CaseState) -> dict:
    """Turn the evidence list into the facts shape check_rules expects."""
    facts = {"duration_weeks": [], "hours_per_week": None,
             "stipend": None, "faculty_sponsor": None}
    for item in state["evidence"]:
        field, value, source = item["field"], item["value"], item["source"]
        if field == "duration_weeks":
            facts["duration_weeks"].append({"value": value, "source": source})
        else:
            facts[field] = value  # later evidence for the same field wins
    return {"facts": facts}


def run_checker(state: CaseState) -> dict:
    return {"check": check_rules(state["facts"])}


def route(state: CaseState) -> str:
    outcome = state["check"]["outcome"]
    if outcome == "waiting_on_info":
        return "ask_student"
    if outcome == "needs_human_review":
        return "human_review"
    return "recommend"


def ask_student(state: CaseState) -> dict:
    missing = state["check"]["missing"]
    question = f"Please confirm: {', '.join(missing)}."
    # Pauses here. On resume, interrupt() returns what the caller passed in.
    answer = interrupt({"case_id": state["case_id"], "question": question, "missing": missing})
    new_items = [{"field": f, "value": v, "source": "student_answer"} for f, v in answer.items()]
    return {"evidence": new_items, "question": question}


def human_review(state: CaseState) -> dict:
    # Conflicts and any missing fields stay in state["check"] for the reviewer.
    return {"recommendation": "needs_human_review"}


def recommend(state: CaseState) -> dict:
    return {"recommendation": state["check"]["outcome"]}


def build_graph(checkpointer=None):
    g = StateGraph(CaseState)
    g.add_node("build_facts", build_facts)
    g.add_node("run_checker", run_checker)
    g.add_node("ask_student", ask_student)
    g.add_node("human_review", human_review)
    g.add_node("recommend", recommend)

    g.add_edge(START, "build_facts")
    g.add_edge("build_facts", "run_checker")
    g.add_conditional_edges("run_checker", route,
                            ["ask_student", "human_review", "recommend"])
    g.add_edge("ask_student", "build_facts")  # re-check with the new evidence
    g.add_edge("human_review", END)
    g.add_edge("recommend", END)
    return g.compile(checkpointer=checkpointer or MemorySaver())
