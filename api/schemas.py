from pydantic import BaseModel
from typing import Optional
from datetime import datetime


class ProcessResponse(BaseModel):
    result_id: int
    image_filename: str
    raw_ocr_text: str
    cleaned_tamil_text: str
    english_translation: str
    translation_provider: str
    ocr_confidence_pct: float
    translation_confidence_pct: float
    overall_confidence_pct: float
    ocr_quality: str
    translation_quality: str
    timestamp: datetime

    class Config:
        from_attributes = True


class HistoryItem(BaseModel):
    result_id: int
    image_filename: str
    tamil_preview: str
    english_preview: str
    translation_provider: str
    timestamp: datetime

    class Config:
        from_attributes = True


class ProcessRequest(BaseModel):
    file_path: str
