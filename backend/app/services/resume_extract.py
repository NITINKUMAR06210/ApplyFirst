"""Extract plain text from resume files (PDF / DOCX)."""

from __future__ import annotations

import io

import pymupdf
from docx import Document


def extract_resume_text(data: bytes, mime_hint: str | None, filename: str) -> str:
    """Return normalized plain text from PDF or DOCX bytes."""

    lower = filename.lower()
    if mime_hint == "application/pdf" or lower.endswith(".pdf"):
        return _extract_pdf(data)
    if (
        mime_hint
        in (
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            "application/msword",
        )
        or lower.endswith(".docx")
    ):
        return _extract_docx(data)
    raise ValueError("Unsupported file type. Upload a PDF or DOCX.")


def _extract_pdf(data: bytes) -> str:
    doc = pymupdf.open(stream=data, filetype="pdf")
    try:
        parts: list[str] = []
        for page in doc:
            parts.append(page.get_text("text"))
        return "\n".join(p.strip() for p in parts if p and p.strip())
    finally:
        doc.close()


def _extract_docx(data: bytes) -> str:
    buffer = io.BytesIO(data)
    document = Document(buffer)
    paragraphs = [p.text.strip() for p in document.paragraphs if p.text.strip()]
    return "\n".join(paragraphs)
