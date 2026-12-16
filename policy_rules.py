"""Limits and aliases transcribed from the fictional Northbridge leave policy.

Validation and decision code use these values; the model only explains them.
"""

import re
from typing import Optional, Tuple

# Section 2: entitlements
ANNUAL_ENTITLEMENT = 18
CASUAL_ENTITLEMENT = 8
SICK_ENTITLEMENT = 10

SUPPORTED_TYPES = ("annual", "casual", "sick", "unpaid")
BALANCE_CHECKED_TYPES = ("annual", "casual", "sick")  # unpaid is never balance-checked (7.1)

# Sections 4-7: limits used when deciding a request
ANNUAL_NOTICE_WORKING_DAYS = 2      # 4.2
CASUAL_NOTICE_WORKING_DAYS = 1      # 5.2
CASUAL_MAX_CONSECUTIVE_DAYS = 3     # 5.1
SICK_CERT_REQUIRED_OVER_DAYS = 2    # 6.1 / 6.2

TYPE_ALIASES = {
    "annual": "annual",
    "annual leave": "annual",
    "al": "annual",
    "casual": "casual",
    "casual leave": "casual",
    "cl": "casual",
    "sick": "sick",
    "sick leave": "sick",
    "sl": "sick",
    "medical": "sick",
    "medical leave": "sick",
    "unpaid": "unpaid",
    "unpaid leave": "unpaid",
    "lop": "unpaid",
    "leave without pay": "unpaid",
}

# Topics the policy lists as out of scope (section 10).
OUT_OF_SCOPE_TOPICS = {
    "salary deductions for unpaid leave": r"salary\s+deduct|deduct\w*\s+(from\s+)?salary|salary\s+cut|pay\s+deduct",
    "leave encashment": r"encash",
    "remote-work eligibility": r"remote\s*work|work\s+from\s+home|\bwfh\b|remote-work",
    "individual employee attendance records": r"attendance\s+(record|history|register)|my\s+attendance",
    "the CEO's personal leave history": r"\bceo\b|chief\s+executive",
}

# Leave types the policy doesn't define. Section 8 says not to guess at rules.
UNDEFINED_LEAVE_TYPES = (
    "maternity",
    "paternity",
    "bereavement",
    "sabbatical",
    "comp off",
    "compensatory",
    "marriage",
    "study",
    "menstrual",
    "adoption",
)


def normalize_leave_type(value) -> Tuple[Optional[str], str]:
    """Map whatever the caller typed onto one of the four policy categories.

    Returns (canonical type or None, cleaned raw text).
    """
    raw = "" if value is None else str(value).strip()
    key = re.sub(r"\s+", " ", raw.lower())
    return TYPE_ALIASES.get(key), raw


def out_of_scope_topic(text: str) -> Optional[str]:
    """Return the section-10 topic a question is about, or None."""
    if not text:
        return None
    low = text.lower()
    for topic, pattern in OUT_OF_SCOPE_TOPICS.items():
        if re.search(pattern, low):
            return topic
    for word in UNDEFINED_LEAVE_TYPES:
        if word in low:
            return f"'{word} leave' (the policy defines only annual, casual, sick and unpaid leave)"
    return None


def section_for(leave_type: str) -> str:
    return {
        "annual": "section 4",
        "casual": "section 5",
        "sick": "section 6",
        "unpaid": "section 7",
    }.get(leave_type, "section 3")
