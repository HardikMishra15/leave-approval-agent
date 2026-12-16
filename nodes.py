"""Steps used by the leave-request and policy-question workflows.

Requests go from retrieval through validation and a decision. Policy questions
are answered directly from the retrieved text.
"""

from typing import Any, Dict, List

import llm as llm_backend
import policy_rules as rules
import rag
from state import LeaveState
from validation import validate as run_validation

# Select the model once and reuse it for each request.
_LLM, _LLM_LABEL = llm_backend.build_llm()


def _trace(state: Dict[str, Any], line: str) -> List[str]:
    trace = list(state.get("trace") or [])
    trace.append(line)
    return trace


def _request_text(state: Dict[str, Any]) -> str:
    """Human-readable request, used in the model prompt and the report."""
    parts = [
        f"employee: {state.get('employee_name') or 'not given'}",
        f"leave type: {state.get('leave_type')}",
        f"requested days: {state.get('requested_days')}",
        f"available balance: {state.get('available_balance')}",
    ]
    if state.get("start_date"):
        parts.append(f"start date: {state.get('start_date')}")
    if state.get("notice_confirmed") is not None:
        parts.append(f"advance notice confirmed: {state.get('notice_confirmed')}")
    if state.get("certificate_verified") is not None:
        parts.append(f"medical certificate verified: {state.get('certificate_verified')}")
    if state.get("manager_approved") is not None:
        parts.append(f"manager approval: {state.get('manager_approved')}")
    if state.get("hr_approved") is not None:
        parts.append(f"HR approval: {state.get('hr_approved')}")
    return "; ".join(parts)


def _retrieval_query(state: Dict[str, Any]) -> str:
    if state.get("mode") == "question":
        return str(state.get("question") or "")
    leave_type, _ = rules.normalize_leave_type(state.get("leave_type"))
    bits = [f"{leave_type or state.get('leave_type')} leave request"]
    if leave_type == "annual":
        bits += ["within available balance", "advance notice two working days before start date", "entitlement"]
    elif leave_type == "casual":
        bits += ["three consecutive working days", "advance notice one working day", "emergency"]
    elif leave_type == "sick":
        bits += ["medical certificate more than two consecutive working days", "balance"]
    elif leave_type == "unpaid":
        bits += ["manager and HR approval", "not auto approved"]
    else:
        bits += ["eligibility", "available balance", "advance notice"]
    return " ".join(str(bit) for bit in bits if bit)


# Workflow steps


def retrieve_policy(state: LeaveState) -> Dict[str, Any]:
    """Find policy clauses relevant to this request or question."""
    mode = "question" if state.get("question") and not state.get("leave_type") else "request"
    working = dict(state)
    working["mode"] = mode

    query = _retrieval_query(working)
    hits = rag.retrieve(query)
    context = rag.format_context(hits)

    return {
        "mode": mode,
        "retrieved_context": context,
        "retrieved_meta": hits,
        "trace": _trace(state, f"retrieve_policy: {len(hits)} chunks, query='{query[:60]}'"),
    }


def interpret_policy(state: LeaveState) -> Dict[str, Any]:
    """Explain the relevant policy conditions for a leave request."""
    context = state.get("retrieved_context", "")
    if state.get("mode") == "question":
        return {
            "policy_summary": "",
            "llm": _LLM_LABEL,
            "trace": _trace(state, "interpret_policy: skipped (question mode)"),
        }

    summary = llm_backend.interpret(_LLM, _request_text(state), context, _retrieval_query(state))
    return {
        "policy_summary": summary,
        "llm": _LLM_LABEL,
        "trace": _trace(state, f"interpret_policy: {_LLM_LABEL}"),
    }


def validate_request(state: LeaveState) -> Dict[str, Any]:
    """Check the request against the policy's numeric rules."""
    result = run_validation(state)
    problems = len(result["errors"])
    return {
        "validation": result,
        "trace": _trace(state, f"validate_request: {problems} error(s), {len(result['pending'])} pending fact(s)"),
    }


def reject_request(state: LeaveState) -> Dict[str, Any]:
    """Explain why the request failed validation."""
    validation = state.get("validation") or {}
    errors = validation.get("errors") or []
    lines = [
        f"REJECTED under {error['section']}: {error['message']}" for error in errors
    ]
    explanation = " ".join(lines)
    explanation += " A request that breaks a non-discretionary limit cannot be approved by the assistant."

    return {
        "decision": "REJECTED",
        "explanation": explanation,
        "trace": _trace(state, "reject_request: REJECTED"),
    }


