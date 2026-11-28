import io
import unittest
from office import export_file, extract_file
from docx import Document
from openpyxl import load_workbook
from pptx import Presentation


class OfficeFiles(unittest.TestCase):
    def test_word_headings_and_bullets(self):
        doc = Document(
            io.BytesIO(
                export_file("docx", "Revision", "# Memory\n- Retrieval\nA paragraph.")
            )
        )
        self.assertEqual(
            [p.text for p in doc.paragraphs],
            ["Revision", "Memory", "Retrieval", "A paragraph."],
        )
        self.assertEqual(doc.paragraphs[1].style.name, "Heading 1")
        self.assertEqual(doc.paragraphs[2].style.name, "List Bullet")

    def test_slides_preserve_sections_and_paginate(self):
        doc = Presentation(
            io.BytesIO(
                export_file(
                    "pptx",
                    "Revision",
                    "# Memory\n"
                    + "\n".join("Point " + str(i) for i in range(9))
                    + "\n# Law\nNew topic",
                )
            )
        )
        self.assertEqual(
            [s.shapes.title.text for s in doc.slides], ["Memory", "Memory", "Law"]
        )
        self.assertIn("Point 8", doc.slides[1].placeholders[1].text)
        self.assertIn("New topic", doc.slides[2].placeholders[1].text)

    def test_sheet_preserves_ids_types_and_formula_like_text(self):
        sheet = load_workbook(
            io.BytesIO(export_file("xlsx", "Marks", 'ID,Score,Note\n001,4.5,"=1+2"'))
        ).active
        self.assertEqual([c.value for c in sheet[2]], ["001", 4.5, "=1+2"])
        self.assertEqual(sheet["C2"].data_type, "s")
        with self.assertRaises(ValueError):
            export_file("xlsx", "Invalid", "x,y\nz")

    def test_import_export_roundtrip(self):
        for kind, body, expected in [
            ("docx", "# Heading\nParagraph.", "Heading\nParagraph."),
            ("pptx", "# Heading\nSlide text", "Slide 1\nHeading\nSlide text"),
            ("xlsx", "ID,Score\n001,3", "Sheet: Data\nID\tScore\n001\t3"),
        ]:
            with self.subTest(kind=kind):
                self.assertIn(
                    expected, extract_file(kind, export_file(kind, "Study", body))
                )
        with self.assertRaises(ValueError):
            extract_file("docx", b"unreadable")
        with self.assertRaises(ValueError):
            extract_file("pptx", export_file("docx", "Title", "wrong format"))
