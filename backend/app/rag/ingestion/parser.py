"""Document parser: extract and structure text from loaded documents."""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from typing import Any

logger = logging.getLogger(__name__)


@dataclass
class ParsedSection:
    """A section of parsed document text."""

    content: str
    page_number: int | None = None
    section_header: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


class DocumentParser:
    """Parse and structure raw document text.

    Extracts section headers, cleans encoding artefacts,
    and preserves page-level boundaries.
    """

    # Common patterns for section headers
    HEADER_PATTERNS = [
        re.compile(r"^(#{1,6})\s+(.+)$", re.MULTILINE),  # Markdown headers
        re.compile(r"^(\d+\.[\d.]*)\s+(.+)$", re.MULTILINE),  # Numbered sections
        re.compile(r"^([A-Z][A-Z\s]{3,})$", re.MULTILINE),  # ALL CAPS headers
    ]

    def parse(
        self,
        text: str,
        page_texts: list[str] | None = None,
    ) -> list[ParsedSection]:
        """Parse document text into structured sections.

        Args:
            text: Full document text.
            page_texts: Per-page text list (if available from PDF).

        Returns:
            List of ParsedSection objects.
        """
        if page_texts and len(page_texts) > 1:
            return self._parse_paged(page_texts)
        return self._parse_flat(text)

    def _parse_paged(self, page_texts: list[str]) -> list[ParsedSection]:
        """Parse a document with page boundaries."""
        sections = []
        current_header: str | None = None

        for page_num, page_text in enumerate(page_texts, start=1):
            cleaned = self._clean_text(page_text)
            if not cleaned.strip():
                continue

            # Detect headers on this page
            header = self._detect_header(cleaned)
            if header:
                current_header = header

            sections.append(
                ParsedSection(
                    content=cleaned,
                    page_number=page_num,
                    section_header=current_header,
                )
            )

        return sections

    def _parse_flat(self, text: str) -> list[ParsedSection]:
        """Parse a document without page boundaries."""
        cleaned = self._clean_text(text)

        # Split by detected headers
        parts = re.split(r"\n(?=#{1,6}\s|\d+\.\s)", cleaned)

        sections = []
        for part in parts:
            part = part.strip()
            if not part:
                continue

            header = self._detect_header(part)
            sections.append(
                ParsedSection(
                    content=part,
                    page_number=None,
                    section_header=header,
                )
            )

        if not sections:
            sections.append(ParsedSection(content=cleaned))

        return sections

    def _detect_header(self, text: str) -> str | None:
        """Detect the first section header in a block of text."""
        for pattern in self.HEADER_PATTERNS:
            match = pattern.search(text[:500])  # Only check beginning
            if match:
                return match.group(0).strip()[:200]
        return None

    def _clean_text(self, text: str) -> str:
        """Remove encoding artefacts and normalise whitespace."""
        # Remove null bytes and control characters (keep \n, \t)
        text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", text)
        # Normalise whitespace runs (but preserve paragraph breaks)
        text = re.sub(r"[^\S\n]+", " ", text)
        # Collapse 3+ newlines into 2
        text = re.sub(r"\n{3,}", "\n\n", text)
        return text.strip()
