"""Load the policy PDF, split it into clauses and retrieve relevant text.

Numbered clauses are kept separate so retrieved passages stay tied to a
specific rule. If the headings can't be identified, the loader falls back to a
recursive text split. Retrieved text is passed to the model as context; the PDF
isn't used for training.
"""

import math
import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from langchain_community.document_loaders import PyPDFLoader
from langchain_community.vectorstores import FAISS
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

import config
from embeddings import get_embeddings

# Match headings such as "1. Purpose and scope" and "3.1 Requested leave days".
_CLAUSE_RE = re.compile(r"(?m)^[ \t]*(\d{1,2}(?:\.\d{1,2})?)\.?[ \t]+(?=[A-Z])")

_INDEX: Optional[FAISS] = None
_INDEX_META: Dict[str, object] = {}


def _page_for_offset(offsets: List[int], position: int) -> int:
    page = 1
    for index, start in enumerate(offsets, start=1):
        if position >= start:
            page = index
    return page


def split_policy(pages: List[Document]) -> List[Document]:
    """Split the policy into chunks at numbered headings."""
    texts = [page.page_content for page in pages]
    full_text = "\n".join(texts)

    offsets, running = [], 0
    for text in texts:
        offsets.append(running)
        running += len(text) + 1

    matches = list(_CLAUSE_RE.finditer(full_text))
    if len(matches) < 6:
        # If the clause headings aren't clear, split by text length instead.
        splitter = RecursiveCharacterTextSplitter(
            chunk_size=config.CHUNK_SIZE,
            chunk_overlap=config.CHUNK_OVERLAP,
            separators=["\n\n", "\n", "; ", ". ", " "],
        )
        return splitter.split_documents(pages)

    # Keep top-level section titles to include with each clause.
    titles: Dict[str, str] = {}
    for match in matches:
        number = match.group(1)
        if "." not in number:
            line_end = full_text.find("\n", match.start())
            heading = full_text[match.start():line_end].strip()
            titles[number] = heading.split(".", 1)[-1].strip()

    chunks: List[Document] = []
    preamble = full_text[: matches[0].start()].strip()
    if preamble:
        chunks.append(
            Document(
                page_content=f"Policy cover note. {preamble}",
                metadata={"clause": "preamble", "section": "preamble", "page": 1},
            )
        )

    for index, match in enumerate(matches):
        start = match.start()
        end = matches[index + 1].start() if index + 1 < len(matches) else len(full_text)
        body = " ".join(full_text[start:end].split())
        if len(body) < 40:
            continue
        clause = match.group(1)
        section = clause.split(".")[0]
        title = titles.get(section, "")
        label = f"Section {clause}" + (f" ({title})" if title and "." in clause else "")
        page = _page_for_offset(offsets, start)

        # Split long example sections so each result contains one example.
        for piece, piece_label in _split_examples(body, label):
            chunks.append(
                Document(
                    page_content=f"{piece_label}. {piece}",
                    metadata={"clause": clause, "section": section, "page": page},
                )
            )
    return chunks


def _split_examples(body: str, label: str):
    """Split a section into separate worked examples when possible."""
    starts = [match.start() for match in re.finditer(r"Example [A-Z]:", body)]
    if len(starts) < 2:
        return [(body, label)]

    pieces = []
    head = body[: starts[0]].strip()
    if head:
        pieces.append((head, label))
    for position, begin in enumerate(starts):
        finish = starts[position + 1] if position + 1 < len(starts) else len(body)
        text = body[begin:finish].strip()
        name = text.split(":", 1)[0].strip()
        pieces.append((text, f"{label} - {name}"))
    return pieces


def build_index(pdf_path: Optional[Path] = None) -> Tuple[FAISS, Dict[str, object]]:
    """Load and index the policy PDF."""
    path = Path(pdf_path or config.POLICY_PDF)
    if not path.exists():
        raise FileNotFoundError(
            f"Policy PDF not found at {path}. Put Employee_Leave_Policy_2026.pdf in data/ "
            "or set POLICY_PDF_PATH."
        )

    pages = PyPDFLoader(str(path)).load()
    chunks = split_policy(pages)
    if not chunks:
        raise ValueError(f"No text could be extracted from {path}")

    for number, chunk in enumerate(chunks):
        chunk.metadata["chunk_id"] = number

    embeddings, label = get_embeddings()
    vectorstore = FAISS.from_documents(chunks, embeddings)
    meta = {
        "pdf": str(path),
        "pages": len(pages),
        "chunks": len(chunks),
        "embeddings": label,
        "strategy": "one chunk per numbered clause",
    }
    return vectorstore, meta


def get_index() -> Tuple[FAISS, Dict[str, object]]:
    """Build the index once and reuse it for this process."""
    global _INDEX, _INDEX_META
    if _INDEX is None:
        _INDEX, _INDEX_META = build_index()
    return _INDEX, _INDEX_META


def retrieve(query: str, k: Optional[int] = None) -> List[Dict[str, object]]:
    """Return the closest policy clauses and their metadata."""
    vectorstore, _ = get_index()
    hits = vectorstore.similarity_search_with_score(query, k=k or config.TOP_K)
    results: List[Dict[str, object]] = []
    for document, score in hits:
        # FAISS returns squared L2. For unit vectors that is 2 - 2*cosine.
        squared = float(score)
        results.append(
            {
                "chunk_id": document.metadata.get("chunk_id"),
                "clause": document.metadata.get("clause"),
                "page": document.metadata.get("page"),
                "distance": round(math.sqrt(max(squared, 0.0)), 3),
                "similarity": round(max(0.0, 1.0 - squared / 2.0), 3),
                "text": document.page_content.strip(),
            }
        )
    return results


def format_context(hits: List[Dict[str, object]]) -> str:
    """Format retrieved clauses for the model prompt."""
    blocks = []
    for hit in hits:
        blocks.append(
            f"[clause {hit['clause']} | page {hit['page']} | similarity {hit['similarity']}]\n{hit['text']}"
        )
    return "\n\n".join(blocks)


def best_similarity(hits: List[Dict[str, object]]) -> Optional[float]:
    if not hits:
        return None
    return max(float(hit["similarity"]) for hit in hits) # type: ignore
