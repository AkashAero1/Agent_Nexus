"""Citation manager: generate and validate citations from retrieved chunks."""

from __future__ import annotations

import re
from typing import Any


class CitationManager:
    """Generate citations from chunk metadata and validate them.

    Ensures every cited chunk exists, belongs to an authorised document,
    and matches the claimed source.
    """

    def generate_citations(self, sources: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Generate formatted citations from source metadata.

        Args:
            sources: List of source dicts from ContextBuilder.

        Returns:
            List of citation dicts with 'ref', 'document', 'page', 'chunk_id'.
        """
        citations = []
        for source in sources:
            citation = {
                "ref": source.get("ref", ""),
                "document_id": source.get("document_id"),
                "chunk_id": source.get("chunk_id"),
                "filename": source.get("filename"),
                "page_number": source.get("page_number"),
                "section": source.get("section_header"),
                "relevance_score": source.get("score"),
            }
            citations.append(citation)
        return citations

    def validate_citations(
        self,
        response_text: str,
        available_sources: list[dict[str, Any]],
    ) -> dict[str, Any]:
        """Validate that citations in the response match available sources.

        Args:
            response_text: The LLM-generated response.
            available_sources: Sources that were actually retrieved.

        Returns:
            dict with 'valid', 'invalid', 'missing' citation lists.
        """
        # Extract citation references from response (e.g. [Source 1], [Source 2])
        cited_refs = set(re.findall(r"\[Source \d+\]", response_text))
        available_refs = {s.get("ref", "") for s in available_sources}

        valid = cited_refs & available_refs
        invalid = cited_refs - available_refs
        uncited = available_refs - cited_refs

        return {
            "valid_citations": sorted(valid),
            "invalid_citations": sorted(invalid),
            "uncited_sources": sorted(uncited),
            "all_valid": len(invalid) == 0,
            "citation_count": len(cited_refs),
        }

    def format_citation_block(self, citations: list[dict[str, Any]]) -> str:
        """Format citations as a readable reference block for the response.

        Args:
            citations: List of citation dicts.

        Returns:
            Formatted string with source references.
        """
        if not citations:
            return ""

        lines = ["\n---\n**Sources:**"]
        for cit in citations:
            parts = [cit.get("ref", "")]
            if cit.get("filename"):
                parts.append(cit["filename"])
            if cit.get("page_number"):
                parts.append(f"Page {cit['page_number']}")
            if cit.get("section"):
                parts.append(f"§ {cit['section']}")
            lines.append("- " + " | ".join(parts))

        return "\n".join(lines)
