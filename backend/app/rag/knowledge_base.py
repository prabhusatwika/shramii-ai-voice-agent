"""Local FAQ, service policy, and repair price-list RAG using LangChain."""

import json
import re
from pathlib import Path
from typing import Any

from langchain_core.callbacks import CallbackManagerForRetrieverRun
from langchain_core.documents import Document
from langchain_core.retrievers import BaseRetriever

_KB_PATH = Path(__file__).parent / "data" / "knowledge_base.json"


def load_knowledge_documents() -> list[Document]:
    """Load local FAQ and price list entries as LangChain Documents."""
    raw_items: list[dict[str, Any]] = json.loads(_KB_PATH.read_text(encoding="utf-8"))
    docs: list[Document] = []
    for item in raw_items:
        docs.append(
            Document(
                page_content=f"{item['title']}: {item['content']}",
                metadata={
                    "id": item["id"],
                    "category": item["category"],
                    "title": item["title"],
                    "keywords": item["keywords"],
                },
            )
        )
    return docs


_STOPWORDS = {
    "a", "an", "the", "is", "are", "was", "were", "of", "for", "to", "in",
    "on", "at", "and", "or", "what", "how", "much", "does", "do", "can",
    "my", "me", "i", "it", "this", "that", "with", "cost", "price",
}


class LocalKnowledgeRetriever(BaseRetriever):
    """Lightweight keyword-scored LangChain retriever (no heavyweight local models)."""

    documents: list[Document]
    top_k: int = 3

    def _get_relevant_documents(
        self,
        query: str,
        *,
        run_manager: CallbackManagerForRetrieverRun | None = None,
    ) -> list[Document]:
        del run_manager
        normalized = query.lower()
        tokens = set(re.findall(r"[a-z0-9]+", normalized)) - _STOPWORDS

        scored: list[tuple[int, Document]] = []
        for doc in self.documents:
            score = 0
            keywords: list[str] = doc.metadata.get("keywords", [])
            for kw in keywords:
                if re.search(rf"\b{re.escape(kw)}\b", normalized):
                    score += 3 if " " in kw else 2
            doc_tokens = set(re.findall(r"[a-z0-9]+", doc.page_content.lower())) - _STOPWORDS
            score += len(tokens & doc_tokens)
            # Require at least one keyword match or >= 2 meaningful token overlaps.
            if score >= 2:
                scored.append((score, doc))

        scored.sort(key=lambda pair: pair[0], reverse=True)
        return [doc for _, doc in scored[: self.top_k]]


def query_knowledge_base(query: str) -> dict[str, Any]:
    """Retrieve grounded FAQ/pricing context or flag unknown queries for escalation."""
    retriever = LocalKnowledgeRetriever(documents=load_knowledge_documents())
    docs = retriever.invoke(query)

    # Extra guard: if the customer asks for an unknown/imported/exotic part cost,
    # ensure we do not falsely match a generic policy when pricing isn't present.
    normalized = query.lower()
    asks_price = any(
        term in normalized
        for term in ("cost", "price", "rate", "charge", "kitna", "kharcha", "quote", "how much")
    )
    pricing_docs = [d for d in docs if d.metadata.get("category") == "pricing"]

    if asks_price and not pricing_docs:
        return {
            "found": False,
            "answer": (
                "Pricing information for this specific repair is not available in our "
                "local price list. Escalating to a human specialist for an accurate quote."
            ),
            "sources": [],
            "escalate_to_human": True,
        }

    if not docs:
        return {
            "found": False,
            "answer": (
                "This information is unavailable in our local knowledge base. "
                "Escalating to a human representative."
            ),
            "sources": [],
            "escalate_to_human": True,
        }

    return {
        "found": True,
        "answer": " ".join(d.page_content for d in docs),
        "sources": [d.metadata.get("id") for d in docs],
        "escalate_to_human": False,
    }
