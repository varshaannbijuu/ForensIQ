
import csv
import json
from pathlib import Path
from email import policy
from email.parser import BytesParser

import pymupdf
import pytesseract
from PIL import Image
from docx import Document
from bs4 import BeautifulSoup


# --------------------------------------------------
# TESSERACT OCR CONFIGURATION
# --------------------------------------------------

# Local Windows installation of Tesseract.
# No external API or cloud service is used.
pytesseract.pytesseract.tesseract_cmd = (
    r"C:\Program Files\Tesseract-OCR\tesseract.exe"
)


# --------------------------------------------------
# TEXT FILE EXTRACTION
# --------------------------------------------------

def extract_txt(path: Path) -> str:
    """Extract text from TXT files."""
    try:
        return path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return path.read_text(
            encoding="utf-8",
            errors="replace"
        )


# --------------------------------------------------
# PDF EXTRACTION WITH LOCAL OCR
# --------------------------------------------------

def extract_pdf(
    path: Path,
    password: str = None,
    ocr_enabled: bool = True,
    ocr_language: str = "eng+mal"
) -> str:
    """
    Extract text from PDF files.

    First attempts native PDF text extraction.
    If a page has no embedded text, local OCR
    is used as a fallback.

    Each page records its extraction source.
    """

    extracted_pages = []

    with pymupdf.open(str(path)) as pdf:

        # Handle password-protected PDFs.
        if pdf.needs_pass:
            if not password:
                raise PermissionError(
                    "PDF is password protected"
                )

            if not pdf.authenticate(password):
                raise PermissionError(
                    "Incorrect PDF password"
                )

        for page_number, page in enumerate(
            pdf,
            start=1
        ):

            # Attempt native text extraction first.
            native_text = page.get_text("text").strip()

            if native_text:
                extracted_pages.append(
                    f"[Page {page_number} | Source: native_text]\n"
                    f"{native_text}"
                )

            elif ocr_enabled:

                # Render the PDF page in memory.
                # The original PDF is not modified.
                pixmap = page.get_pixmap(
                    matrix=pymupdf.Matrix(2, 2),
                    alpha=False
                )

                image = Image.frombytes(
                    "RGB",
                    [pixmap.width, pixmap.height],
                    pixmap.samples
                )

                # Perform local OCR.
                ocr_text = pytesseract.image_to_string(
                    image,
                    lang=ocr_language,
                    config="--oem 1 --psm 3"
                ).strip()

                if ocr_text:
                    extracted_pages.append(
                        f"[Page {page_number} | Source: OCR | "
                        f"Language: {ocr_language}]\n"
                        f"{ocr_text}"
                    )
                else:
                    extracted_pages.append(
                        f"[Page {page_number} | Source: OCR | "
                        f"Result: No text detected]"
                    )

            else:
                extracted_pages.append(
                    f"[Page {page_number} | Source: No text detected]"
                )

    return "\n\n".join(extracted_pages)


# --------------------------------------------------
# DOCX EXTRACTION
# --------------------------------------------------

def extract_docx(path: Path) -> str:
    """Extract text from DOCX files."""
    document = Document(str(path))

    paragraphs = [
        paragraph.text
        for paragraph in document.paragraphs
    ]

    return "\n".join(paragraphs)


# --------------------------------------------------
# CSV EXTRACTION
# --------------------------------------------------

def extract_csv(path: Path) -> str:
    """Extract CSV content."""
    rows = []

    with path.open(
        "r",
        encoding="utf-8-sig",
        errors="replace",
        newline=""
    ) as file:

        reader = csv.reader(file)

        for row in reader:
            rows.append(" | ".join(row))

    return "\n".join(rows)


# --------------------------------------------------
# EMAIL EXTRACTION
# --------------------------------------------------

