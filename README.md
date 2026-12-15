# Internship Credit Review Agent

A learning project that reviews internship offers against a **fictional** university
credit policy (Northbridge University). All policies, companies and offers in this
repo are made up.

---

<p align="center">
  <img src="./stipend-folder.gif" width="306" alt="A sleepy lavender folder waits for the stipend, then wakes up when the review resumes.">
</p>

## How it works

- **The LLM reads, but it doesn't decide.** It pulls claims (duration, hours, stipend,
  faculty sponsor) out of offer letters and emails, each with an exact quote. Every
  claim is checked against the document text; unclear, negated or unsupported claims
  are rejected. Tests use a stub, so no API key is needed.
- **The rule checker recommends.** A plain Python function applies the policy
  (at least 8 weeks and 20 hours per week; paid or unpaid with a faculty sponsor)
  and returns each rule's result and reason.
- **The workflow knows when to stop.** Conflicting sources or instruction-like text
  go to human review. A failed extraction is reported separately, with no eligibility
  recommendation. If the case is only waiting on a missing fact such as the stipend,
  it pauses and resumes when the student replies.

## Setup on Windows (PowerShell)

Use Python 3.12 or 3.13.

```powershell
cd internship-credit-agent
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

If you activate the venv with `.\.venv\Scripts\Activate.ps1`, the commands
below work as written. If activation is blocked, use
`.\.venv\Scripts\python.exe` in place of `python` instead.

On macOS or Linux, use `python3 -m venv .venv`, then
`source .venv/bin/activate` and `python -m pip install -r requirements.txt`.

## Run the tests (offline)

```powershell
python -m unittest -v
```

All 24 tests run without an API key or network access.

## SQLite demo: pause in one run, resume in another

```powershell
python demo.py start
```

This starts case NB-001 with no stipend in the evidence. The workflow pauses, asks
for the stipend, saves its state to `demo_checkpoints.sqlite`, and the program exits.

```powershell
python demo.py resume 15000
```

This is a new Python process. It loads the same case from the database (same
thread ID), adds your answer of ₹15,000 a month as a new `student_answer` source,
re-runs the rules and prints `Recommendation: eligible`.

Other commands:

```powershell
python demo.py status   # where the case is now
python demo.py reset    # delete the demo database and start over
```

## Optional: live LLM demo

Off by default. It uses a fictional offer and a follow-up email and needs both variables set:

```powershell
$env:ANTHROPIC_API_KEY = "your-key"
$env:ANTHROPIC_MODEL = "a-claude-model-id"
python live_demo.py --live
```

Without `--live` or the variables, it exits without calling the API.

## Files

| File | What it does |
|---|---|
| `rule_checker.py` | Pure policy rules |
| `workflow.py` | LangGraph workflow around the checker |
| `extraction.py` | Fake extractor, claim validation, `run_case` |
| `llm_extractor.py` | Claude adapter with strict Pydantic output checking |
| `demo.py` | Two-run SQLite pause and resume demo |
| `live_demo.py` | Opt-in live LLM demo |
| `test_*.py` | Offline tests |
