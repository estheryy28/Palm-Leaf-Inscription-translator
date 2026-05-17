import cv2
import numpy as np
from PIL import Image


def load_image(path: str) -> np.ndarray:
    img = cv2.imread(path)
    if img is None:
        raise ValueError(f"Cannot read image at {path}")
    return img


def to_grayscale(img: np.ndarray) -> np.ndarray:
    return cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)


def remove_noise(gray: np.ndarray) -> np.ndarray:
    blurred = cv2.GaussianBlur(gray, (3, 3), 0)
    denoised = cv2.medianBlur(blurred, 3)
    return denoised


def enhance_contrast(gray: np.ndarray) -> np.ndarray:
    """CLAHE: Contrast Limited Adaptive Histogram Equalization."""
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    return clahe.apply(gray)


def apply_threshold(gray: np.ndarray) -> np.ndarray:
    """Adaptive thresholding for uneven lighting across the palm leaf."""
    binary = cv2.adaptiveThreshold(
        gray, 255,
        cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY,
        blockSize=11,
        C=2
    )
    return binary


def correct_skew(image: np.ndarray) -> np.ndarray:
    """Detects and corrects rotation using Hough line transform."""
    edges = cv2.Canny(image, 50, 150, apertureSize=3)
    lines = cv2.HoughLines(edges, 1, np.pi / 180, 200)
    if lines is None:
        return image

    angles = []
    for rho, theta in lines[:, 0]:
        angle = (theta - np.pi / 2) * (180 / np.pi)
        angles.append(angle)

    median_angle = float(np.median(angles))
    if abs(median_angle) < 0.5:
        return image

    h, w = image.shape[:2]
    center = (w // 2, h // 2)
    M = cv2.getRotationMatrix2D(center, median_angle, 1.0)
    rotated = cv2.warpAffine(
        image, M, (w, h),
        flags=cv2.INTER_CUBIC,
        borderMode=cv2.BORDER_REPLICATE
    )
    return rotated


def preprocess_pipeline(image_path: str) -> np.ndarray:
    """Full preprocessing chain. Returns a cleaned binary image."""
    img = load_image(image_path)
    gray = to_grayscale(img)
    denoised = remove_noise(gray)
    contrasted = enhance_contrast(denoised)
    deskewed = correct_skew(contrasted)
    binary = apply_threshold(deskewed)
    return binary


def preprocess_for_ocr(image_path: str) -> np.ndarray:
    """Preprocess for OCR without binarization to preserve stroke detail."""
    img = load_image(image_path)
    gray = to_grayscale(img)
    denoised = remove_noise(gray)
    contrasted = enhance_contrast(denoised)
    deskewed = correct_skew(contrasted)
    return deskewed


def save_preprocessed(image: np.ndarray, output_path: str):
    cv2.imwrite(output_path, image)
