"""Pure rule checker for the fictional Northbridge University internship credit policy.

Policy:
  1. Duration: at least 8 weeks.
  2. Hours: at least 20 hours a week.
  3. Stipend: paid counts; unpaid counts only with a named faculty sponsor.

Each rule returns "pass", "fail", "unknown" or "conflict" with a reason.
No I/O, no side effects: same facts in, same result out.
"""

MIN_WEEKS = 8
MIN_HOURS = 20


def check_duration(entries):
    if not entries:
        return {"result": "unknown", "reason": "No duration was given."}, None
    values = {e["value"] for e in entries}
    if len(values) > 1:
        listed = ", ".join(f"{e['value']} weeks ({e['source']})" for e in entries)
        return ({"result": "conflict", "reason": f"Sources disagree: {listed}."},
                {"field": "duration_weeks", "values": list(entries)})
    weeks = values.pop()
    if weeks >= MIN_WEEKS:
        return {"result": "pass", "reason": f"{weeks} weeks meets the {MIN_WEEKS}-week minimum."}, None
    return {"result": "fail", "reason": f"{weeks} weeks is under the {MIN_WEEKS}-week minimum."}, None


def check_hours(hours):
    if hours is None:
        return {"result": "unknown", "reason": "Hours per week were not given."}
    if hours >= MIN_HOURS:
        return {"result": "pass", "reason": f"{hours} hours a week meets the {MIN_HOURS}-hour minimum."}
    return {"result": "fail", "reason": f"{hours} hours a week is under the {MIN_HOURS}-hour minimum."}


def check_stipend(stipend, sponsor):
    status = (stipend or {}).get("status")
    if status is None:
        return {"result": "unknown", "reason": "The offer doesn't say whether it is paid."}
    if status == "paid":
        return {"result": "pass", "reason": "Paid internships count."}
    # status == "unpaid": now the sponsor decides it
    if sponsor is True:
        return {"result": "pass", "reason": "Unpaid, but a faculty sponsor is named."}
    if sponsor is False:
        return {"result": "fail", "reason": "Unpaid and confirmed to have no faculty sponsor."}
    return {"result": "unknown", "reason": "Unpaid, and we don't know yet if there is a faculty sponsor."}


def check_rules(facts):
    duration, conflict = check_duration(facts.get("duration_weeks"))
    rules = {
        "duration": duration,
        "hours": check_hours(facts.get("hours_per_week")),
        "stipend": check_stipend(facts.get("stipend"), facts.get("faculty_sponsor")),
    }
    conflicts = [conflict] if conflict else []
    missing = [name for name, r in rules.items() if r["result"] == "unknown"]
    results = {r["result"] for r in rules.values()}

    if conflicts:
        outcome = "needs_human_review"   # wins even if something is also missing
    elif "fail" in results:
        outcome = "not_eligible"
    elif missing:
        outcome = "waiting_on_info"
    else:
        outcome = "eligible"

    return {"rules": rules, "outcome": outcome, "missing": missing, "conflicts": conflicts}
