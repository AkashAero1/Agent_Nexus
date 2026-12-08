"""Text cleaner: normalise and clean extracted document text."""

from __future__ import annotations

import re
import unicodedata


class TextCleaner:
    """Clean and normalise text extracted from documents.

    Operations:
    - Remove control characters.
    - Normalise Unicode.
    - Fix common OCR/PDF extraction artefacts.
    - Normalise whitespace.
    - Remove excessive punctuation runs.
    """

    def clean(self, text: str) -> str:
        """Apply all cleaning steps."""
        text = self._normalise_unicode(text)
        text = self._remove_control_chars(text)
        text = self._fix_ligatures(text)
        text = self._fix_hyphenation(text)
        text = self._normalise_whitespace(text)
        text = self._remove_excessive_punctuation(text)
        return text.strip()

    def _normalise_unicode(self, text: str) -> str:
        """Normalise to NFC form."""
        return unicodedata.normalize("NFC", text)

    def _remove_control_chars(self, text: str) -> str:
        """Remove non-printable control characters, keeping newlines and tabs."""
        return re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]", "", text)

    def _fix_ligatures(self, text: str) -> str:
        """Replace common ligatures with ASCII equivalents."""
        replacements = {
            "\ufb01": "fi",
            "\ufb02": "fl",
            "\ufb03": "ffi",
            "\ufb04": "ffl",
            "\u2018": "'",
            "\u2019": "'",
            "\u201c": '"',
            "\u201d": '"',
            "\u2013": "-",
            "\u2014": "--",
            "\u2026": "...",
            "\u00a0": " ",  # non-breaking space
        }
        for old, new in replacements.items():
            text = text.replace(old, new)
        return text

    def _fix_hyphenation(self, text: str) -> str:
        """Rejoin words split by end-of-line hyphens."""
        return re.sub(r"(\w)-\n(\w)", r"\1\2", text)

    def _normalise_whitespace(self, text: str) -> str:
        """Collapse whitespace runs but preserve paragraph breaks."""
        text = re.sub(r"[^\S\n]+", " ", text)
        text = re.sub(r"\n{3,}", "\n\n", text)
        # Remove trailing spaces on lines
        text = re.sub(r" +\n", "\n", text)
        return text

    def _remove_excessive_punctuation(self, text: str) -> str:
        """Remove long runs of repeated punctuation (common in PDFs)."""
        text = re.sub(r"[.\-_=]{10,}", "", text)
        return text
