"""Generate editable office files on the personal host."""

import csv
import io
import re
from textwrap import wrap

MIMES = {
    "pdf": "application/pdf",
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
        if kind == "pdf":
            return export_pdf(title, body)
        if kind == "docx":
            from docx import Document

            from docx.shared import Inches, Pt, RGBColor
            from docx.oxml import OxmlElement
            from docx.oxml.ns import qn

            out = Document()
            section = out.sections[0]
            section.top_margin = section.bottom_margin = Inches(.8)
            section.left_margin = section.right_margin = Inches(.85)
            normal = out.styles["Normal"]
            normal.font.name = "Calibri"
            normal.font.size = Pt(11)
            normal.paragraph_format.space_after = Pt(7)
            for name, size in [("Title", 28), ("Heading 1", 18), ("Heading 2", 14), ("Heading 3", 12)]:
                style = out.styles[name]
                style.font.size = Pt(size)
                style.font.color.rgb = RGBColor.from_string("203D47")
            footer = section.footer.paragraphs[0]
            footer.text = "Al-Ilm  |  "
            field = OxmlElement("w:fldSimple")
            field.set(qn("w:instr"), "PAGE")
            footer._p.append(field)
            out.core_properties.title = title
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
            from openpyxl.styles import Font, PatternFill, Alignment
            from openpyxl.utils import get_column_letter
            if width is None:
                raise ValueError("Supply a non-empty CSV table.")
            for cell in sheet[1]:
                cell.font = Font(bold=True, color="FFFFFF")
                cell.fill = PatternFill("solid", fgColor="203D47")
                cell.alignment = Alignment(vertical="center", wrap_text=True)
            sheet.row_dimensions[1].height = 30
            for col in range(1, width + 1):
                sample = [str(sheet.cell(row, col).value or "") for row in range(1, min(sheet.max_row, 100) + 1)]
                sheet.column_dimensions[get_column_letter(col)].width = min(48, max(12, max(map(len, sample)) + 3))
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


def extract_file(kind, data, structured=False):
    """Extract editable text and cells locally. Bound both archive and output size."""
    from zipfile import ZipFile, BadZipFile
    from lxml.etree import XMLSyntaxError

    if kind not in ("docx", "pptx", "xlsx"):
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
        tables = []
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
                    sheet_rows = []
                    formulas = 0
                    for row in sheet.iter_rows():
                        values = []
                        for cell in row:
                            value = cell.value
                            if cell.data_type == "f":
                                formulas += 1
                                values.append(None)
                            elif value is None:
                                values.append(None)
                            elif isinstance(value, (int, float)) and not isinstance(value, bool):
                                values.append(value)
                            else:
                                values.append(str(value))
                        add("\t".join(str(cell.value) if cell.value is not None else "" for cell in row))
                        if structured:
                            sheet_rows.append(values)
                    if structured:
                        tables.append({"name": sheet.title, "rows": sheet_rows, "formulas": formulas})
            finally:
                book.close()
        text = "\n".join(lines).strip()
        if not text:
            raise ValueError("No extractable text in the Office file.")
        return {"text": text, "tables": tables} if structured and kind == "xlsx" else text
    except ImportError as exc:
        raise ValueError(
            "Install the optional Office packages on the personal host."
        ) from exc
    except (BadZipFile, KeyError, XMLSyntaxError, IndexError) as exc:
        raise ValueError(
            "The selected file is not a readable Office document of that type."
        ) from exc


def export_pdf(title, body):
    """Produce a paginated text report without evaluating HTML or remote resources."""
    from pathlib import Path
    from xml.sax.saxutils import escape
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont

    regular = Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")
    bold = regular.with_name("DejaVuSans-Bold.ttf")
    font, heavy = "Helvetica", "Helvetica-Bold"
    if regular.is_file() and bold.is_file():
        pdfmetrics.registerFont(TTFont("AlIlmText", str(regular)))
        pdfmetrics.registerFont(TTFont("AlIlmBold", str(bold)))
        font, heavy = "AlIlmText", "AlIlmBold"
    import unicodedata
    if any(unicodedata.bidirectional(c) in ("R", "AL", "AN") for c in title + body):
        raise ValueError("This PDF exporter does not support right-to-left layout. Export an editable Word document instead.")
    palette = colors.HexColor("#203D47")
    styles = {
        "title": ParagraphStyle("Title", fontName=heavy, fontSize=25, leading=31, textColor=palette, spaceAfter=20),
        "heading": ParagraphStyle("Heading", fontName=heavy, fontSize=15, leading=20, textColor=palette, spaceBefore=12, spaceAfter=6, keepWithNext=True),
        "body": ParagraphStyle("Body", fontName=font, fontSize=10.5, leading=15, spaceAfter=6, splitLongWords=True),
    }
    stream = io.BytesIO()
    doc = SimpleDocTemplate(stream, pagesize=A4, leftMargin=55, rightMargin=55, topMargin=52, bottomMargin=52, title=title, author="Al-Ilm")
    story = [Paragraph(escape(title), styles["title"])]
    for line in body.splitlines():
        heading = re.match(r"^#{1,3} (.+)", line)
        if heading:
            story.append(Paragraph(escape(heading[1]), styles["heading"]))
        elif line.strip():
            story.append(Paragraph(escape(line), styles["body"]))
        else:
            story.append(Spacer(1, 4))

    def footer(canvas, document):
        canvas.saveState()
        canvas.setStrokeColor(colors.HexColor("#D4DDE0"))
        canvas.line(55, 39, A4[0] - 55, 39)
        canvas.setFont(font, 8)
        canvas.setFillColor(palette)
        canvas.drawString(55, 26, "Al-Ilm")
        canvas.drawRightString(A4[0] - 55, 26, str(document.page))
        canvas.restoreState()

    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    return stream.getvalue()
