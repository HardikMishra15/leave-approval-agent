"""Tests for validation, leave decisions and policy answers."""

import sys
import unittest
from pathlib import Path
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import graph as graph_module  # noqa: E402
import llm as llm_backend  # noqa: E402
import policy_rules as rules  # noqa: E402
import validation  # noqa: E402


def run(**state):
    return graph_module.APP.invoke(state)


class TestLLMResponses(unittest.TestCase):
    def test_ask_uses_text_from_provider_content_blocks(self):
        model = Mock()
        model.invoke.return_value.content = [
            {"type": "text", "text": "Relevant policy text.", "extras": {"signature": "metadata"}}
        ]

        answer = llm_backend._ask(model, "system", "question")

        self.assertEqual(answer, "Relevant policy text.")


class TestValidation(unittest.TestCase):
    """Test validation rules independently of the workflow."""

    def test_positive_whole_number_is_accepted(self):
        result = validation.validate({"leave_type": "annual", "requested_days": 2, "available_balance": 8})
        self.assertTrue(result["ok"])

    def test_zero_days_rejected(self):
        result = validation.validate({"leave_type": "annual", "requested_days": 0, "available_balance": 8})
        self.assertFalse(result["ok"])
        self.assertEqual(result["errors"][0]["code"], "INVALID_DURATION")

    def test_fraction_rejected(self):
        result = validation.validate({"leave_type": "annual", "requested_days": 2.5, "available_balance": 8})
        self.assertFalse(result["ok"])
        self.assertEqual(result["errors"][0]["code"], "INVALID_DURATION")

    def test_negative_balance_rejected(self):
        result = validation.validate({"leave_type": "annual", "requested_days": 2, "available_balance": -1})
        self.assertFalse(result["ok"])
        self.assertEqual(result["errors"][0]["code"], "NEGATIVE_BALANCE")

    def test_balance_shortfall_rejected(self):
        result = validation.validate({"leave_type": "annual", "requested_days": 9, "available_balance": 4})
        self.assertFalse(result["ok"])
        self.assertEqual(result["errors"][0]["code"], "INSUFFICIENT_BALANCE")

    def test_casual_over_three_days_rejected(self):
        result = validation.validate({"leave_type": "casual", "requested_days": 4, "available_balance": 7})
        self.assertFalse(result["ok"])
        self.assertEqual(result["errors"][0]["code"], "CASUAL_LIMIT_EXCEEDED")

    def test_unpaid_leave_ignores_balance(self):
        result = validation.validate({"leave_type": "unpaid", "requested_days": 3, "available_balance": 0})
        self.assertTrue(result["ok"])

    def test_unknown_leave_type_rejected(self):
        result = validation.validate({"leave_type": "maternity", "requested_days": 5, "available_balance": 10})
        self.assertFalse(result["ok"])
        self.assertEqual(result["errors"][0]["code"], "UNSUPPORTED_LEAVE_TYPE")


class TestDecisions(unittest.TestCase):
    """Test decisions through the compiled workflow."""

    def test_annual_within_balance_approved(self):
        state = run(leave_type="annual", requested_days=2, available_balance=8, notice_confirmed=True)
        self.assertEqual(state["decision"], "APPROVED")

    def test_annual_short_notice_needs_review(self):
        state = run(leave_type="annual", requested_days=2, available_balance=8, notice_confirmed=False)
        self.assertEqual(state["decision"], "PENDING_REVIEW")

    def test_sick_short_approved(self):
        state = run(leave_type="sick", requested_days=2, available_balance=5)
        self.assertEqual(state["decision"], "APPROVED")

    def test_sick_long_without_certificate_needs_review(self):
        state = run(leave_type="sick", requested_days=4, available_balance=8, certificate_verified=False)
        self.assertEqual(state["decision"], "PENDING_REVIEW")

    def test_sick_long_with_certificate_approved(self):
        state = run(leave_type="sick", requested_days=4, available_balance=8, certificate_verified=True)
        self.assertEqual(state["decision"], "APPROVED")

    def test_unpaid_never_auto_approved(self):
        state = run(leave_type="unpaid", requested_days=3, available_balance=0, manager_approved=True, hr_approved=True)
        self.assertEqual(state["decision"], "PENDING_REVIEW")

    def test_invalid_request_skips_decision_node(self):
        state = run(leave_type="annual", requested_days=9, available_balance=4)
        trace = " ".join(state.get("trace", []))
        self.assertIn("reject_request", trace)
        self.assertNotIn("decide_leave", trace)

    def test_explanation_names_a_policy_section(self):
        state = run(leave_type="annual", requested_days=9, available_balance=4)
        self.assertIn("section", state["explanation"].lower())


class TestPolicyQuestions(unittest.TestCase):
    def test_covered_question_is_answered(self):
        state = run(question="Do I need a medical certificate for four days of sick leave?")
        self.assertEqual(state["decision"], "ANSWERED")
        self.assertGreater(len(state["policy_answer"]), 30)

    def test_out_of_scope_question_refused(self):
        state = run(question="How many leave days did the CEO take last year?")
        self.assertEqual(state["decision"], "NOT_IN_POLICY")
        self.assertIn("not available in the policy", state["policy_answer"].lower())

    def test_encashment_refused(self):
        state = run(question="Can I encash unused annual leave?")
        self.assertEqual(state["decision"], "NOT_IN_POLICY")


class TestRules(unittest.TestCase):
    def test_out_of_scope_detection(self):
        self.assertIsNotNone(rules.out_of_scope_topic("what is the CEO's leave history"))
        self.assertIsNone(rules.out_of_scope_topic("how much casual leave can I take"))

    def test_leave_type_aliases(self):
        self.assertEqual(rules.normalize_leave_type("Annual Leave")[0], "annual")
        self.assertEqual(rules.normalize_leave_type("SL")[0], "sick")


if __name__ == "__main__":
    unittest.main()
