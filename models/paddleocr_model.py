import logging
import os
from threading import Lock

import cv2
import numpy as np

from config import OCR_LANG

logger = logging.getLogger(__name__)

# Allow duplicate OpenMP runtime when PaddleOCR pulls in multiple MKL/OpenMP libs.
os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")

_ocr = None
_load_lock = Lock()
_last_load_error = None


def load_paddleocr():
    global _ocr, _last_load_error
    if _ocr is not None:
        return _ocr

    with _load_lock:
        if _ocr is not None:
            return _ocr

        try:
            from paddleocr import PaddleOCR
        except Exception as e:
            _last_load_error = str(e)
            logger.error(f"Failed to import PaddleOCR: {e}", exc_info=True)
            _ocr = None
            return _ocr

        try:
            _ocr = PaddleOCR(
                lang=OCR_LANG, 
                use_angle_cls=True, 
                show_log=False,
                det_limit_side_len=2048,
                det_limit_type='max'
            )
            logger.info("PaddleOCR loaded successfully.")
        except Exception as e:
            _last_load_error = str(e)
            logger.error(f"Failed to load PaddleOCR: {e}", exc_info=True)
            _ocr = None

    return _ocr


def _ensure_bgr(image: np.ndarray) -> np.ndarray:
    if image.ndim == 2:
        return cv2.cvtColor(image, cv2.COLOR_GRAY2BGR)
    if image.shape[2] == 4:
        return cv2.cvtColor(image, cv2.COLOR_BGRA2BGR)
    return image


def _looks_like_line(item) -> bool:
    if not isinstance(item, (list, tuple)) or len(item) != 2:
        return False
    text_part = item[1]
    return (
        isinstance(text_part, (list, tuple))
        and len(text_part) == 2
        and isinstance(text_part[0], str)
    )


def _normalize_lines(result):
    if not result:
        return []
    if isinstance(result, list) and len(result) == 1 and not _looks_like_line(result[0]):
        return result[0]
    return result


def run_paddleocr(image: np.ndarray) -> tuple[str, float]:
    """
    Runs PaddleOCR on a preprocessed image region.
    Returns (predicted_text, confidence_score).
    """
    ocr = load_paddleocr()
    if ocr is None:
        logger.error("PaddleOCR model is not available.")
        return "[OCR Model Unavailable]", 0.0

    img = _ensure_bgr(image)

    try:
        result = ocr.ocr(img, cls=True)
        lines = _normalize_lines(result)
        if not lines:
            return "", 0.0

        def sort_key(line):
            box = line[0]
            xs = [pt[0] for pt in box]
            ys = [pt[1] for pt in box]
            return (min(ys), min(xs))

        lines_sorted = sorted(lines, key=sort_key)
        texts = [line[1][0].strip() for line in lines_sorted if line[1][0].strip()]
        confs = [line[1][1] for line in lines_sorted if line[1][0].strip()]

        predicted_text = "\n".join(texts)
        confidence = float(sum(confs) / len(confs)) if confs else 0.0
    except Exception as e:
        logger.error(f"PaddleOCR inference failed: {e}", exc_info=True)
        predicted_text = "[OCR Error]"
        confidence = 0.0

    return predicted_text, round(confidence * 100, 2)
