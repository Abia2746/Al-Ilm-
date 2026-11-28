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
