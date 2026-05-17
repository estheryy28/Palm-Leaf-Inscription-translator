import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("model_test")

def test_models():
    print("=" * 50)
    print("Testing TrOCR Model Loading...")
    print("=" * 50)
    try:
        from transformers import TrOCRProcessor, VisionEncoderDecoderModel
        MODEL_NAME = "microsoft/trocr-base-handwritten"
        print(f"Attempting to download/load: {MODEL_NAME}")
        processor = TrOCRProcessor.from_pretrained(MODEL_NAME)
        model = VisionEncoderDecoderModel.from_pretrained(MODEL_NAME)
        print("[SUCCESS] TrOCR loaded successfully!")
    except Exception as e:
        print(f"[ERROR] TrOCR failed to load. Error:\n{e}")

    print("\n" + "=" * 50)
    print("Testing Translation Model Loading...")
    print("=" * 50)
    try:
        from transformers import AutoTokenizer, AutoModelForSeq2SeqLM
        TRANSLATION_MODEL_NAME = "facebook/nllb-200-distilled-600M"
        print(f"Attempting to download/load: {TRANSLATION_MODEL_NAME}")
        tokenizer = AutoTokenizer.from_pretrained(TRANSLATION_MODEL_NAME)
        trans_model = AutoModelForSeq2SeqLM.from_pretrained(TRANSLATION_MODEL_NAME)
        print("[SUCCESS] Translation model loaded successfully!")
    except Exception as e:
        print(f"[ERROR] Translation model failed to load. Error:\n{e}")

if __name__ == "__main__":
    test_models()
