# Employee Leave Approval Agent

A LangGraph workflow that reads a leave policy, checks every request against the
rules in code, and returns APPROVED, REJECTED or PENDING_REVIEW with the reason.
Built by Hardik Mishra for a coursework brief; kept public because the split
between the model and the rules is the useful part.

This project checks leave requests against the fictional Northbridge Solutions
policy. It finds the relevant clauses in the supplied PDF, applies the rules in
Python, and returns **APPROVED**, **REJECTED** or **PENDING_REVIEW** with the
reasons. It can also answer questions about the policy and say when it doesn't
cover a topic.

The model explains the policy; it doesn't make the decision. Validation and
`decide_leave` apply the rules in code.

## Quick start

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt

python main.py                     # every scenario + policy questions
python main.py --interactive       # enter one leave request
python run_tests.py                # PASS/FAIL check of the required scenarios
python -m unittest discover -s tests -v
```

To get model-written explanations, add an API key to `.env` (see below). Without
a key, the project uses its offline fallback.

Set `OPENAI_API_KEY` to use OpenAI. If you use Google AI Studio instead, set
`GOOGLE_API_KEY` and the app uses Gemini. With neither key set, retrieval uses
local TF-IDF and the explanation step quotes relevant policy text. Decisions are
made the same way in each mode.

The PDF isn't used to train a model. Relevant text is retrieved and passed in as
context.

## Files

| File | Purpose |
| --- | --- |
| `state.py` | Data passed between workflow steps |
| `graph.py` | LangGraph workflow and routing |
| `nodes.py` | Retrieval, validation, decision and response steps |
| `validation.py` | Checks leave type, duration and balance |
| `policy_rules.py` | Policy limits and section references |
| `rag.py` | Loads the PDF, splits it into clauses and retrieves relevant text |
| `embeddings.py` | OpenAI or local TF-IDF embeddings |
| `llm.py` | OpenAI, Gemini and offline explanation options |
| `samples.py` | Example requests and policy questions |
| `report.py` | Formats the command-line output |
| `main.py` | Runs the examples or prompts for one request |
| `run_tests.py` | Checks the required scenarios and policy questions |
| `tests/test_policy.py` | Unit and workflow tests |
| `tools/make_screenshots.py` | Saves screenshots of the command output |

To try a custom request, run `python main.py --interactive` and follow the
prompts. You can enter your own employee details and leave scenario without
editing `samples.py`.

## Graph structure

```
START
  │
  ▼
retrieve_policy ──── question? ──── yes ──► answer_policy_question ──► END
  │  (FAISS top-k clauses)
  │ request
  ▼
interpret_policy            (ChatOpenAI explains the applicable sections)
  │
  ▼
validate_request ──── any error? ──── yes ──► reject_request ──┐
  │ no                                                        │
  ▼                                                           │
decide_leave ─────────────────────────────────────────────────┤
  │                                                           │
  ▼                                                           ▼
