"""Check leave requests against the policy's duration, balance and category rules.

Returns blocking errors, facts that need human review, and normalized values
for the decision step.
"""

from typing import Any, Dict, Optional, Tuple

import policy_rules as rules


def coerce_days(value: Any) -> Tuple[Optional[int], Optional[str]]:
    """Convert the requested duration to a whole number of days.

    Returns ``(days, reason)``; reason is set when the input isn't usable.
    """
    if value is None:
        return None, "missing"
    if isinstance(value, bool):
        return None, "not a number"
    if isinstance(value, int):
        return value, None
    if isinstance(value, float):
        if value != int(value):
            return None, "fraction"
        return int(value), None
    text = str(value).strip()
    if not text:
        return None, "missing"
    try:
        number = float(text)
    except ValueError:
        return None, "not a number"
    if number != int(number):
        return None, "fraction"
    return int(number), None


def coerce_balance(value: Any) -> Tuple[Optional[float], Optional[str]]:
    """Convert the balance to days; fractional balances are allowed."""
    if value is None:
        return None, "missing"
    if isinstance(value, bool):
        return None, "not a number"
    if isinstance(value, (int, float)):
        return float(value), None
    text = str(value).strip()
    if not text:
        return None, "missing"
    try:
        return float(text), None
    except ValueError:
        return None, "not a number"


def _issue(code: str, message: str, section: str) -> Dict[str, str]:
    return {"code": code, "message": message, "section": section}


def validate(state: Dict[str, Any]) -> Dict[str, Any]:
    """Check the request and return errors, missing facts and normalized values."""
    errors = []
    pending = []

    leave_type, raw_type = rules.normalize_leave_type(state.get("leave_type"))
    days, days_reason = coerce_days(state.get("requested_days"))
    balance, balance_reason = coerce_balance(state.get("available_balance"))

    # Check that the policy defines this leave type.
    if not raw_type:
        errors.append(_issue("MISSING_LEAVE_TYPE", "No leave type was supplied.", "section 3"))
    elif leave_type is None:
        errors.append(
            _issue(
                "UNSUPPORTED_LEAVE_TYPE",
                f"'{raw_type}' is not one of the four leave categories the policy defines "
                "(annual, casual, sick, unpaid).",
                "section 8",
            )
        )

    # Requested duration must be a positive whole number.
    if days is None:
        if days_reason == "missing":
            errors.append(_issue("INVALID_DURATION", "Requested duration is missing.", "section 3.1"))
        elif days_reason == "fraction":
            errors.append(
                _issue("INVALID_DURATION", "Requested duration is a fraction, not a whole number.", "section 3.1")
            )
        else:
            errors.append(_issue("INVALID_DURATION", "Requested duration is not a number.", "section 3.1"))
    elif days <= 0:
        errors.append(
            _issue("INVALID_DURATION", f"Requested duration must be positive; got {days}.", "section 3.1")
        )

    # Balances can't be negative.
    needs_balance = leave_type in rules.BALANCE_CHECKED_TYPES or leave_type is None
    if needs_balance:
        if balance is None:
            if balance_reason == "missing":
                pending.append(_issue("MISSING_BALANCE", "No available balance was supplied.", "section 3.2"))
            else:
                errors.append(_issue("INVALID_BALANCE", "Available balance is not a number.", "section 3.2"))
        elif balance < 0:
            errors.append(
                _issue(
                    "NEGATIVE_BALANCE",
                    f"Available balance is negative ({balance:g}); a negative balance is invalid.",
                    "section 3.2",
                )
            )

    # Paid leave can't exceed the available balance.
    if leave_type in rules.BALANCE_CHECKED_TYPES and days is not None and days > 0 and balance is not None and balance >= 0:
        if days > balance:
            errors.append(
                _issue(
                    "INSUFFICIENT_BALANCE",
                    f"{days} day(s) requested but only {balance:g} day(s) available. "
                    "The annual entitlement is a cap, not a replacement for the balance.",
                    "section 3.3",
                )
            )

    # Casual leave is limited to three consecutive working days.
    if leave_type == "casual" and days is not None and days > rules.CASUAL_MAX_CONSECUTIVE_DAYS:
        errors.append(
            _issue(
                "CASUAL_LIMIT_EXCEEDED",
                f"Casual leave cannot exceed {rules.CASUAL_MAX_CONSECUTIVE_DAYS} consecutive working days; "
                f"{days} were requested.",
                "section 5.1",
            )
        )

    return {
        "ok": not errors,
        "errors": errors,
        "pending": pending,
        "normalized": {
            "leave_type": leave_type,
            "leave_type_raw": raw_type,
            "requested_days": days,
            "available_balance": balance,
        },
    }
