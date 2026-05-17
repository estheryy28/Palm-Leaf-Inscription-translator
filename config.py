import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent
UPLOAD_DIR = BASE_DIR / "uploads"
OUTPUT_DIR = BASE_DIR / "outputs"
DATABASE_DIR = BASE_DIR / "database"

UPLOAD_DIR.mkdir(exist_ok=True)
OUTPUT_DIR.mkdir(exist_ok=True)
DATABASE_DIR.mkdir(exist_ok=True)

TROCR_MODEL = os.getenv("TROCR_MODEL", "microsoft/trocr-base-handwritten")
TRANSLATION_MODEL = os.getenv("TRANSLATION_MODEL", "facebook/nllb-200-distilled-600M")
TRANSLATION_PROVIDER = os.getenv("TRANSLATION_PROVIDER", "auto")
GOOGLE_TRANSLATE_API_KEY = os.getenv("GOOGLE_TRANSLATE_API_KEY", "")
GOOGLE_CLOUD_PROJECT_ID = os.getenv("GOOGLE_CLOUD_PROJECT_ID", "")
GOOGLE_CLOUD_LOCATION = os.getenv("GOOGLE_CLOUD_LOCATION", "global")
GOOGLE_APPLICATION_CREDENTIALS = os.getenv("GOOGLE_APPLICATION_CREDENTIALS", "")
GOOGLE_CLOUD_GLOSSARY = os.getenv("GOOGLE_CLOUD_GLOSSARY", "")
GOOGLE_CLOUD_MODEL = os.getenv("GOOGLE_CLOUD_MODEL", "")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
OCR_LANG = os.getenv("OCR_LANG", "ta")
MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "20"))