def extract_eml(path: Path) -> str:
    """Extract email headers and plain-text body."""

    with path.open("rb") as file:
        message = BytesParser(
            policy=policy.default
        ).parse(file)

    parts = [
        f"From: {message.get('From', '')}",
        f"To: {message.get('To', '')}",
        f"Subject: {message.get('Subject', '')}",
        f"Date: {message.get('Date', '')}",
        "",
    ]

    if message.is_multipart():

        for part in message.walk():

            if part.get_content_type() == "text/plain":

                try:
                    parts.append(part.get_content())
                except Exception:
                    continue

    else:

        if message.get_content_type() == "text/plain":
            parts.append(message.get_content())

    return "\n".join(parts)


# --------------------------------------------------
# HTML EXTRACTION
# --------------------------------------------------

def extract_html(path: Path) -> str:
    """Extract readable text from HTML."""

    html = path.read_text(
        encoding="utf-8",
        errors="replace"
    )

    soup = BeautifulSoup(
        html,
        "html.parser"
    )

    for element in soup(["script", "style"]):
        element.decompose()

    return soup.get_text(
        separator="\n",
        strip=True
    )


# --------------------------------------------------
# JSON EXTRACTION
# --------------------------------------------------

def extract_json(path: Path) -> str:
    """Extract readable JSON content."""

    with path.open(
        "r",
        encoding="utf-8-sig"
    ) as file:

        data = json.load(file)

    return json.dumps(
        data,
        ensure_ascii=False,
        indent=2
    )


# --------------------------------------------------
# FILE FORMAT TO PARSER MAPPING
# --------------------------------------------------

PARSERS = {
    ".txt": extract_txt,
    ".pdf": extract_pdf,
    ".docx": extract_docx,
    ".csv": extract_csv,
    ".eml": extract_eml,
    ".html": extract_html,
    ".htm": extract_html,
    ".json": extract_json,
}


# --------------------------------------------------
# MAIN CONTENT EXTRACTION FUNCTION
# --------------------------------------------------

def extract_content(
    file_path: str,
    password: str = None,
    ocr_enabled: bool = True,
    ocr_language: str = "eng+mal"
) -> dict:
    """
    Extract content from supported forensic files.

    Original evidence is not modified.

    Returns structured extraction results.
    """

    path = Path(file_path)

    if not path.is_file():
        return {
            "extraction_status": "failed",
            "content": None,
            "error": "File not found"
        }

    extension = path.suffix.lower()

    parser = PARSERS.get(extension)

    if parser is None:
        return {
            "file_name": path.name,
            "extraction_status": "unsupported",
            "content": None,
            "error": "Unsupported file format"
        }

    try:

        if extension == ".pdf":

            content = parser(
                path,
                password=password,
                ocr_enabled=ocr_enabled,
                ocr_language=ocr_language
            )

        else:
            content = parser(path)

        return {
            "file_name": path.name,
            "extraction_status": "success",
            "content": content,
            "character_count": len(content),
            "ocr_enabled": ocr_enabled if extension == ".pdf" else False,
            "error": None
        }

    except PermissionError as error:

        return {
            "file_name": path.name,
            "extraction_status": "encrypted_or_access_denied",
            "content": None,
            "error": str(error)
        }

    except Exception as error:

        return {
            "file_name": path.name,
            "extraction_status": "failed",
            "content": None,
            "error": str(error)
        }


# --------------------------------------------------
# COMMAND LINE EXECUTION
# --------------------------------------------------

if __name__ == "__main__":

    import sys

    if len(sys.argv) != 2:

        print(
            "Usage: python file_parser.py <file_path>"
        )

        raise SystemExit(1)

    result = extract_content(sys.argv[1])

    print("\nFILE EXTRACTION RESULT")
    print("----------------------")

    print("File:", result.get("file_name"))
    print("Status:", result["extraction_status"])
    print("Characters:", result.get("character_count"))
    print("OCR Enabled:", result.get("ocr_enabled"))
    print("Error:", result.get("error"))

    print("\nExtracted content:\n")

    print(result.get("content"))
