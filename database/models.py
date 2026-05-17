from sqlalchemy import Column, Integer, String, Float, Text, DateTime
from datetime import datetime
from database.db import Base


class ProcessingResult(Base):
    __tablename__ = "results"

    id = Column(Integer, primary_key=True, index=True)
    image_filename = Column(String, nullable=False)
    raw_ocr_text = Column(Text)
    cleaned_tamil_text = Column(Text)
    english_translation = Column(Text)
    ocr_confidence = Column(Float)
    translation_confidence = Column(Float)
    translation_provider = Column(String)
    timestamp = Column(DateTime, default=datetime.utcnow)
