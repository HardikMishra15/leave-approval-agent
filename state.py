"""Fields passed between the workflow steps."""

from typing import Any, Dict, List, Optional, TypedDict


class LeaveState(TypedDict, total=False):
    # Request details
    employee_name: str
    leave_type: str            # annual | casual | sick | unpaid
    requested_days: Any        # kept raw so bad input can be rejected, not crashed on
    available_balance: Any
    start_date: Optional[str]
    # None means the caller hasn't confirmed the fact; False means they have
    # confirmed that it isn't true.
    notice_confirmed: Optional[bool]
    certificate_verified: Optional[bool]
    manager_approved: Optional[bool]
    hr_approved: Optional[bool]

    # Policy questions
    question: Optional[str]

    # Retrieved policy text
    retrieved_context: str
    retrieved_meta: List[Dict[str, Any]]

    # Model output
    policy_summary: str        # what the retrieved policy says about this request
    policy_answer: str         # answer to a standalone policy question

    # Validation and decision
    validation: Dict[str, Any]
    decision: str              # APPROVED | REJECTED | PENDING_REVIEW | ANSWERED | NOT_IN_POLICY
    explanation: str
    employee_message: str      # short message the employee would receive

    # Workflow details
    mode: str                  # "request" or "question"
    llm: str                   # which backend answered
    trace: List[str]           # node-by-node breadcrumbs, printed in the report
