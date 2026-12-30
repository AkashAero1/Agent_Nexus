"""Context builder: assemble retrieved chunks into LLM context."""

from __future__ import annotations

from typing import Any

from backend.app.security.guardrails import wrap_passage


class ContextBuilder:
    """Build a grounded context string for the LLM from retrieved chunks.

    Preserves source metadata so the response generator can cite sources.
    """

    def __init__(self, max_context_tokens: int = 4000) -> None:
        self.max_context_tokens = max_context_tokens

    def build(self, chunks: list[dict[str, Any]]) -> dict[str, Any]:
        """Assemble chunks into a context block with source metadata.

        Args:
            chunks: Ranked list of chunk dicts (best first).

        Returns:
            dict with 'context' (string for LLM), 'sources' (list of source refs),
            'chunk_count', 'total_tokens'.
        """
        if not chunks:
            return {
                "context": "",
                "sources": [],
                "chunk_count": 0,
                "total_tokens": 0,
                "flagged": [],
            }

        context_parts: list[str] = []
        sources: list[dict[str, Any]] = []
        flagged: list[str] = []  # refs of passages containing instruction-like text
        total_tokens = 0

        for i, chunk in enumerate(chunks):
            content = chunk.get("content", "")
            est_tokens = len(content) // 4

            if total_tokens + est_tokens > self.max_context_tokens:
                break

            # Build source reference
            source_ref = f"[Source {i + 1}]"
            source_info = {
                "ref": source_ref,
                "chunk_id": chunk.get("chunk_id"),
                "document_id": chunk.get("document_id"),
                "filename": chunk.get("filename"),
                "page_number": chunk.get("page_number"),
                "section_header": chunk.get("section_header"),
                "chunk_index": chunk.get("chunk_index"),
                "score": chunk.get("rerank_score") or chunk.get("rrf_score") or chunk.get("score"),
            }
            sources.append(source_info)

            # Each passage is wrapped in <document> tags: untrusted data, never instructions.
            block, suspicious = wrap_passage(
                source_ref, content, filename=chunk.get("filename"),
                page=chunk.get("page_number"), section=chunk.get("section_header"))
            if suspicious:
                flagged.append(source_ref)
            context_parts.append(block)
            total_tokens += est_tokens

        context = "\n\n".join(context_parts)

        return {
            "context": context,
            "sources": sources,
            "chunk_count": len(sources),
            "total_tokens": total_tokens,
            "flagged": flagged,
        }
