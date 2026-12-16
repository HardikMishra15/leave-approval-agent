"""Format the command-line output."""

import textwrap
from typing import Any, Dict, List

WIDTH = 100
HEAVY = "=" * WIDTH
LIGHT = "-" * WIDTH


def _wrap(label: str, value: str, indent: int = 2) -> str:
    prefix = " " * indent + f"{label:<18}: "
    body = textwrap.indent(
        textwrap.fill(str(value), width=WIDTH - len(prefix), subsequent_indent=" " * len(prefix)),
        "",
    )
    lines = body.splitlines() or [""]
    return "\n".join([prefix + lines[0]] + [" " * len(prefix) + line for line in lines[1:]])


def header(meta: Dict[str, Any], llm_label: str) -> str:
    lines = [
        HEAVY,
        "EMPLOYEE LEAVE APPROVAL AGENT PROJECT BY HARDIK MISHRA  |  LangGraph + FAISS + RAG",
        HEAVY,
        f"policy PDF        : {meta.get('pdf')}",
        f"pages / chunks    : {meta.get('pages')} pages -> {meta.get('chunks')} chunks "
        f"({meta.get('strategy')})",
        f"embeddings        : {meta.get('embeddings')}",
        f"explanation model : {llm_label}",
        "decisions         : deterministic Python (policy sections 3.1-7.2), never the model",
        HEAVY,
        "",
    ]
    return "\n".join(lines)


def _excerpt(meta: List[Dict[str, Any]], chars: int = 200) -> str:
    if not meta:
        return "no chunk retrieved"
    top = meta[0]
    text = " ".join(str(top["text"]).split())
    if len(text) > chars:
        text = text[:chars].rstrip() + "..."
    return (
        f'clause {top["clause"]}, page {top["page"]}, similarity {top.get("similarity", "n/a")}: "{text}"'
    )


def case_block(index: int, total: int, case: Dict[str, Any], state: Dict[str, Any]) -> str:
    request = case["input"]
    validation = state.get("validation") or {}
    errors = validation.get("errors") or []
    pending = validation.get("pending") or []

    verdict = "passed" if validation.get("ok") else f"{len(errors)} blocking error(s)"
    if pending:
        verdict += f", {len(pending)} missing fact(s)"
    if validation.get("ok") and not pending:
        verdict = "passed (all numeric checks)"
    elif validation.get("ok"):
        verdict = f"passed numeric checks; {len(pending)} missing fact(s)"

    if errors:
        for error in errors:
            verdict += f" | {error['code']} ({error['section']})"

    got = state.get("decision")
    expected = case.get("expected")
    match = "OK" if got == expected else f"EXPECTED {expected}"

    lines = [
        HEAVY,
        f"CASE {index}/{total}  {case['id']}  {case['title']}   [expected {expected} -> got {got}: {match}]",
        f"input: {case['note']}",
        LIGHT,
        _wrap("employee", request.get("employee_name", "not given")),
        _wrap("leave type", request.get("leave_type")),
        _wrap("requested days", request.get("requested_days")),
        _wrap("available balance", request.get("available_balance")),
    ]
    for key, label in (
        ("notice_confirmed", "notice confirmed"),
        ("certificate_verified", "certificate verified"),
        ("manager_approved", "manager approval"),
        ("hr_approved", "HR approval"),
    ):
        if request.get(key) is not None:
            lines.append(_wrap(label, request.get(key)))
    lines.append(_wrap("policy retrieved", _excerpt(state.get("retrieved_meta") or [])))
    if state.get("policy_summary"):
        lines.append(_wrap("policy reading", state["policy_summary"]))
    lines.append(_wrap("validation", verdict))
    lines.append(_wrap("DECISION", got)) # type: ignore
    lines.append(_wrap("explanation", state.get("explanation", "")))
    if state.get("employee_message"):
        lines.append(_wrap("employee msg", state["employee_message"]))
    return "\n".join(lines)


def question_block(index: int, total: int, item: Dict[str, Any], state: Dict[str, Any]) -> str:
    meta = state.get("retrieved_meta") or []
    lines = [
        HEAVY,
        f"POLICY QUESTION {index}/{total}  {item['id']}   [expected {item['expected']} -> got {state.get('decision')}]",
        LIGHT,
        _wrap("question", item["question"]),
        _wrap("policy retrieved", _excerpt(meta, 160)),
        _wrap("answer", state.get("policy_answer", "")),
        _wrap("status", state.get("decision")), # type: ignore
    ]
    return "\n".join(lines)


def footer(mandatory_ok: int, mandatory_total: int, questions_ok: int, questions_total: int) -> str:
    return "\n".join(
        [
            HEAVY,
            f"RESULT  mandatory scenarios: {mandatory_ok}/{mandatory_total} matched the assignment's expected category",
            f"RESULT  policy questions  : {questions_ok}/{questions_total} handled as expected",
            HEAVY,
        ]
    )
