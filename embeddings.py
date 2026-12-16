"""Create vectors for FAISS using OpenAI or local TF-IDF embeddings.

The local option learns its vocabulary from the policy chunks and normalizes
vectors for similarity search. It works without an API key or network access.
"""

import math
import os
import re
from collections import Counter
from typing import Dict, List

from langchain_core.embeddings import Embeddings

import config

_TOKEN_RE = re.compile(r"[a-z0-9]+")

# Common words that don't help distinguish policy clauses.
STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "been", "by", "can", "do", "does", "for", "from",
    "has", "have", "i", "if", "in", "is", "it", "its", "may", "my", "not", "of", "on", "or",
    "must", "should", "that", "the", "their", "then", "there", "these", "this", "to", "was",
    "were", "what", "when", "where", "which", "who", "will", "with", "you", "your",
}


def _features(text: str) -> List[str]:
    tokens = [tok for tok in _TOKEN_RE.findall((text or "").lower()) if tok not in STOPWORDS and len(tok) > 1]
    feats = list(tokens)
    feats.extend(f"{a} {b}" for a, b in zip(tokens, tokens[1:]))
    return feats


class LocalTfidfEmbeddings(Embeddings):
    """TF-IDF vectors, fitted once on the policy chunks."""

    def __init__(self) -> None:
        self._vocab: Dict[str, int] = {}
        self._idf: List[float] = []

    def _fit(self, texts: List[str]) -> None:
        doc_features = [Counter(_features(text)) for text in texts]
        doc_freq: Counter = Counter()
        for counts in doc_features:
            doc_freq.update(counts.keys())
        vocab = sorted(doc_freq)
        total = max(len(doc_features), 1)
        self._vocab = {term: index for index, term in enumerate(vocab)}
        self._idf = [math.log((1 + total) / (1 + doc_freq[term])) + 1.0 for term in vocab]

    def _vector(self, text: str) -> List[float]:
        if not self._vocab:
            self._fit([text])
        counts = Counter(_features(text))
        vector = [0.0] * len(self._vocab)
        for term, count in counts.items():
            index = self._vocab.get(term)
            if index is not None:
                # Log term frequency so repeated words have less influence.
                vector[index] = (1.0 + math.log(count)) * self._idf[index]
        norm = math.sqrt(sum(value * value for value in vector)) or 1.0
        return [value / norm for value in vector]

    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        # Fit once so later query vectors use the same vocabulary and IDF values.
        if not self._vocab:
            self._fit(texts)
        return [self._vector(text) for text in texts]

    def embed_query(self, text: str) -> List[float]:
        return self._vector(text)


def get_embeddings():
    """Build the configured embedding provider and return its label."""
    provider = config.EMBEDDING_PROVIDER
    if provider in ("auto", "openai") and os.getenv("OPENAI_API_KEY"):
        try:
            from langchain_openai import OpenAIEmbeddings

            return (
                OpenAIEmbeddings(model=config.OPENAI_EMBEDDING_MODEL),
                f"openai:{config.OPENAI_EMBEDDING_MODEL}",
            )
        except Exception as exc:  # pragma: no cover - depends on install
            print(f"[warn] OpenAI embeddings unavailable ({exc}); using local TF-IDF.")
    return LocalTfidfEmbeddings(), "local:tfidf"
