"""Core DOCX parsing and WordPress CSV row generation."""

from __future__ import annotations

from dataclasses import dataclass
from html import escape
from io import BytesIO
from typing import BinaryIO, Iterable
from zipfile import BadZipFile

from docx import Document
from docx.document import Document as DocumentObject
from docx.oxml.table import CT_Tbl
from docx.oxml.text.paragraph import CT_P
from docx.opc.exceptions import PackageNotFoundError
from docx.table import Table
from docx.text.paragraph import Paragraph

from utils import (
    clean_whitespace,
    create_slug,
    heading_html,
    html_text,
    is_faq_answer_label,
    is_faq_question_label,
    is_faq_section_title,
    is_question,
    parse_metadata_line,
    parse_metadata_block,
    paragraph_html,
    strip_faq_label,
    truncate_words,
)


class ConversionError(Exception):
    """Friendly conversion error shown in the Streamlit UI."""


@dataclass(frozen=True)
class ConvertedPost:
    """A single WordPress import row."""

    post_title: str
    post_name: str
    post_status: str
    post_type: str
    post_category: str
    meta_title: str
    meta_description: str
    post_content: str

    def to_csv_row(self) -> dict[str, str]:
        """Return the post in the required CSV column order."""
        return {
            "post_title": self.post_title,
            "post_name": self.post_name,
            "post_status": self.post_status,
            "post_type": self.post_type,
            "post_category": self.post_category,
            "meta_title": self.meta_title,
            "meta_description": self.meta_description,
            "post_content": self.post_content,
        }


def _paragraph_text(paragraph) -> str:
    return clean_whitespace(paragraph.text)


def _iter_block_items(document: DocumentObject) -> Iterable[Paragraph | Table]:
    """Yield top-level paragraphs and tables in the same order as the DOCX body."""
    for child in document.element.body.iterchildren():
        if isinstance(child, CT_P):
            yield Paragraph(child, document)
        elif isinstance(child, CT_Tbl):
            yield Table(child, document)


def _is_bold_paragraph(paragraph) -> bool:
    """Detect paragraphs where all meaningful text is bold, or style is heading-like."""
    text = _paragraph_text(paragraph)
    if not text:
        return False

    style_name = (paragraph.style.name if paragraph.style else "").lower()
    if style_name.startswith("heading"):
        return True

    meaningful_runs = [run for run in paragraph.runs if clean_whitespace(run.text)]
    return bool(meaningful_runs) and all(bool(run.bold) for run in meaningful_runs)


def _heading_level(paragraph) -> int | None:
    """Map Word heading styles to supported post-content headings."""
    style_name = (paragraph.style.name if paragraph.style else "").lower()
    if style_name.startswith("heading"):
        digits = "".join(char for char in style_name if char.isdigit())
        if digits == "3":
            return 3
        return 2
    if _is_bold_paragraph(paragraph):
        return 2
    return None


def _load_document(file_obj: BinaryIO | BytesIO) -> Document:
    try:
        if hasattr(file_obj, "seek"):
            file_obj.seek(0)
        return Document(file_obj)
    except (PackageNotFoundError, BadZipFile, ValueError, KeyError) as exc:
        raise ConversionError("This DOCX file appears to be corrupted or unsupported.") from exc
    except Exception as exc:
        raise ConversionError("Unable to read this DOCX file. Please check the file and try again.") from exc


def _extract_blocks(document: DocumentObject) -> list[Paragraph | Table]:
    return list(_iter_block_items(document))


def _find_title_index(blocks: list[Paragraph | Table]) -> int | None:
    for index, block in enumerate(blocks):
        if isinstance(block, Paragraph) and _paragraph_text(block):
            return index
    return None


def _table_to_html(table: Table) -> str:
    rows_html: list[str] = []

    for row in table.rows:
        cells_html: list[str] = []
        for cell in row.cells:
            cell_lines = [
                clean_whitespace(paragraph.text)
                for paragraph in cell.paragraphs
                if clean_whitespace(paragraph.text)
            ]
            cell_content = "<br>".join(escape(line) for line in cell_lines)
            cells_html.append(f"<td>{cell_content}</td>")

        if any(cell != "<td></td>" for cell in cells_html):
            rows_html.append(f"<tr>{''.join(cells_html)}</tr>")

    if not rows_html:
        return ""

    return f"<table>\n<tbody>\n{chr(10).join(rows_html)}\n</tbody>\n</table>"


