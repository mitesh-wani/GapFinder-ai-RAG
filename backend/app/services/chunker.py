"""
Chunker — splits OCR text into searchable chunks.

Rules:
- notes/textbook: split on headings, then paragraph boundaries for oversized sections
- pyq: split on question boundaries (Q1., 1., etc.)
- Chunks preserve exact OCR text (whitespace normalization only)
- Each chunk has: chunk_index, page_number, section_title, content
"""

import re
from dataclasses import dataclass


@dataclass
class Chunk:
    chunk_index: int
    page_number: int
    section_title: str | None
    content: str


# Heading patterns: numbered (3.2), ALL-CAPS lines, markdown #, "Chapter N"
HEADING_PATTERN = re.compile(
    r'^(?:'
    r'\d+(?:\.\d+)*\s+\S'   # numbered like "3.2 Memory"
    r'|#{1,4}\s+'            # markdown headings
    r'|Chapter\s+\d+'       # "Chapter 3"
    r'|UNIT\s+\S'            # "UNIT I" or "UNIT 1"
    r')',
    re.MULTILINE | re.IGNORECASE,
)

ALL_CAPS_LINE = re.compile(r'^[A-Z][A-Z\s\-:,]{5,}$', re.MULTILINE)

# PYQ question boundary patterns
QUESTION_PATTERN = re.compile(
    r'^(?:'
    r'Q\.?\s*\d+'            # Q1, Q.1, Q 1
    r'|\d+\.\s+'             # 1. Question text
    r'|Question\s+\d+'       # Question 1
    r'|\([a-z]\)\s+'         # (a) sub-question
    r')',
    re.MULTILINE | re.IGNORECASE,
)

TARGET_MIN_WORDS = 80
TARGET_MAX_WORDS = 800
SPLIT_TARGET_WORDS = 450  # midpoint for splitting oversized sections
OVERLAP_WORDS = 50


def chunk_text(pages_text: list[tuple[int, str]], source_type: str) -> list[Chunk]:
    """
    Split page texts into chunks.

    Args:
        pages_text: list of (page_number, text) tuples
        source_type: "notes", "textbook", or "pyq"

    Returns:
        List of Chunk objects with sequential chunk_index
    """
    if source_type == "pyq":
        return _chunk_pyq(pages_text)
    else:
        return _chunk_notes(pages_text)


def _chunk_notes(pages_text: list[tuple[int, str]]) -> list[Chunk]:
    """Split notes/textbook by headings, then by paragraph for oversized sections."""
    # Combine all pages with page markers
    sections: list[tuple[int, str | None, str]] = []  # (page_num, heading, text)

    for page_num, text in pages_text:
        text = _normalize_whitespace(text)
        if not text.strip():
            continue

        # Find headings in this page
        lines = text.split("\n")
        current_heading = None
        current_lines: list[str] = []
        current_page = page_num

        for line in lines:
            is_heading = bool(HEADING_PATTERN.match(line.strip())) or bool(ALL_CAPS_LINE.match(line.strip()))

            if is_heading and current_lines:
                # Save previous section
                content = "\n".join(current_lines).strip()
                if content:
                    sections.append((current_page, current_heading, content))
                current_heading = line.strip()
                current_lines = []
                current_page = page_num
            elif is_heading:
                current_heading = line.strip()
            else:
                current_lines.append(line)

        # Save last section of this page
        if current_lines:
            content = "\n".join(current_lines).strip()
            if content:
                sections.append((current_page, current_heading, content))

    # If no headings were found, treat the whole text as one section per page
    if not sections:
        for page_num, text in pages_text:
            text = _normalize_whitespace(text).strip()
            if text:
                sections.append((page_num, None, text))

    # Now split oversized sections and merge tiny ones
    chunks: list[Chunk] = []
    chunk_idx = 0

    for page_num, heading, content in sections:
        word_count = len(content.split())

        if word_count > TARGET_MAX_WORDS:
            # Split on paragraph boundaries
            pieces = _split_by_paragraphs(content, SPLIT_TARGET_WORDS, OVERLAP_WORDS)
            for piece in pieces:
                if piece.strip():
                    chunks.append(Chunk(
                        chunk_index=chunk_idx,
                        page_number=page_num,
                        section_title=heading,
                        content=piece.strip(),
                    ))
                    chunk_idx += 1
        elif word_count < TARGET_MIN_WORDS and chunks:
            # Merge into previous chunk
            chunks[-1].content += "\n\n" + content
        else:
            chunks.append(Chunk(
                chunk_index=chunk_idx,
                page_number=page_num,
                section_title=heading,
                content=content,
            ))
            chunk_idx += 1

    # Remove any empty chunks
    chunks = [c for c in chunks if c.content.strip()]

    # Re-index
    for i, c in enumerate(chunks):
        c.chunk_index = i

    return chunks


def _chunk_pyq(pages_text: list[tuple[int, str]]) -> list[Chunk]:
    """Split PYQ papers by question boundaries. One chunk per question."""
    chunks: list[Chunk] = []
    chunk_idx = 0

    for page_num, text in pages_text:
        text = _normalize_whitespace(text)
        if not text.strip():
            continue

        # Split on question patterns
        parts = QUESTION_PATTERN.split(text)
        matches = QUESTION_PATTERN.findall(text)

        # First part (before any question) — skip if too short
        if parts and parts[0].strip() and len(parts[0].split()) > 10:
            chunks.append(Chunk(
                chunk_index=chunk_idx,
                page_number=page_num,
                section_title=None,
                content=parts[0].strip(),
            ))
            chunk_idx += 1

        # Each question
        for i, match in enumerate(matches):
            # Content is the text after this match and before the next
            content_idx = i + 1
            if content_idx < len(parts):
                content = (match + parts[content_idx]).strip()
                if content:
                    chunks.append(Chunk(
                        chunk_index=chunk_idx,
                        page_number=page_num,
                        section_title=None,
                        content=content,
                    ))
                    chunk_idx += 1

    # If no question patterns found, treat each page as a chunk
    if not chunks:
        for page_num, text in pages_text:
            text = _normalize_whitespace(text).strip()
            if text:
                chunks.append(Chunk(
                    chunk_index=chunk_idx,
                    page_number=page_num,
                    section_title=None,
                    content=text,
                ))
                chunk_idx += 1

    return chunks


def _split_by_paragraphs(text: str, target_words: int, overlap_words: int) -> list[str]:
    """Split text on paragraph boundaries into pieces of ~target_words with overlap."""
    paragraphs = text.split("\n\n")
    pieces = []
    current: list[str] = []
    current_count = 0

    for para in paragraphs:
        para_words = len(para.split())

        if current_count + para_words > target_words and current:
            # Save current piece
            pieces.append("\n\n".join(current))

            # Start new piece with overlap from last paragraph
            overlap_text = current[-1] if current else ""
            if len(overlap_text.split()) > overlap_words:
                words = overlap_text.split()
                overlap_text = " ".join(words[-overlap_words:])
            current = [overlap_text] if overlap_text else []
            current_count = len(overlap_text.split())

        current.append(para)
        current_count += para_words

    if current:
        pieces.append("\n\n".join(current))

    return pieces


def _normalize_whitespace(text: str) -> str:
    """Normalize whitespace: collapse multiple spaces/tabs, keep newlines."""
    # Replace tabs with spaces
    text = text.replace("\t", " ")
    # Collapse multiple spaces into one
    text = re.sub(r' {2,}', ' ', text)
    # Collapse 3+ newlines into 2
    text = re.sub(r'\n{3,}', '\n\n', text)
    return text.strip()
