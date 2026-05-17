from fastapi import APIRouter, UploadFile, File, Depends, HTTPException, Body
from sqlalchemy.orm import Session
from database.db import get_db
from database.models import ProcessingResult
from utils.file_utils import save_uploaded_file, resize_if_large
from preprocessing.image_enhancement import preprocess_pipeline, preprocess_for_ocr, load_image
from preprocessing.segmentation import get_text_band_bbox
from models.trocr_model import run_trocr
from postprocessing.tamil_correction import postprocess_tamil
import models.translation_model
from utils.confidence import build_confidence_report
from datetime import datetime
import logging

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post("/upload", summary="Upload a palm leaf image")
async def upload_image(file: UploadFile = File(...)):
    """
    Accepts a palm leaf image (JPG, PNG, PDF), validates it, and stores it.
    Returns the server-side file path to use in /process.
    """
    content = await file.read()
    try:
        saved_path = save_uploaded_file(content, file.filename)
        resize_if_large(saved_path)
        return {"status": "success", "file_path": saved_path}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/process", summary="Run OCR + translation pipeline")
def process_image(
    file_path: str = Body(..., embed=True),
    db: Session = Depends(get_db)
):
    """
    Runs the full AI pipeline on a previously uploaded image:
    Preprocess → Segment → PaddleOCR → Post-process → Translate → Store → Return JSON.
    """
    import os
    import cv2
    if not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail=f"File not found: {file_path}")

    try:
        # Step 1: Preprocess
        logger.info(f"Preprocessing: {file_path}")
        binary_image = preprocess_pipeline(file_path)
        full_image = load_image(file_path)
        ocr_image = preprocess_for_ocr(file_path)
        bbox = get_text_band_bbox(binary_image)
        if bbox is not None:
            x, y, w, h = bbox
            ocr_region = ocr_image[y:y + h, x:x + w]
        else:
            ocr_region = ocr_image

        # Step 2: Line-by-line OCR segmentation
        logger.info("Detecting word bounding boxes using PaddleOCR DBNet...")
        from models.paddleocr_model import load_paddleocr
        ocr = load_paddleocr()
        lines_bboxes = []
        
        if ocr:
            # Need BGR image for PaddleOCR
            det_img = cv2.cvtColor(ocr_image, cv2.COLOR_GRAY2BGR) if len(ocr_image.shape) == 2 else ocr_image
            # Run detection (and recognition, but we ignore the rec output)
            result = ocr.ocr(det_img, cls=False)
            
            raw_bboxes = []
            if result and result[0]:
                for line in result[0]:
                    box = line[0]
                    xs = [p[0] for p in box]
                    ys = [p[1] for p in box]
                    x1, y1 = int(min(xs)), int(min(ys))
                    x2, y2 = int(max(xs)), int(max(ys))
                    # Add padding
                    pad_y = max(2, int((y2 - y1) * 0.1))
                    pad_x = max(2, int((x2 - x1) * 0.05))
                    h, w = ocr_image.shape[:2]
                    y1 = max(0, y1 - pad_y)
                    y2 = min(h, y2 + pad_y)
                    x1 = max(0, x1 - pad_x)
                    x2 = min(w, x2 + pad_x)
                    raw_bboxes.append((y1, x1, y2, x2))
                    
            # Group into lines by Y-coordinate
            raw_bboxes.sort(key=lambda b: b[0])
            grouped_lines = []
            current_line = []
            current_y = None
            
            for b in raw_bboxes:
                y1, x1, y2, x2 = b
                yc = (y1 + y2) // 2
                if current_y is None or abs(yc - current_y) < max(10, (y2 - y1) // 2):
                    current_line.append(b)
                    if current_y is None: current_y = yc
                    else: current_y = (current_y * (len(current_line)-1) + yc) / len(current_line)
                else:
                    current_line.sort(key=lambda b: b[1]) # Sort left-to-right
                    grouped_lines.append(current_line)
                    current_line = [b]
                    current_y = yc
                    
            if current_line:
                current_line.sort(key=lambda b: b[1])
                grouped_lines.append(current_line)
                
            # Flatten back to lines_bboxes for the pipeline (reading order)
            for line in grouped_lines:
                lines_bboxes.extend(line)

        logger.info(f"Detected {len(lines_bboxes)} word-level bounding boxes.")
        
        all_texts = []
        all_confs = []
        
        if not lines_bboxes:
            logger.info("No text lines found via segmentation, falling back to full image OCR.")
            raw_text, ocr_conf = run_trocr(ocr_image)
            if raw_text.strip():
                all_texts.append(raw_text.strip())
                all_confs.append(ocr_conf)
        else:
            # 3. OCR on each segment
            logger.info(f"Running TrOCR inference on {len(lines_bboxes)} words...")
            
            for y1, x1, y2, x2 in lines_bboxes:
                line_crop = ocr_image[y1:y2, x1:x2]
                text, conf = run_trocr(line_crop)
                
                # TrOCR returns empty strings for very bad crops, let's retry with inverted if needed
                if not text.strip():
                    text, conf = run_trocr(cv2.bitwise_not(line_crop))
                if text.strip():
                    all_texts.append(text.strip())
                    all_confs.append(conf)
                    
        raw_text = "\n".join(all_texts)
        ocr_conf = float(sum(all_confs) / len(all_confs)) if all_confs else 0.0
        logger.info(f"OCR result: '{raw_text[:60]}...' | conf={ocr_conf}")

        # Step 3: Tamil Post-processing
        cleaned_tamil = postprocess_tamil(raw_text)

        # Step 4: Translation
        logger.info("Running translation...")
        english_text, trans_conf, trans_provider = models.translation_model.translate_tamil_to_english(cleaned_tamil)
        
        if ocr_conf < 80.0:
            english_text += "\n\n[Warning: The OCR extraction quality was low. The translation above may be inaccurate or hallucinated due to garbled source text.]"
            
        logger.info(
            f"Translation ({trans_provider}): '{english_text[:60]}...' | conf={trans_conf}"
        )

        # Step 5: Confidence report
        confidence = build_confidence_report(ocr_conf, trans_conf)

        # Step 6: Store result
        result = ProcessingResult(
            image_filename=file_path.replace("\\", "/").split("/")[-1],
            raw_ocr_text=raw_text,
            cleaned_tamil_text=cleaned_tamil,
            english_translation=english_text,
            ocr_confidence=ocr_conf,
            translation_confidence=trans_conf,
            translation_provider=trans_provider,
            timestamp=datetime.utcnow()
        )
        db.add(result)
        db.commit()
        db.refresh(result)

        return {
            "result_id": result.id,
            "image_filename": result.image_filename,
            "raw_ocr_text": raw_text,
            "cleaned_tamil_text": cleaned_tamil,
            "english_translation": english_text,
            "translation_provider": trans_provider,
            **confidence,
            "timestamp": result.timestamp
        }

    except Exception as e:
        logger.error(f"Pipeline error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Pipeline failed: {str(e)}")


@router.get("/result/{result_id}", summary="Get a result by ID")
def get_result(result_id: int, db: Session = Depends(get_db)):
    record = db.query(ProcessingResult).filter(ProcessingResult.id == result_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Result not found")
    return {
        "result_id": record.id,
        "image_filename": record.image_filename,
        "raw_ocr_text": record.raw_ocr_text,
        "cleaned_tamil_text": record.cleaned_tamil_text,
        "english_translation": record.english_translation,
        "translation_provider": record.translation_provider,
        "ocr_confidence_pct": record.ocr_confidence,
        "translation_confidence_pct": record.translation_confidence,
        "overall_confidence_pct": round(
            ((record.ocr_confidence or 0) + (record.translation_confidence or 0)) / 2, 2
        ),
        "timestamp": record.timestamp
    }


@router.get("/history", summary="Get recent processing history")
def get_history(db: Session = Depends(get_db)):
    records = db.query(ProcessingResult).order_by(
        ProcessingResult.timestamp.desc()
    ).limit(50).all()
    return [
        {
            "result_id": r.id,
            "image_filename": r.image_filename,
            "tamil_preview": (r.cleaned_tamil_text or "")[:80],
            "english_preview": (r.english_translation or "")[:80],
            "translation_provider": r.translation_provider,
            "ocr_confidence_pct": r.ocr_confidence,
            "translation_confidence_pct": r.translation_confidence,
            "timestamp": r.timestamp
        }
        for r in records
    ]


@router.delete("/result/{result_id}", summary="Delete a result")
def delete_result(result_id: int, db: Session = Depends(get_db)):
    record = db.query(ProcessingResult).filter(ProcessingResult.id == result_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Result not found")
    db.delete(record)
    db.commit()
    return {"status": "deleted", "result_id": result_id}
