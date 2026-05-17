import cv2
import numpy as np


def extract_text_regions(binary_image: np.ndarray) -> list[np.ndarray]:
    """
    Finds and returns cropped regions likely to contain inscriptions.
    Returns a list of cropped region arrays sorted top-to-bottom.
    """
    contours, _ = cv2.findContours(
        binary_image, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
    )

    regions = []
    h, w = binary_image.shape
    min_area = 0.001 * h * w  # ignore tiny noise blobs

    for cnt in contours:
        area = cv2.contourArea(cnt)
        if area < min_area:
            continue
        x, y, rw, rh = cv2.boundingRect(cnt)
        crop = binary_image[y:y + rh, x:x + rw]
        regions.append((y, crop))  # sort by vertical position

    # Sort top-to-bottom (reading order)
    regions.sort(key=lambda r: r[0])
    return [r[1] for r in regions]


def get_full_text_band(binary_image: np.ndarray) -> np.ndarray:
    """
    Returns the tightest bounding crop around all text content.
    Useful when the palm leaf has large empty margins.
    """
    coords = cv2.findNonZero(cv2.bitwise_not(binary_image))
    if coords is None:
        return binary_image
    x, y, w, h = cv2.boundingRect(coords)
    return binary_image[y:y + h, x:x + w]


def get_text_band_bbox(binary_image: np.ndarray) -> tuple[int, int, int, int] | None:
    """Returns (x, y, w, h) bounding box for all text, or None if empty."""
    coords = cv2.findNonZero(cv2.bitwise_not(binary_image))
    if coords is None:
        return None
    return cv2.boundingRect(coords)
