from PIL import Image
import numpy as np
import cv2
import logging
from threading import Lock
from config import TROCR_MODEL

logger = logging.getLogger(__name__)

# Model can be swapped via env config
MODEL_NAME = TROCR_MODEL

processor = None
model = None
_load_lock = Lock()
_last_load_error = None


def load_trocr_model():
    global processor, model, _last_load_error
    if processor is not None and model is not None:
        return processor, model

    with _load_lock:
        if processor is not None and model is not None:
            return processor, model

        try:
            import torch
            from transformers import TrOCRProcessor, VisionEncoderDecoderModel, AutoImageProcessor, AutoTokenizer
        except Exception as e:
            _last_load_error = str(e)
            logger.error(f"Failed to import TrOCR dependencies: {e}", exc_info=True)
            processor, model = None, None
            return processor, model

        logger.info(f"Loading TrOCR model: {MODEL_NAME}")
        try:
            try:
                processor = TrOCRProcessor.from_pretrained(MODEL_NAME)
            except Exception:
                # Fallback for custom VisionEncoderDecoder models
                encoder_name = "google/vit-base-patch16-224-in21k"
                decoder_name = "d42kw01f/Tamil-RoBERTa"
                processor = type("ProcessorFallback", (), {
                    "image_processor": AutoImageProcessor.from_pretrained(encoder_name),
                    "tokenizer": AutoTokenizer.from_pretrained(decoder_name),
                    "__call__": lambda self, images, return_tensors: self.image_processor(images=images, return_tensors=return_tensors),
                    "batch_decode": lambda self, *args, **kwargs: self.tokenizer.batch_decode(*args, **kwargs)
                })()
                
            from transformers import AutoConfig
            config = AutoConfig.from_pretrained(MODEL_NAME)
            if hasattr(config, "early_stopping") and config.early_stopping is None:
                config.early_stopping = False
            model = VisionEncoderDecoderModel.from_pretrained(MODEL_NAME, config=config)
            model.eval()
            if torch.cuda.is_available():
                try:
                    model.to("cuda")
                except Exception as e:
                    logger.warning(f"CUDA move failed, using CPU: {e}")
            logger.info("TrOCR model loaded successfully.")
        except Exception as e:
            _last_load_error = str(e)
            logger.error(f"Failed to load TrOCR model: {e}", exc_info=True)
            processor, model = None, None
    return processor, model


def numpy_to_pil(np_img: np.ndarray) -> Image.Image:
    """Convert grayscale or BGR numpy array to PIL RGB image."""
    if len(np_img.shape) == 2:
        np_img = cv2.cvtColor(np_img, cv2.COLOR_GRAY2RGB)
    else:
        np_img = cv2.cvtColor(np_img, cv2.COLOR_BGR2RGB)
    return Image.fromarray(np_img)


def run_trocr(image: np.ndarray) -> tuple[str, float]:
    """
    Runs TrOCR on a preprocessed image region.
    Returns (predicted_text, confidence_score).
    """
    import torch
    proc, mdl = load_trocr_model()

    if proc is None or mdl is None or not hasattr(mdl, "generate"):
        logger.error("TrOCR model is not available.")
        return "[OCR Model Unavailable]", 0.0

    pil_img = numpy_to_pil(image)

    device = "cuda" if torch.cuda.is_available() else "cpu"
    pixel_values = proc(images=pil_img, return_tensors="pt").pixel_values.to(device)

    try:
        with torch.no_grad():
            outputs = mdl.generate(
                pixel_values,
                max_new_tokens=128,
                output_scores=True,
                return_dict_in_generate=True
            )

        generated_ids = outputs.sequences
        predicted_text = proc.batch_decode(generated_ids, skip_special_tokens=True)[0]

        # Compute average token confidence
        if outputs.scores:
            scores = torch.stack(outputs.scores, dim=1)
            probs = torch.softmax(scores, dim=-1)
            token_confidences = probs.max(dim=-1).values
            confidence = token_confidences.mean().item()
        else:
            confidence = 0.8 # Default 80% if scores unavailable
            
    except Exception as e:
        logger.error(f"TrOCR generation failed: {e}")
        predicted_text = "[OCR Error]"
        confidence = 0.0

    return predicted_text.strip(), round(confidence * 100, 2)
