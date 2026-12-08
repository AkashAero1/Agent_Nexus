"""Metadata extractor: extract title, author, dates from documents."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any


@dataclass
class DocumentMetadata:
    """Extracted document metadata."""

    title: str | None = None
    author: str | None = None
    subject: str | None = None
    page_count: int = 0
    word_count: int = 0
    language: str | None = None
    extra: dict[str, Any] | None = None


class MetadataExtractor:
    """Extract metadata from document content and file properties."""

    def extract(
        self,
        text: str,
        file_metadata: dict[str, Any] | None = None,
        page_count: int = 0,
    ) -> DocumentMetadata:
        """Extract metadata from text and file-level properties.

        Args:
            text: Full document text.
            file_metadata: Metadata from the file format (PDF props, DOCX core props).
            page_count: Number of pages.

        Returns:
            DocumentMetadata with extracted fields.
        """
        file_metadata = file_metadata or {}

        title = file_metadata.get("title") or self._extract_title_from_text(text)
        author = file_metadata.get("author")
        subject = file_metadata.get("subject")
        word_count = len(text.split())

        return DocumentMetadata(
            title=title,
            author=author,
            subject=subject,
            page_count=page_count,
            word_count=word_count,
            extra={k: v for k, v in file_metadata.items() if v},
        )

    def _extract_title_from_text(self, text: str) -> str | None:
        """Try to infer a title from the first few lines of text."""
        lines = text.strip().split("\n")

        for line in lines[:5]:
            line = line.strip()
            if not line:
                continue

            # Markdown header
            md_match = re.match(r"^#+\s+(.+)$", line)
            if md_match:
                return md_match.group(1).strip()

            # Short, non-sentence line (likely a title)
            if 3 < len(line) < 200 and not line.endswith("."):
                return line

        return None
