"""Extract selectable text or explicitly OCR an authorised PDF page range."""

from pathlib import Path
import re
import subprocess
import tempfile


def extract_pdf(data, start=1, scan=False, blue_key=False):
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
        selected = (
            {"blueChoices": blue_choices(pdf, start, end, tmp)}
            if blue_key and not scan
            else {}
        )
        return {
            **selected,
            "text": text,
            "first": start,
            "last": end,
            "pages": pages,
            "ocr": scan,
        }


def blue_choices(pdf, first, last, directory):
    """Read explicitly blue option labels in a single-column solution PDF."""
    from xml.etree import ElementTree

    xml = Path(directory) / "options.xml"
    subprocess.run(
        [
            "pdftohtml",
            "-xml",
            "-i",
            "-q",
            "-f",
            str(first),
            "-l",
            str(last),
            str(pdf),
            str(xml),
        ],
        check=True,
        timeout=25,
        capture_output=True,
    )
    if xml.stat().st_size > 12_000_000:
        raise ValueError("Split the solution PDF into shorter sections.")
    fonts, choices = {}, []
    current = None
    for page in ElementTree.parse(xml).getroot().findall("page"):
        for font in page.findall("fontspec"):
            fonts[font.get("id")] = font.get("color", "").lower()
        for item in sorted(
            page.findall("text"), key=lambda t: (int(t.get("top")), int(t.get("left")))
        ):
            label = "".join(item.itertext()).strip()
            num = re.match(r"^(\d{1,3})\.(?:\s|$)", label)
            if num:
                current = {
                    "id": num[1],
                    "page": int(page.get("number")) - first + 1,
                    "labels": [],
                }
                choices.append(current)
            option = re.match(r"^([A-E])[.)](?:\s|$)", label)
            if current is not None and option:
                current["labels"].append(
                    (option[1], fonts.get(item.get("font")) == "#0000ff")
                )
    results = []
    for entry in choices:
        labels = entry["labels"]
        letters = [letter for letter, _ in labels]
        marked = [letter for letter, blue in labels if blue]
        if len(letters) >= 3 and len(set(letters)) == len(letters) and len(marked) == 1:
            results.append(
                {"id": entry["id"], "page": entry["page"], "option": marked[0]}
            )
    return results
