"""Document loader: reads PDF, DOCX, TXT, and Markdown files."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


@dataclass
class LoadedDocument:
    """Represents a loaded document with extracted text and metadata."""

    text: str
    filename: str
    file_type: str
    page_texts: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)
    page_count: int = 0


class DocumentLoader:
    """Load documents from disk in supported formats.

    Supported: PDF (PyMuPDF), DOCX (python-docx), TXT, Markdown.
    """

    SUPPORTED_TYPES = {".pdf", ".docx", ".txt", ".md"}

    def load(self, file_path: str | Path) -> LoadedDocument:
        """Load a document from the given path."""
        path = Path(file_path)
        if not path.exists():
            raise FileNotFoundError(f"File not found: {path}")

        ext = path.suffix.lower()
        if ext not in self.SUPPORTED_TYPES:
            raise ValueError(f"Unsupported file type: {ext}")

        loader_map = {
            ".pdf": self._load_pdf,
            ".docx": self._load_docx,
            ".txt": self._load_text,
            ".md": self._load_text,
        }

        loader = loader_map[ext]
        doc = loader(path)
        doc.filename = path.name
        doc.file_type = ext.lstrip(".")

        logger.info("Loaded %s: %d pages, %d chars", path.name, doc.page_count, len(doc.text))
        return doc

    def _load_pdf(self, path: Path) -> LoadedDocument:
        """Load a PDF file using PyMuPDF."""
        import fitz  # PyMuPDF

        doc = fitz.open(str(path))
        page_texts = []

        for page in doc:
            page_texts.append(page.get_text("text"))

        full_text = "\n\n".join(page_texts)

        metadata = {}
        pdf_meta = doc.metadata
        if pdf_meta:
            metadata["title"] = pdf_meta.get("title", "")
            metadata["author"] = pdf_meta.get("author", "")
            metadata["subject"] = pdf_meta.get("subject", "")
            metadata["creator"] = pdf_meta.get("creator", "")

        result = LoadedDocument(
            text=full_text,
            filename="",
            file_type="pdf",
            page_texts=page_texts,
            page_count=len(page_texts),
            metadata=metadata,
        )
        doc.close()
        return result

    def _load_docx(self, path: Path) -> LoadedDocument:
        """Load a DOCX file using python-docx."""
        from docx import Document as DocxDocument

        doc = DocxDocument(str(path))
        paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
        full_text = "\n\n".join(paragraphs)

        metadata = {}
        core = doc.core_properties
        if core:
            metadata["title"] = core.title or ""
            metadata["author"] = core.author or ""
            metadata["subject"] = core.subject or ""

        return LoadedDocument(
            text=full_text,
            filename="",
            file_type="docx",
            page_texts=[full_text],  # DOCX doesn't have pages
            page_count=1,
            metadata=metadata,
        )

    def _load_text(self, path: Path) -> LoadedDocument:
        """Load a plain text or Markdown file."""
        text = path.read_text(encoding="utf-8", errors="replace")

        return LoadedDocument(
            text=text,
            filename="",
            file_type=path.suffix.lstrip("."),
            page_texts=[text],
            page_count=1,
            metadata={},
        )
