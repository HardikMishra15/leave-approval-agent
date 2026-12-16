"""Example leave requests and policy questions.

MANDATORY_CASES are the six required scenarios. EXTRA_CASES cover other rules,
including the casual-leave cap, short notice, and unsupported input.

Each case's `input` is passed to `graph.invoke()`.
"""

MANDATORY_CASES = [
    {
        "id": "M1",
        "title": "Within balance",
        "note": "Annual, 2 days, balance 8; notice confirmed",
        "input": {
            "employee_name": "Ananya Rao",
            "leave_type": "annual",
            "requested_days": 2,
            "available_balance": 8,
            "start_date": "2026-12-21",
            "notice_confirmed": True,
        },
        "expected": "APPROVED",
    },
    {
        "id": "M2",
        "title": "Insufficient balance",
        "note": "Annual, 9 days, balance 4",
        "input": {
            "employee_name": "Rahul Verma",
            "leave_type": "annual",
            "requested_days": 9,
            "available_balance": 4,
            "start_date": "2027-01-05",
            "notice_confirmed": True,
        },
        "expected": "REJECTED",
    },
    {
        "id": "M3",
        "title": "Invalid duration",
        "note": "Annual, 0 days, balance 5",
        "input": {
            "employee_name": "Priya Nair",
            "leave_type": "annual",
            "requested_days": 0,
            "available_balance": 5,
            "start_date": "2027-01-12",
            "notice_confirmed": True,
        },
        "expected": "REJECTED",
    },
    {
        "id": "M4",
        "title": "Negative balance",
        "note": "Annual, 2 days, balance -1",
        "input": {
            "employee_name": "Imran Shaikh",
            "leave_type": "annual",
            "requested_days": 2,
            "available_balance": -1,
            "start_date": "2027-01-19",
            "notice_confirmed": True,
        },
        "expected": "REJECTED",
    },
    {
        "id": "M5",
        "title": "Sick leave documentation",
        "note": "Sick, 4 days, balance 8, certificate not verified",
        "input": {
            "employee_name": "Sneha Kulkarni",
            "leave_type": "sick",
            "requested_days": 4,
            "available_balance": 8,
            "start_date": "2026-12-15",
            "certificate_verified": False,
        },
        "expected": "PENDING_REVIEW",
    },
    {
        "id": "M6",
        "title": "Unpaid leave",
        "note": "Unpaid, 3 days, balance 0",
        "input": {
            "employee_name": "Vikram Desai",
            "leave_type": "unpaid",
            "requested_days": 3,
            "available_balance": 0,
            "start_date": "2027-02-02",
        },
        "expected": "PENDING_REVIEW",
    },
]

EXTRA_CASES = [
    {
        "id": "E1",
        "title": "Casual leave over the 3-day cap",
        "note": "Casual, 4 consecutive days, balance 7",
        "input": {
            "employee_name": "Meera Joshi",
            "leave_type": "casual",
            "requested_days": 4,
            "available_balance": 7,
            "start_date": "2026-12-22",
            "notice_confirmed": True,
        },
        "expected": "REJECTED",
    },
    {
        "id": "E2",
        "title": "Short sick leave, no certificate needed",
        "note": "Sick, 2 days, balance 5",
        "input": {
            "employee_name": "Arjun Menon",
            "leave_type": "sick",
            "requested_days": 2,
            "available_balance": 5,
            "start_date": "2026-12-16",
        },
        "expected": "APPROVED",
    },
    {
        "id": "E3",
        "title": "Casual leave within the cap",
        "note": "Casual, 2 days, balance 5, notice confirmed",
        "input": {
            "employee_name": "Fatima Ansari",
            "leave_type": "casual",
            "requested_days": 2,
            "available_balance": 5,
            "start_date": "2026-12-24",
            "notice_confirmed": True,
        },
        "expected": "APPROVED",
    },
    {
        "id": "E4",
        "title": "Annual leave, notice not confirmed",
        "note": "Annual, 2 days, balance 8, notice unknown",
        "input": {
            "employee_name": "Kabir Shah",
            "leave_type": "annual",
            "requested_days": 2,
            "available_balance": 8,
            "start_date": "2026-12-20",
        },
        "expected": "PENDING_REVIEW",
    },
    {
        "id": "E5",
        "title": "Leave type the policy does not define",
        "note": "Maternity, 5 days, balance 10",
        "input": {
            "employee_name": "Divya Pillai",
            "leave_type": "maternity",
            "requested_days": 5,
            "available_balance": 10,
            "start_date": "2027-03-01",
        },
        "expected": "REJECTED",
    },
    {
        "id": "E6",
        "title": "Fractional duration",
        "note": "Annual, 2.5 days, balance 8",
        "input": {
            "employee_name": "Rohit Gupta",
            "leave_type": "annual",
            "requested_days": 2.5,
            "available_balance": 8,
            "start_date": "2027-01-08",
            "notice_confirmed": True,
        },
        "expected": "REJECTED",
    },
]

POLICY_QUESTIONS = [
    {
        "id": "Q1",
        "question": "How many casual leave days can I take at once, and how much notice do I need?",
        "expected": "ANSWERED",
    },
    {
        "id": "Q2",
        "question": "Do I need a medical certificate for four consecutive days of sick leave?",
        "expected": "ANSWERED",
    },
    {
        "id": "Q3",
        "question": "How many leave days did our CEO take last year?",
        "expected": "NOT_IN_POLICY",
    },
    {
        "id": "Q4",
        "question": "Can I encash my unused annual leave at the end of the year?",
        "expected": "NOT_IN_POLICY",
    },
]
