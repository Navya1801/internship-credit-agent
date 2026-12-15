# Internship Credit Review Agent

<img align="right" src="./owl-review.gif" width="250" alt="A pixel-art owl scans an offer letter, checks three policy rules and stamps it eligible." />

A learning project that reviews internship offers against a **fictional** university
credit policy (Northbridge University). All policies, companies and offers in this
repo are made up.

## Website preview

The browser demo uses fictional sample offers to show how the reviewer highlights evidence and explains its recommendation.

**Complete offer:** The review sheet marks each rule that passed and shows the evidence behind it.

![Complete offer with highlighted evidence and an Eligible stamp](./credit-review-eligible.png)

**Missing stipend:** The review pauses and asks one question instead of assuming the offer is unpaid.

![Offer with no stipend stated, a Waiting on info stamp, and a button to supply the sample reply](./credit-review-missing.png)

**Two durations:** The reviewer keeps both sources and refers the case for human review.

![Offer letter and HR email with different durations, flagged for human review](./credit-review-conflict.png)

The website also has a **Your offer** tab for pasted text and editable programme rules. That check runs in the browser without calling a language model.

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

## Workflow from offer to recommendation

```mermaid
flowchart TD
    A["Fictional offer letter and follow-up emails"] --> B["Extract candidate claims with exact quotes"]
    B --> C["Validate claim shape, source, quote, value and unit"]
    C --> D{"Any document failed extraction?"}
    D -->|Yes| E["Extraction error: keep usable evidence; no recommendation"]
    D -->|No| F{"Instruction-like text flagged?"}
    F -->|Yes| G["Human review: retain evidence and warning"]
    F -->|No| H["LangGraph: build facts from accepted evidence"]
    H --> I["Python checker: duration, weekly hours and funding rule"]
    I --> J{"Checker outcome"}
    J -->|Conflicting duration| K["Human review: show both values and sources"]
    J -->|Missing required information| L["Ask one question and checkpoint the paused case"]
    L --> M["Resume same thread and append the new answer"]
    M --> H
    J -->|All required rules pass| N["Recommend eligible"]
    J -->|A rule fails| O["Recommend not eligible"]
```

- **Extraction:** The fake adapter powers the offline tests. The optional Claude
  adapter extracts claims, and Python validates them before the graph sees them.
  Rejected claims remain separate for inspection.
- **Routing:** The checker prioritizes a supported conflict over an otherwise
  decisive failure, and a decisive failure over a missing fact. The current
  checker detects cross-document duration conflicts; it does not reconcile every field.
- **Persistence:** The default graph can use in-memory checkpoints. The SQLite
  demo saves the paused case to disk and reopens it by thread ID in a new process.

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
