
from pathlib import Path

import pytesseract
from PIL import Image, ImageOps


# Local Tesseract installation
pytesseract.pytesseract.tesseract_cmd = (
    r"C:\Program Files\Tesseract-OCR\tesseract.exe"
)


def perform_ocr(
    image_path: str,
    language: str = "eng"
) -> dict:
    """
    Perform offline OCR on an image.

    Supported languages:
        eng      - English
        mal      - Malayalam
        eng+mal  - English and Malayalam
    """

    path = Path(image_path)

    if not path.is_file():
        return {
            "ocr_status": "failed",
            "text": None,
            "error": "Image file not found"
        }

    try:
        with Image.open(path) as image:
            # Convert to grayscale for better text recognition
            processed_image = ImageOps.grayscale(image)

            # Perform OCR locally
            text = pytesseract.image_to_string(
                processed_image,
                lang=language
            )

            # Obtain word-level confidence information
            ocr_data = pytesseract.image_to_data(
                processed_image,
                lang=language,
                output_type=pytesseract.Output.DICT
            )

            confidences = [
                float(value)
                for value in ocr_data["conf"]
                if value != "-1" and float(value) >= 0
            ]

            average_confidence = (
                round(
                    sum(confidences) / len(confidences), 2
                )
                if confidences else None
            )

        return {
            "ocr_status": "success",
            "language": language,
            "text": text,
            "character_count": len(text),
            "average_confidence": average_confidence,
            "error": None
        }

    except Exception as error:
        return {
            "ocr_status": "failed",
            "text": None,
            "error": str(error)
        }


if __name__ == "__main__":
    import sys

    if len(sys.argv) < 2:
        print(
            "Usage: python ocr_engine.py <image_path> [language]"
        )
        raise SystemExit(1)

    image_file = sys.argv[1]
    selected_language = (
        sys.argv[2] if len(sys.argv) > 2 else "eng"
    )

    result = perform_ocr(
        image_file,
        selected_language
    )

    print("\nOFFLINE OCR RESULT")
    print("------------------")
    print("Status:", result["ocr_status"])
    print("Language:", result.get("language"))
    print("Characters:", result.get("character_count"))
    print("Confidence:", result.get("average_confidence"))
    print("\nExtracted text:\n")
    print(result.get("text"))
    print("Error:", result.get("error"))
