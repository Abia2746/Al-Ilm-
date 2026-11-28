"""Generate editable office files on the personal host."""

import csv
import io
import re
from textwrap import wrap

MIMES = {
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
}


def export_file(kind, title, body):
    if (
        kind not in MIMES
        or not isinstance(title, str)
        or not 1 <= len(title.strip()) <= 200
    ):
        raise ValueError("Choose a format and a title of up to 200 characters.")
    if not isinstance(body, str) or not body.strip() or len(body) > 100000:
        raise ValueError("Enter up to 100,000 characters to export.")
    if re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", body + title):
        raise ValueError("The document contains unsupported control characters.")
    try:
        if kind == "docx":
            from docx import Document

            out = Document()
            out.add_heading(title, 0)
            for line in body.splitlines():
                heading = re.match(r"^(#{1,3}) (.+)", line)
                if heading:
                    out.add_heading(heading[2], len(heading[1]))
                elif line.startswith(("- ", "* ")):
                    out.add_paragraph(line[2:], style="List Bullet")
                else:
                    out.add_paragraph(line)
        elif kind == "pptx":
            from pptx import Presentation
            from pptx.util import Pt

            out = Presentation()
            heading = title
            paragraphs = []

            def flush():
                for offset in range(0, len(paragraphs), 7):
                    slide = out.slides.add_slide(out.slide_layouts[1])
                    slide.shapes.title.text = heading
                    frame = slide.placeholders[1].text_frame
                    for i, line in enumerate(paragraphs[offset : offset + 7]):
                        paragraph = (
                            frame.paragraphs[0] if i == 0 else frame.add_paragraph()
                        )
                        paragraph.text = line
                        paragraph.font.size = Pt(20)

            for line in body.splitlines():
                if line.startswith("#"):
                    if paragraphs:
                        flush()
                    elif heading != title:
                        paragraphs.append(heading)
                        flush()
                    heading = line.lstrip("# ").strip() or title
                    paragraphs = []
                elif line.strip():
                    paragraphs.extend(wrap(line, 66))
            if not paragraphs:
                paragraphs.append(heading)
            flush()
        else:
            from openpyxl import Workbook

            out = Workbook()
            sheet = out.active
            sheet.title = "Data"
            rows = csv.reader(io.StringIO(body, newline=""), strict=True)
            width = None
            for n, row in enumerate(rows, 1):
                if width is None:
                    width = len(row)
                if len(row) != width or not 1 <= width <= 100 or n > 10000:
                    raise ValueError(
                        "Use equal-width CSV rows, up to 100 columns and 10,000 rows."
                    )
                for col, value in enumerate(row, 1):
                    if len(value) > 32767:
                        raise ValueError(
                            "A spreadsheet cell exceeds 32,767 characters."
                        )
                    cell = sheet.cell(n, col)
                    if (
                        n > 1
                        and re.fullmatch(r"-?(?:0|[1-9]\d{0,13})(?:\.\d{1,12})?", value)
                        and len(value.replace("-", "").replace(".", "")) <= 15
                    ):
                        cell.value = float(value) if "." in value else int(value)
                    else:
                        cell.value = value
                        cell.data_type = "s"
            sheet.freeze_panes = "A2"
            sheet.auto_filter.ref = sheet.dimensions
            out.properties.title = title
    except ImportError as exc:
        raise ValueError(
            "Install the optional office packages on your personal host."
        ) from exc
    except csv.Error as exc:
        raise ValueError("Invalid CSV quoting.") from exc
    stream = io.BytesIO()
    out.save(stream)
    return stream.getvalue()


def extract_file(kind, data):
    """Extract editable text and cells locally. Bound both archive and output size."""
    from zipfile import ZipFile, BadZipFile
    from lxml.etree import XMLSyntaxError

    if kind not in MIMES:
        raise ValueError("Unsupported Office file.")
    source = io.BytesIO(data)
    try:
        with ZipFile(source) as archive:
            required_part = {
                "docx": "word/document.xml",
                "pptx": "ppt/presentation.xml",
                "xlsx": "xl/workbook.xml",
            }[kind]
            if (
                required_part not in archive.namelist()
                or "[Content_Types].xml" not in archive.namelist()
            ):
                raise ValueError("File contents do not match the chosen Office format.")
            parts = archive.infolist()
            if (
                len(parts) > 2000
                or sum(part.file_size for part in parts) > 32_000_000
                or any(part.flag_bits & 1 for part in parts)
            ):
                raise ValueError("Use an unencrypted Office file under 32 MB expanded.")
        source.seek(0)
        lines = []
        chars = 0

        def add(value):
            nonlocal chars
            chars += len(value) + 1
            if chars > 180000:
                raise ValueError(
                    "Choose a smaller document or paste a selected excerpt."
                )
            lines.append(value)

        if kind == "docx":
            from docx import Document
            from docx.table import Table

            for part in Document(source).iter_inner_content():
                if isinstance(part, Table):
                    for row in part.rows:
                        add("\t".join(c.text for c in row.cells))
                else:
                    add(part.text)
        elif kind == "pptx":
            from pptx import Presentation

            for i, slide in enumerate(Presentation(source).slides, 1):
                add("Slide " + str(i))
                for shape in slide.shapes:
                    if shape.has_text_frame:
                        add(shape.text)
                    elif shape.has_table:
                        for row in shape.table.rows:
                            add("\t".join(c.text for c in row.cells))
        else:
            from openpyxl import load_workbook

            book = load_workbook(
                source, read_only=True, data_only=False, keep_links=False
            )
            try:
                for sheet in book.worksheets:
                    if sheet.sheet_state != "visible":
                        continue
                    add("Sheet: " + sheet.title)
                    if (
                        (sheet.max_row or 0) > 10000
                        or (sheet.max_column or 0) > 100
                        or not sheet.max_column
                    ):
                        raise ValueError(
                            "Choose a worksheet up to 100 columns and 10,000 rows with a declared range."
                        )
                    for row in sheet.iter_rows(values_only=True):
                        add(
                            "\t".join(
                                str(cell) if cell is not None else "" for cell in row
                            )
                        )
            finally:
                book.close()
        text = "\n".join(lines).strip()
        if not text:
            raise ValueError("No extractable text in the Office file.")
        return text
    except ImportError as exc:
        raise ValueError(
            "Install the optional Office packages on the personal host."
        ) from exc
    except (BadZipFile, KeyError, XMLSyntaxError, IndexError) as exc:
        raise ValueError(
            "The selected file is not a readable Office document of that type."
        ) from exc
