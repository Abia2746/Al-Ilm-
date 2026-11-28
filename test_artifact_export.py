import io
import unittest
from office import export_file
from docx import Document
from pptx import Presentation
from openpyxl import load_workbook

class ArtifactExportTests(unittest.TestCase):
    def test_pdf_signature(self):
        result = export_file("pdf", "Revision report", "## Key findings\nA & B < C.\n\nNext steps.")
        self.assertTrue(result.startswith(b"%PDF-"))
        self.assertIn(b"%%EOF", result[-100:])

    def test_word_has_editable_text_and_heading(self):
        doc = Document(io.BytesIO(export_file("docx", "Revision", "## Topic\nExplanation")))
        self.assertEqual(doc.paragraphs[0].text, "Revision")
        self.assertTrue(any(p.text == "Topic" and p.style.name == "Heading 2" for p in doc.paragraphs))
        self.assertTrue(any(p.text == "Explanation" for p in doc.paragraphs))

    def test_excel_preserves_data_and_literal_formula_like_text(self):
        book = load_workbook(io.BytesIO(export_file("xlsx", "Data", 'Topic,Marks\n"Attachment",16\n"=1+1",8')))
        self.assertEqual(book.active["B2"].value, 16)
        self.assertEqual(book.active["A3"].data_type, "s")
        self.assertEqual(book.active["A3"].value, "=1+1")
        self.assertEqual(book.active.freeze_panes, "A2")

    def test_powerpoint_contains_slides(self):
        deck = Presentation(io.BytesIO(export_file("pptx", "Revision", "# Topic\nFirst point\n# Review\nSecond point")))
        self.assertEqual(len(deck.slides), 2)
        self.assertEqual(deck.slides[0].shapes.title.text, "Topic")

    def test_pdf_rtl_not_silently_rendered_in_wrong_order(self):
        with self.assertRaisesRegex(ValueError, "right-to-left"):
            export_file("pdf", "Arabic", "السلام عليكم")

if __name__ == "__main__":
    unittest.main()
