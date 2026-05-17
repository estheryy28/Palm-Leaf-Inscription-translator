import os
import uuid
from pathlib import Path
from PIL import Image

UPLOAD_DIR = Path("uploads")
UPLOAD_DIR.mkdir(exist_ok=True)

ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".pdf"}
MAX_FILE_SIZE_MB = 20


def save_uploaded_file(file_bytes: bytes, filename: str) -> str:
    """Validates, saves, and returns the stored file path."""
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise ValueError(f"Unsupported file type: {ext}. Allowed: jpg, jpeg, png, pdf")

    if len(file_bytes) > MAX_FILE_SIZE_MB * 1024 * 1024:
        raise ValueError(f"File exceeds {MAX_FILE_SIZE_MB}MB limit.")

    unique_name = f"{uuid.uuid4().hex}{ext}"
    save_path = UPLOAD_DIR / unique_name

    with open(save_path, "wb") as f:
        f.write(file_bytes)

    return str(save_path)


def resize_if_large(image_path: str, max_dim: int = 2048) -> str:
    """Resizes image if either dimension exceeds max_dim."""
    try:
        img = Image.open(image_path)
        w, h = img.size
        if max(w, h) > max_dim:
            ratio = max_dim / max(w, h)
            img = img.resize((int(w * ratio), int(h * ratio)), Image.LANCZOS)
            img.save(image_path)
    except Exception:
        pass  # PDFs or corrupt files — skip resize
    return image_path
