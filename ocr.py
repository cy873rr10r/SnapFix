"""
Image -> extracted text. Tries EasyOCR first (better accuracy on photos),
falls back to pytesseract if EasyOCR isn't available/fails.
"""

import io
import re

import numpy as np
from PIL import Image

_easyocr_reader = None


def _get_easyocr_reader():
    global _easyocr_reader
    if _easyocr_reader is None:
        import easyocr
        _easyocr_reader = easyocr.Reader(["en"], gpu=False)
    return _easyocr_reader


def _run_easyocr(image: Image.Image) -> str:
    reader = _get_easyocr_reader()
    result = reader.readtext(np.array(image), detail=0)
    return " ".join(result)


def _run_pytesseract(image: Image.Image) -> str:
    import pytesseract
    return pytesseract.image_to_string(image)


def extract_text(image_bytes: bytes) -> str:
    """Returns raw OCR'd text from an uploaded image (bytes)."""
    image = Image.open(io.BytesIO(image_bytes)).convert("RGB")

    try:
        text = _run_easyocr(image)
        if text.strip():
            return text.strip()
    except Exception:
        pass

    try:
        return _run_pytesseract(image).strip()
    except Exception:
        return ""


CODE_PATTERN = re.compile(r"\b[A-Z]{1,4}-?\d{2,4}\b")


def extract_candidate_codes(text: str):
    """Pulls out substrings that look like product/error codes (e.g. PX-200,
    E-04) to surface in the UI. Matching itself is done via fuzzy comparison
    against known codes in contentstack_client.find_match, so this is just
    for display/debugging."""
    return CODE_PATTERN.findall(text.upper())