def decide_leave(state: LeaveState) -> Dict[str, Any]:
    """Decide whether a valid request can be approved or needs review."""
    validation = state.get("validation") or {}
    normalized = validation.get("normalized") or {}
    leave_type = normalized.get("leave_type")
    days = normalized.get("requested_days")
    balance = normalized.get("available_balance")

    notice = state.get("notice_confirmed")
    certificate = state.get("certificate_verified")
    manager = state.get("manager_approved")
    hr = state.get("hr_approved")

    balance_note = ""
    if leave_type in rules.BALANCE_CHECKED_TYPES and balance is not None:
        balance_note = f" Balance is sufficient ({days:g} of {balance:g} days used)."

    if leave_type == "unpaid":
        # Section 7.1 and 7.2: manager and HR must both approve; the assistant
        # may never grant final approval.
        approvals = []
        if manager is True:
            approvals.append("manager approval recorded")
        if hr is True:
            approvals.append("HR approval recorded")
        detail = f" ({'; '.join(approvals)})" if approvals else ""
        return {
            "decision": "PENDING_REVIEW",
            "explanation": (
                "PENDING_REVIEW under section 7.1 and 7.2: unpaid leave is not checked against a paid "
                "balance, but it needs explicit approval from both the reporting manager and HR, and an "
                "assistant must not approve it automatically" + detail + "."
            ),
            "trace": _trace(state, "decide_leave: unpaid -> PENDING_REVIEW"),
        }

    if leave_type == "annual":
        # Section 4.1 allows leave within balance; 4.2 sets 2 working days' notice.
        if notice is True:
            return {
                "decision": "APPROVED",
                "explanation": (
                    "APPROVED under section 4.1 and 4.2: annual leave within the available balance, "
                    f"requested {rules.ANNUAL_NOTICE_WORKING_DAYS} working days ahead as required, with "
                    "notice confirmed." + balance_note
                ),
                "trace": _trace(state, "decide_leave: annual -> APPROVED"),
            }
        why = "notice was shorter than the required 2 working days" if notice is False else "advance notice was not confirmed"
        return {
            "decision": "PENDING_REVIEW",
            "explanation": (
                f"PENDING_REVIEW under section 4.2: {why}, so a manager must consider the request. "
                "The policy does not allow rejecting a request only because notice was short." + balance_note
            ),
            "trace": _trace(state, "decide_leave: annual -> PENDING_REVIEW (notice)"),
        }

    if leave_type == "casual":
        # Section 5.1 caps casual leave at 3 consecutive days; 5.2 sets 1 day's notice.
        if notice is True:
            return {
                "decision": "APPROVED",
                "explanation": (
                    "APPROVED under section 5.1 and 5.2: casual leave within the 3-consecutive-day cap and "
                    f"the available balance, requested at least {rules.CASUAL_NOTICE_WORKING_DAYS} working day "
                    "ahead with notice confirmed." + balance_note
                ),
                "trace": _trace(state, "decide_leave: casual -> APPROVED"),
            }
        why = "notice was shorter than the required 1 working day" if notice is False else "notice was not confirmed"
        return {
            "decision": "PENDING_REVIEW",
            "explanation": (
                f"PENDING_REVIEW under section 5.2: {why}. An emergency request without the normal notice "
                "period needs a manager's review." + balance_note
            ),
            "trace": _trace(state, "decide_leave: casual -> PENDING_REVIEW (notice)"),
        }

    if leave_type == "sick":
        # Section 6.1: up to 2 consecutive days needs no certificate.
        # Section 6.2: more than 2 needs a verified certificate, else review.
        if days is not None and days <= rules.SICK_CERT_REQUIRED_OVER_DAYS:
            return {
                "decision": "APPROVED",
                "explanation": (
                    f"APPROVED under section 6.1: sick leave of {days:g} consecutive working day(s) does not "
                    "require a medical certificate, and the balance covers it." + balance_note
                ),
                "trace": _trace(state, "decide_leave: sick (short) -> APPROVED"),
            }
        if certificate is True:
            return {
                "decision": "APPROVED",
                "explanation": (
                    "APPROVED under section 6.2: sick leave longer than 2 consecutive working days with a "
                    "verified medical certificate and sufficient balance." + balance_note
                ),
                "trace": _trace(state, "decide_leave: sick (certificate) -> APPROVED"),
            }
        missing = "the medical certificate is not verified" if certificate is False else "certificate verification was not confirmed"
        return {
            "decision": "PENDING_REVIEW",
            "explanation": (
                f"PENDING_REVIEW under section 6.2: sick leave of {days:g} consecutive working days needs a "
                f"medical certificate, and {missing}. A verified certificate and sufficient balance may "
                "permit approval." + balance_note
            ),
            "trace": _trace(state, "decide_leave: sick -> PENDING_REVIEW (certificate)"),
        }

    # Validation normally rejects unsupported leave types before this point.
    return {
        "decision": "REJECTED",
        "explanation": "REJECTED under section 8: the leave category is not supported by the policy.",
        "trace": _trace(state, "decide_leave: unsupported -> REJECTED"),
    }