respond ─────────────────────────────────────────────────────► END
```

| Node | Purpose |
| --- | --- |
| `retrieve_policy` | Finds up to four relevant clauses. Questions go to the answer step; leave requests continue through the checks. |
| `interpret_policy` | Summarizes the relevant sections, limits and any missing facts. It doesn't decide the request. |
| `validate_request` | Checks leave type, duration, balance and the casual-leave limit. |
| `reject_request` | Explains validation errors. Requests with errors skip `decide_leave`. |
| `decide_leave` | Applies the policy rules and sets APPROVED or PENDING_REVIEW. |
| `answer_policy_question` | Answers from the retrieved text or says the policy doesn't cover the question. |
| `respond` | Gives the employee a short summary of the result. |

## How a request is decided

| Leave type | Balance checked | Hard limits (reject) | Approved when | Otherwise |
| --- | --- | --- | --- | --- |
| Annual | yes (3.3) | duration > 0 whole number (3.1), balance >= 0 (3.2), days <= balance | notice of 2 working days confirmed (4.1, 4.2) | short or unknown notice -> PENDING_REVIEW (4.2) |
| Casual | yes (3.3) | as above, plus max 3 consecutive days (5.1) | notice of 1 working day confirmed (5.2) | short or unknown notice -> PENDING_REVIEW (5.2) |
| Sick | yes (3.3) | as above | 1-2 days (6.1), or more than 2 days with a verified certificate (6.2) | certificate not verified -> PENDING_REVIEW (6.2) |
| Unpaid | no (7.1) | as above | never auto-approved | always PENDING_REVIEW until manager and HR approve (7.1, 7.2) |

A missing fact (balance, notice, certificate) is PENDING_REVIEW, never a rejection,
per section 3.4.

## Test scenarios

The required scenarios are listed below. `run_tests.py` checks them, and
`screenshots/` contains their output.

| # | Scenario | Input | Result |
| --- | --- | --- | --- |
| M1 | Within balance | annual, 2 days, balance 8, notice confirmed | APPROVED |
| M2 | Insufficient balance | annual, 9 days, balance 4 | REJECTED (3.3) |
| M3 | Invalid duration | annual, 0 days, balance 5 | REJECTED (3.1) |
| M4 | Negative balance | annual, 2 days, balance -1 | REJECTED (3.2) |
| M5 | Sick leave documentation | sick, 4 days, balance 8, certificate not verified | PENDING_REVIEW (6.2) |
| M6 | Unpaid leave | unpaid, 3 days, balance 0 | PENDING_REVIEW (7.1, 7.2) |

Extra cases in `main.py` cover the casual 3-day cap, 2 days of sick leave (no
certificate needed), casual leave inside the cap, short notice, an undefined leave
type (maternity) and a fractional duration.

The policy questions cover casual-leave limits and notice, sick-leave
documentation, and two topics the policy doesn't address: the CEO's leave
history and leave encashment.

## Sample output

From a clean clone with no API key, `python run_tests.py`:

```
[PASS] M1  Within balance                   expected APPROVED        got APPROVED
       Annual, 2 days, balance 8; notice confirmed
       APPROVED under section 4.1 and 4.2: annual leave within the available
       balance, requested 2 working days ahead as required, with notice confirmed.
[PASS] M2  Insufficient balance             expected REJECTED        got REJECTED
       Annual, 9 days, balance 4
       REJECTED under section 3.3: 9 day(s) requested but only 4 day(s) available.
...
RESULT: 10/10 checks passed
```

The whole run is in [`docs/sample-run.txt`](docs/sample-run.txt), and the same run
captured as an image is [`docs/test-run.png`](docs/test-run.png). Both come from
the commit they sit next to: clone, install, run, capture.

## Screenshots

`screenshots/` contains PNGs generated from console output by
`tools/make_screenshots.py`: `00_test_run.png` (the PASS/FAIL run), one image per
scenario and per policy question, and `99_result.png`. They are rendered from the
text, not photographed from a terminal. For an actual capture of a real run, use
[`docs/test-run.png`](docs/test-run.png). Regenerate the generated set after
adding your API key so they show your own run:

```bash
python tools/make_screenshots.py
```

## Limits

- Balances are sample inputs; the project doesn't connect to an HR database.
- The policy PDF is fictional classroom material, not Indian labour-law advice.
- In offline mode, the "policy reading" quotes relevant clauses instead of
  generating an explanation. Add an API key to get model-written explanations.
- The project doesn't integrate with GitHub or Gmail and isn't deployed.

## Status

Cloned from this repo into a clean environment (Python 3.10, no API key) and run:

```bash
pip install -r requirements.txt
python run_tests.py
```

Result: 10/10 checks passed in offline mode, and `python -m unittest discover -s tests`
passes 22 tests. `requirements.txt` is pinned to the exact versions used for that
run. GitHub Actions reruns both on every push and pull request.
