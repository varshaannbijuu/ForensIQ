
import mimetypes
import zipfile
from pathlib import Path

import filetype


# Extensions that represent the same underlying format
EXTENSION_ALIASES = {
    ".jpeg": ".jpg",
    ".htm": ".html",
}


def identify_file(file_path: str) -> dict:
    """
    Identify the actual file format using file signatures
    and structural checks.

    File extensions are not treated as proof of file type.
    Original evidence is never modified.
    """

    path = Path(file_path)

    if not path.is_file():
        raise FileNotFoundError(f"File not found: {file_path}")

    extension = path.suffix.lower()

    normalized_extension = EXTENSION_ALIASES.get(
        extension, extension
    )

    actual_extension = None
    actual_mime = None
    detection_method = None

    # 1. Detect common binary file signatures
    detected = filetype.guess(str(path))

    if detected:
        actual_extension = "." + detected.extension
        actual_mime = detected.mime
        detection_method = "file_signature"

    # 2. Detect Microsoft Office formats
    # DOCX, XLSX and PPTX are ZIP-based containers.
    if zipfile.is_zipfile(path):
        try:
            with zipfile.ZipFile(path, "r") as archive:
                names = set(archive.namelist())

                if "word/document.xml" in names:
                    actual_extension = ".docx"
                    actual_mime = (
                        "application/vnd.openxmlformats-officedocument."
                        "wordprocessingml.document"
                    )
                    detection_method = "zip_structure"

                elif "xl/workbook.xml" in names:
                    actual_extension = ".xlsx"
                    actual_mime = (
                        "application/vnd.openxmlformats-officedocument."
                        "spreadsheetml.sheet"
                    )
                    detection_method = "zip_structure"

                elif "ppt/presentation.xml" in names:
                    actual_extension = ".pptx"
                    actual_mime = (
                        "application/vnd.openxmlformats-officedocument."
                        "presentationml.presentation"
                    )
                    detection_method = "zip_structure"

                else:
                    actual_extension = ".zip"
                    actual_mime = "application/zip"
                    detection_method = "zip_signature"

        except (OSError, zipfile.BadZipFile):
            pass

    # 3. Detect text files using a basic byte check
    if actual_extension is None:
        with path.open("rb") as file:
            sample = file.read(8192)

        if sample and b"\x00" not in sample:
            try:
                sample.decode("utf-8")
                detection_method = "text_content"
                actual_mime = "text/plain"
                actual_extension = ".txt"
            except UnicodeDecodeError:
                pass

    # 4. Extension fallback when signature detection fails
    if actual_extension is None:
        actual_mime = mimetypes.guess_type(path.name)[0]
        detection_method = "extension_fallback"

    normalized_actual = (
        EXTENSION_ALIASES.get(
            actual_extension, actual_extension
        )
        if actual_extension else None
    )

    extension_mismatch = (
        normalized_actual is not None
        and normalized_extension != normalized_actual
    )

    return {
        "file_name": path.name,
        "extension": extension,
        "actual_extension": actual_extension,
        "mime_type": actual_mime or "application/octet-stream",
        "detection_method": detection_method,
        "extension_mismatch": extension_mismatch,
        "classification_confidence": (
            "signature_or_structure"
            if detection_method in (
                "file_signature",
                "zip_structure",
                "zip_signature",
            )
            else "tentative"
        ),
    }


if __name__ == "__main__":
    import sys
    import json

    if len(sys.argv) != 2:
        print("Usage: python file_classifier.py <file_path>")
        raise SystemExit(1)

    result = identify_file(sys.argv[1])
    print(json.dumps(result, indent=4))
