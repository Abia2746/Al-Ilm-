"""Extract selectable text or explicitly OCR an authorised PDF page range."""

from pathlib import Path
import re
import subprocess
import tempfile


def extract_pdf(data, start=1, scan=False):
    if not data.startswith(b"%PDF-"):
        raise ValueError("Select a PDF file.")
    if not isinstance(start, int) or start < 1:
        raise ValueError("Enter a valid first page.")
    with tempfile.TemporaryDirectory() as tmp:
        pdf = Path(tmp) / "input.pdf"
        pdf.write_bytes(data)
        info = subprocess.run(
            ["pdfinfo", str(pdf)], capture_output=True, timeout=10, check=True
        ).stdout
        match = re.search(rb"^Pages:\s*(\d+)", info, re.M)
        if not match:
            raise ValueError("Cannot determine PDF length.")
        pages = int(match[1])
        end = min(pages, start + (5 if scan else 100) - 1)
        if start > end:
            raise ValueError("First page exceeds the PDF length.")
        if scan:
            from media import ocr

            blocks = []
            for page in range(start, end + 1):
                prefix = Path(tmp) / "scan"
                subprocess.run(
                    [
                        "pdftoppm",
                        "-f",
                        str(page),
                        "-l",
                        str(page),
                        "-scale-to",
                        "1600",
                        "-singlefile",
                        "-png",
                        str(pdf),
                        str(prefix),
                    ],
                    check=True,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=20,
                )
                try:
                    blocks.append(ocr(prefix.with_suffix(".png").read_bytes()))
                except ValueError as exc:
                    if str(exc) != "No legible English text was detected.":
                        raise
                    blocks.append("")
            text = "\f".join(blocks)
        else:
            out = Path(tmp) / "extracted.txt"
            subprocess.run(
                [
                    "pdftotext",
                    "-f",
                    str(start),
                    "-l",
                    str(end),
                    "-layout",
                    str(pdf),
                    str(out),
                ],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=20,
            )
            if out.stat().st_size > 2000000:
                raise ValueError(
                    "Text exceeds 2 MB. Split the document into smaller files."
                )
            text = out.read_text()
        if not text.strip():
            raise ValueError(
                "No text found. Select OCR or paste an authorised transcript."
            )
        return {"text": text, "first": start, "last": end, "pages": pages, "ocr": scan}