def answer_policy_question(state: LeaveState) -> Dict[str, Any]:
    """Answer from the PDF, or say when it doesn't cover the question."""
    question = str(state.get("question") or "")
    context = state.get("retrieved_context", "")

    topic = rules.out_of_scope_topic(question)
    if topic:
        # Retrieve the out-of-scope section to support the response with policy text.
        evidence = rag.retrieve(f"10 Questions not covered by this policy {question}", k=2)
        return {
            "decision": "NOT_IN_POLICY",
            "retrieved_meta": evidence,
            "retrieved_context": rag.format_context(evidence),
            "policy_answer": (
                f"Not available in the policy. The Employee Leave Policy 2026 does not cover {topic}; "
                "section 10 lists it as outside the document, so the assistant must not invent a rule."
            ),
            "explanation": (
                "The retrieved policy text was checked and contains no rule for this question. Section 8 "
                "requires the assistant to say the information is not available instead of guessing."
            ),
            "llm": _LLM_LABEL,
            "trace": _trace(state, f"answer_policy_question: out of scope ({topic})"),
        }

    answer = llm_backend.answer_question(_LLM, question, context)
    if "NOT_IN_POLICY" in answer or answer.startswith("No policy sentence matched") or answer.startswith(
        "No policy text was retrieved"
    ):
        answer = (
            "Not available in the policy. The retrieved sections do not answer this question, and section 8 "
            "forbids inventing a rule."
        )
        decision = "NOT_IN_POLICY"
    else:
        decision = "ANSWERED"

    return {
        "decision": decision,
        "policy_answer": answer,
        "explanation": "Answered from the retrieved policy text only; no rule was added beyond the document.",
        "llm": _LLM_LABEL,
        "trace": _trace(state, f"answer_policy_question: {decision} ({_LLM_LABEL})"),
    }


def respond(state: LeaveState) -> Dict[str, Any]:
    """Create a short message for the employee."""
    name = state.get("employee_name") or "there"
    decision = state.get("decision") or "UNKNOWN"
    days = (state.get("validation") or {}).get("normalized", {}).get("requested_days")
    leave_type = (state.get("validation") or {}).get("normalized", {}).get("leave_type") or state.get("leave_type")

    # Keep the employee-facing message to one sentence of explanation.
    reason = (state.get("explanation") or "").split(". ")[0].rstrip(".")
    lead = f"{decision} under "
    if reason.lower().startswith(lead.lower()):
        reason = reason[len(lead):]
        reason = reason[:1].upper() + reason[1:]
    if len(reason) > 160:
        reason = reason[:157].rstrip() + "..."

    if decision == "APPROVED":
        message = f"Hi {name}, your {days:g} day(s) of {leave_type} leave is APPROVED. {reason}."
    elif decision == "REJECTED":
        message = f"Hi {name}, your {leave_type} leave request cannot be approved. {reason}."
    else:
        message = (
            f"Hi {name}, your {days:g} day(s) of {leave_type} leave needs a human review before it can be "
            f"confirmed. {reason}."
        )

    return {
        "employee_message": message.strip(),
        "trace": _trace(state, "respond: employee message assembled"),
    }


# Routing


def route_after_retrieval(state: LeaveState) -> str:
    """Choose the question or leave-request path."""
    return "question" if state.get("mode") == "question" else "request"


def route_after_validation(state: LeaveState) -> str:
    """Send valid requests to a decision and invalid ones to rejection."""
    validation = state.get("validation") or {}
    return "valid" if validation.get("ok") else "invalid"
