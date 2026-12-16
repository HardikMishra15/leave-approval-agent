"""Model-backed policy explanations with a local fallback.

OpenAI or Gemini can explain retrieved policy text and answer questions. Without
an API key, the app quotes the closest matching sentences instead. Leave
decisions are made separately in Python.
"""

import os
import re
from typing import List, Optional, Tuple

import config

_SENTENCE_SPLIT = re.compile(r"(?<=[.;])\s+|\n+")
_WORD_RE = re.compile(r"[a-z0-9]+")

SYSTEM_ANALYST = (
    "You are a policy analyst for a fictional HR leave policy. You never approve or "
    "reject a request; a separate deterministic checker does that. Use only the policy "
    "excerpts you are given. If the excerpts do not state something, say it is not "
    "stated in the policy. Cite section numbers when the excerpt shows them. Be brief: "
    "at most five short lines, no preamble."
)

SYSTEM_ANSWERER = (
    "Answer the employee's question using only the policy excerpts provided. If the "
    "excerpts do not contain the answer, reply with exactly NOT_IN_POLICY and nothing "
    "else. Cite section numbers when visible. Under 100 words."
)


def build_llm() -> Tuple[Optional[object], str]:
    """Return the configured model and a label, or None for offline mode."""
    provider = config.LLM_PROVIDER

    if provider in ("auto", "openai") and os.getenv("OPENAI_API_KEY"):
        try:
            from langchain_openai import ChatOpenAI

            return ChatOpenAI(model=config.OPENAI_MODEL, temperature=0), f"openai:{config.OPENAI_MODEL}"
        except Exception as exc:  # pragma: no cover - depends on install
            print(f"[warn] ChatOpenAI unavailable ({exc}); trying next backend.")

    if provider in ("auto", "gemini") and (os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY")):
        if not os.getenv("GOOGLE_API_KEY"):
            os.environ["GOOGLE_API_KEY"] = os.environ["GEMINI_API_KEY"]
        try:
            from langchain_google_genai import ChatGoogleGenerativeAI

            return (
                ChatGoogleGenerativeAI(model=config.GEMINI_MODEL, temperature=0),
                f"gemini:{config.GEMINI_MODEL}",
            )
        except Exception as exc:  # pragma: no cover - depends on install
            print(f"[warn] Gemini backend unavailable ({exc}); using offline extractor.")

    return None, "offline:extractive"


def _ask(llm, system: str, user: str) -> Optional[str]:
    """Return response text, or None if no model is set or a call fails."""
    if llm is None:
        return None
    try:
        response = llm.invoke([("system", system), ("human", user)])
        text = getattr(response, "content", None)
        if isinstance(text, list):
            parts = []
            for part in text:
                if isinstance(part, str):
                    parts.append(part)
                elif isinstance(part, dict):
                    block_text = part.get("text")
                    if isinstance(block_text, str):
                        parts.append(block_text)
                else:
                    block_text = getattr(part, "text", None)
                    if isinstance(block_text, str):
                        parts.append(block_text)
            text = " ".join(parts)
        if not isinstance(text, str):
            return None
        text = text.strip()
        return text or None
    except Exception as exc:  # pragma: no cover - network/model failures
        print(f"[warn] model call failed ({exc}); using offline extractor.")
        return None


def _tokens(text: str) -> List[str]:
    return _WORD_RE.findall((text or "").lower())


def extractive_summary(query: str, context: str, max_sentences: int = 4) -> str:
    """Return the best-matching policy sentences without generating new text."""
    # Use only the top clauses to avoid matches based on a shared word alone.
    blocks = [block for block in (context or "").split("\n\n") if block.strip()][:2]
    context = "\n".join(blocks)

    wanted = set(_tokens(query))
    sentences = [s.strip() for s in _SENTENCE_SPLIT.split(context) if len(s.strip()) > 40]
    if not sentences:
        return "No policy text was retrieved."

    scored = []
    for order, sentence in enumerate(sentences):
        words = set(_tokens(sentence))
        overlap = len(wanted & words)
        if overlap:
            scored.append((overlap, order, sentence))
    scored.sort(key=lambda item: (-item[0], item[1]))

    picked = sorted(scored[:max_sentences], key=lambda item: item[1])
    if not picked:
        return "No policy sentence matched this request."
    return "\n".join(f"- {sentence}" for _, _, sentence in picked)


def interpret(llm, request_text: str, context: str, query: str) -> str:
    """Explain the relevant policy conditions without making a decision."""
    prompt = (
        f"Employee request:\n{request_text}\n\n"
        f"Policy excerpts:\n{context}\n\n"
        "Name the sections that apply, the numeric limits or conditions they set for "
        "this request, and any fact the request leaves out. Do not decide the case."
    )
    answer = _ask(llm, SYSTEM_ANALYST, prompt)
    if answer:
        return answer
    return extractive_summary(query, context)


def answer_question(llm, question: str, context: str) -> str:
    """Answer a policy question using the retrieved text."""
    prompt = f"Question: {question}\n\nPolicy excerpts:\n{context}"
    answer = _ask(llm, SYSTEM_ANSWERER, prompt)
    if answer:
        return answer
    return extractive_summary(question, context, max_sentences=3)
