"""Document chunker: split text into overlapping chunks with metadata."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any

logger = logging.getLogger(__name__)


@dataclass
class Chunk:
    """A text chunk with provenance metadata."""

    content: str
    chunk_index: int
    page_number: int | None = None
    section_header: str | None = None
    token_count: int | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


class DocumentChunker:
    """Split text into overlapping chunks using recursive splitting.

    Preserves page numbers and section headers through the split.
    """

    # Split boundaries in priority order
    SEPARATORS = ["\n\n", "\n", ". ", " ", ""]

    def __init__(
        self,
        chunk_size: int = 512,
        chunk_overlap: int = 50,
        min_chunk_size: int = 50,
    ) -> None:
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.min_chunk_size = min_chunk_size

    def chunk_text(
        self,
        text: str,
        page_number: int | None = None,
        section_header: str | None = None,
    ) -> list[Chunk]:
        """Split text into chunks with metadata."""
        if not text or not text.strip():
            return []

        raw_chunks = self._recursive_split(text)
        chunks = []

        for i, content in enumerate(raw_chunks):
            content = content.strip()
            if len(content) < self.min_chunk_size:
                continue

            chunks.append(
                Chunk(
                    content=content,
                    chunk_index=i,
                    page_number=page_number,
                    section_header=section_header,
                    token_count=self._estimate_tokens(content),
                )
            )

        return chunks

    def chunk_pages(
        self,
        page_texts: list[str],
        section_headers: list[str | None] | None = None,
    ) -> list[Chunk]:
        """Chunk a multi-page document, preserving page numbers."""
        all_chunks: list[Chunk] = []
        global_index = 0

        headers = section_headers or [None] * len(page_texts)

        pairs = zip(page_texts, headers, strict=False)
        for page_num, (page_text, header) in enumerate(pairs, start=1):
            page_chunks = self.chunk_text(
                page_text,
                page_number=page_num,
                section_header=header,
            )
            for chunk in page_chunks:
                chunk.chunk_index = global_index
                global_index += 1
                all_chunks.append(chunk)

        logger.info("Created %d chunks from %d pages", len(all_chunks), len(page_texts))
        return all_chunks

    def _recursive_split(self, text: str) -> list[str]:
        """Recursively split text using the separator hierarchy."""
        return self._split_with_separators(text, self.SEPARATORS)

    def _split_with_separators(self, text: str, separators: list[str]) -> list[str]:
        """Split text at the first viable separator, recurse on oversized pieces."""
        if len(text) <= self.chunk_size:
            return [text]

        if not separators:
            # Hard split at chunk_size
            chunks = []
            for i in range(0, len(text), self.chunk_size - self.chunk_overlap):
                chunks.append(text[i : i + self.chunk_size])
            return chunks

        separator = separators[0]
        remaining = separators[1:]

        if not separator:
            # Empty separator = character-level split
            return self._split_with_separators(text, [])

        parts = text.split(separator)
        chunks: list[str] = []
        current = ""

        for part in parts:
            candidate = (current + separator + part).strip() if current else part.strip()

            if len(candidate) <= self.chunk_size:
                current = candidate
            else:
                if current:
                    chunks.append(current)
                # If part itself is too large, recurse with next separator
                if len(part) > self.chunk_size:
                    sub_chunks = self._split_with_separators(part, remaining)
                    chunks.extend(sub_chunks)
                    current = ""
                else:
                    current = part.strip()

        if current:
            chunks.append(current)

        # Add overlap
        if self.chunk_overlap > 0 and len(chunks) > 1:
            chunks = self._add_overlap(chunks)

        return chunks

    def _add_overlap(self, chunks: list[str]) -> list[str]:
        """Add overlap from the end of each chunk to the start of the next."""
        result = [chunks[0]]
        for i in range(1, len(chunks)):
            prev = chunks[i - 1]
            overlap_text = prev[-self.chunk_overlap :] if len(prev) > self.chunk_overlap else ""
            result.append(overlap_text + " " + chunks[i])
        return result

    def _estimate_tokens(self, text: str) -> int:
        """Rough token count estimate (≈ 4 chars per token)."""
        return len(text) // 4