def _extract_metadata_blocks(
    blocks: Iterable[Paragraph | Table],
) -> tuple[list[Paragraph | Table], str | None, str | None]:
    """Remove explicit metadata lines from content and return their values."""
    content_blocks: list[Paragraph | Table] = []
    meta_title: str | None = None
    meta_description: str | None = None
    pending_field: str | None = None

    for block in blocks:
        if not isinstance(block, Paragraph):
            pending_field = None
            content_blocks.append(block)
            continue

        text = _paragraph_text(block)
        metadata = parse_metadata_line(text)
        if metadata:
            field, value = metadata
            if value:
                if field == "meta_title":
                    meta_title = value
                else:
                    meta_description = value
                pending_field = None
            else:
                pending_field = field
            continue

        if pending_field and text:
            if pending_field == "meta_title":
                meta_title = text
            else:
                meta_description = text
            pending_field = None
            continue

        if text:
            pending_field = None
        content_blocks.append(block)

    return content_blocks, meta_title, meta_description


def _content_to_html(blocks: Iterable[Paragraph | Table]) -> str:
    html_parts: list[str] = []
    for block in blocks:
        if isinstance(block, Table):
            table_html = _table_to_html(block)
            if table_html:
                html_parts.append(table_html)
            continue

        text = _paragraph_text(block)
        if not text:
            continue

        heading_level = _heading_level(block)
        if is_faq_section_title(text):
            html_parts.append(heading_html(text, 2))
        elif is_faq_question_label(text):
            html_parts.append(heading_html(strip_faq_label(text), 3))
        elif is_faq_answer_label(text):
            html_parts.append(paragraph_html(strip_faq_label(text)))
        elif is_question(text):
            html_parts.append(heading_html(text, 3))
        elif heading_level:
            html_parts.append(heading_html(text, heading_level))
        else:
            html_parts.append(paragraph_html(text))

    return "\n".join(html_parts)


def _first_meaningful_paragraph(blocks: Iterable[Paragraph | Table], title: str) -> str:
    for block in blocks:
        if not isinstance(block, Paragraph):
            continue
        text = _paragraph_text(block)
        if (
            text
            and text != title
            and not _heading_level(block)
            and not is_faq_section_title(text)
            and not is_question(text)
            and not is_faq_answer_label(text)
        ):
            return text
        if text and is_faq_answer_label(text):
            return strip_faq_label(text)
    return ""


def convert_docx_to_post(file_obj: BinaryIO | BytesIO, category: str) -> ConvertedPost:
    """Convert a DOCX file into one WP All Import-compatible post row."""
    document = _load_document(file_obj)
    blocks = _extract_blocks(document)

    front_matter: dict[str, str] = {}
    while blocks and isinstance(blocks[0], Paragraph):
        text = blocks[0].text
        parsed = parse_metadata_block(text)
        if not parsed:
            break
        front_matter.update(parsed)
        blocks.pop(0)

    title_index = _find_title_index(blocks)

    if title_index is None:
        raise ConversionError("This DOCX file is empty.")

    title = _paragraph_text(blocks[title_index])
    if not title:
        raise ConversionError("Missing title. The first non-empty line must be the blog title.")

    page_url = front_matter.get("page_url", "").strip().strip("/")
    slug = create_slug(page_url or title)
    if not slug:
        raise ConversionError("The title could not be converted into a valid slug.")

    body_blocks, explicit_meta_title, explicit_meta_description = _extract_metadata_blocks(
        blocks[title_index + 1 :]
    )
    post_content = _content_to_html(body_blocks)
    if not post_content:
        raise ConversionError("Missing body content. Add at least one paragraph after the title.")

    first_paragraph = _first_meaningful_paragraph(body_blocks, title) or html_text(post_content)
    return ConvertedPost(
        post_title=title,
        post_name=slug,
        post_status="publish",
        post_type="post",
        post_category=clean_whitespace(category),
        meta_title=truncate_words(explicit_meta_title or front_matter.get("meta_title") or title, 60),
        meta_description=truncate_words(
            explicit_meta_description or front_matter.get("meta_description") or first_paragraph,
            155,
        ),
        post_content=post_content,
    )


def convert_many(files: Iterable[BinaryIO | BytesIO], category: str) -> tuple[list[ConvertedPost], list[str]]:
    """Convert many uploaded files, returning successful posts and friendly errors."""
    posts: list[ConvertedPost] = []
    errors: list[str] = []

    for file_obj in files:
        filename = getattr(file_obj, "name", "Uploaded file")
        if not filename.lower().endswith(".docx"):
            errors.append(f"{filename}: unsupported file type. Please upload a .docx file.")
            continue

        try:
            posts.append(convert_docx_to_post(file_obj, category))
        except ConversionError as exc:
            errors.append(f"{filename}: {exc}")

    return posts, errors
