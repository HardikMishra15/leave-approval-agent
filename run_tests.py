"""Run the required scenarios and policy questions.

    python run_tests.py

Prints the result for each case and exits with an error if any check fails.
"""

import sys

import graph as graph_module
import nodes
import rag
from samples import MANDATORY_CASES, POLICY_QUESTIONS


def check_cases() -> int:
    failures = 0
    print("=" * 78)
    print("LEAVE APPROVAL AGENT - TEST RUN")
    print("=" * 78)
    _, meta = rag.get_index()
    print(f"policy: {meta['chunks']} chunks from {meta['pages']} pages | embeddings: {meta['embeddings']}")
    print(f"explanation model: {nodes._LLM_LABEL}")
    print("-" * 78)

    for case in MANDATORY_CASES:
        state = graph_module.APP.invoke(dict(case["input"])) # type: ignore
        got = state.get("decision")
        ok = got == case["expected"]
        failures += 0 if ok else 1
        print(
            f"[{'PASS' if ok else 'FAIL'}] {case['id']}  {case['title']:<32} "
            f"expected {case['expected']:<15} got {got}"
        )
        print(f"       {case['note']}")
        explanation = state.get("explanation", "")
        if len(explanation) > 200:
            explanation = explanation[:200].rsplit(" ", 1)[0] + " ..."
        print(f"       {explanation}")

    print("-" * 78)
    for item in POLICY_QUESTIONS:
        state = graph_module.APP.invoke({"question": item["question"]})
        got = state.get("decision")
        answer = (state.get("policy_answer") or "").strip()
        ok = got == item["expected"] and len(answer) > 30
        if item["expected"] == "NOT_IN_POLICY":
            ok = ok and "not available in the policy" in answer.lower()
        failures += 0 if ok else 1
        print(f"[{'PASS' if ok else 'FAIL'}] {item['id']}  question -> {got}")
        print(f"       Q: {item['question']}")
        print(f"       A: {answer[:240]}")

    total = len(MANDATORY_CASES) + len(POLICY_QUESTIONS)
    print("-" * 78)
    print(f"RESULT: {total - failures}/{total} checks passed")
    print("=" * 78)
    return failures


if __name__ == "__main__":
    sys.exit(1 if check_cases() else 0)
