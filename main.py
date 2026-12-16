"""Run the example leave requests and policy questions.

    python main.py              # mandatory + extra scenarios and questions
    python main.py --mandatory  # only the six required scenarios

The output includes each request, retrieved policy text, validation result and
decision.
"""

import argparse
from typing import Any, Dict, Optional

import config
import graph as graph_module
import nodes
import policy_rules as rules
import rag
import report
from samples import EXTRA_CASES, MANDATORY_CASES, POLICY_QUESTIONS


def run_case(case):
    state = graph_module.APP.invoke(dict(case["input"]))
    return state


def run_question(item):
    return graph_module.APP.invoke({"question": item["question"]})


def _ask_confirmation(label: str) -> Optional[bool]:
    while True:
        answer = input(f"{label} (y/n, Enter if unknown): ").strip().lower()
        if answer in ("y", "yes"):
            return True
        if answer in ("n", "no"):
            return False
        if not answer:
            return None
        print("Please enter y, n, or leave it blank.")


def run_interactive() -> int:
    print("Enter your leave request. Leave a confirmation blank if you aren't sure.")
    employee_name = input("Your name: ").strip()
    leave_type = input("Leave type (annual, casual, sick, unpaid): ").strip()
    requested_days = input("Number of days: ").strip()
    balance = input("Available paid-leave balance in days (Enter if unknown/not applicable): ").strip()
    start_date = input("Leave start date (optional): ").strip()

    request: Dict[str, Any] = {
        "employee_name": employee_name,
        "leave_type": leave_type,
        "requested_days": requested_days,
        "available_balance": balance or None,
        "start_date": start_date or None,
    }

    normalized_type, _ = rules.normalize_leave_type(leave_type)
    if normalized_type in ("annual", "casual"):
        request["notice_confirmed"] = _ask_confirmation("Was the required notice given?")
    elif normalized_type == "sick":
        request["certificate_verified"] = _ask_confirmation("Is the medical certificate verified?")
    elif normalized_type == "unpaid":
        request["manager_approved"] = _ask_confirmation("Has the manager approved?")
        request["hr_approved"] = _ask_confirmation("Has HR approved?")

    state = graph_module.APP.invoke(request)
    _, meta = rag.get_index()
    print()
    print(report.header(meta, nodes._LLM_LABEL))

    if state.get("policy_summary"):
        print("Policy reading:")
        print(state["policy_summary"])
    print(f"\nDecision: {state.get('decision')}")
    print(f"Reason: {state.get('explanation')}")
    print(f"Message: {state.get('employee_message')}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the leave-approval examples.")
    parser.add_argument("--mandatory", action="store_true", help="run only the six required scenarios")
    parser.add_argument("--interactive", action="store_true", help="enter one leave request in the terminal")
    args = parser.parse_args()

    if args.interactive:
        return run_interactive()

    _, meta = rag.get_index()
    _, llm_label = nodes._LLM, nodes._LLM_LABEL

    cases = MANDATORY_CASES if args.mandatory else MANDATORY_CASES + EXTRA_CASES
    questions = [] if args.mandatory else POLICY_QUESTIONS

    print(report.header(meta, llm_label))

    mandatory_ok = 0
    for index, case in enumerate(cases, start=1):
        state = run_case(case)
        print(report.case_block(index, len(cases), case, state))
        print()
        if case["id"].startswith("M") and state.get("decision") == case["expected"]:
            mandatory_ok += 1

    questions_ok = 0
    for index, item in enumerate(questions, start=1):
        state = run_question(item)
        print(report.question_block(index, len(questions), item, state))
        print()
        if state.get("decision") == item["expected"]:
            questions_ok += 1

    print(
        report.footer(
            mandatory_ok,
            len(MANDATORY_CASES),
            questions_ok,
            len(questions),
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
