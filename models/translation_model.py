import html
import logging
from threading import Lock
from config import (
    TRANSLATION_MODEL,
    TRANSLATION_PROVIDER,
    GOOGLE_TRANSLATE_API_KEY,
    GOOGLE_CLOUD_PROJECT_ID,
    GOOGLE_CLOUD_LOCATION,
    GOOGLE_APPLICATION_CREDENTIALS,
    GOOGLE_CLOUD_GLOSSARY,
    GOOGLE_CLOUD_MODEL,
    GEMINI_API_KEY,
    GEMINI_MODEL,
)

logger = logging.getLogger(__name__)
# Trivial comment to force Uvicorn hot-reload

TRANSLATION_MODEL_NAME = TRANSLATION_MODEL
TRANSLATION_PROVIDER_NAME = (TRANSLATION_PROVIDER or "auto").strip().lower()

tokenizer = None
trans_model = None
_load_lock = Lock()
_last_load_error = None


def load_translation_model():
    global tokenizer, trans_model, _last_load_error
    if tokenizer is not None and trans_model is not None:
        return tokenizer, trans_model

    with _load_lock:
        if tokenizer is not None and trans_model is not None:
            return tokenizer, trans_model

        try:
            import torch
            from transformers import AutoTokenizer, AutoModelForSeq2SeqLM
        except Exception as e:
            _last_load_error = str(e)
            logger.error(f"Failed to import translation dependencies: {e}", exc_info=True)
            tokenizer, trans_model = None, None
            return tokenizer, trans_model

        logger.info(f"Loading translation model: {TRANSLATION_MODEL_NAME}")
        try:
            try:
                tokenizer = AutoTokenizer.from_pretrained(
                    TRANSLATION_MODEL_NAME,
                    src_lang="tam_Taml"
                )
            except TypeError:
                tokenizer = AutoTokenizer.from_pretrained(TRANSLATION_MODEL_NAME)
                if hasattr(tokenizer, "src_lang"):
                    tokenizer.src_lang = "tam_Taml"
            if hasattr(tokenizer, "tgt_lang"):
                tokenizer.tgt_lang = "eng_Latn"
            trans_model = AutoModelForSeq2SeqLM.from_pretrained(TRANSLATION_MODEL_NAME)
            trans_model.eval()
            if torch.cuda.is_available():
                try:
                    trans_model.to("cuda")
                except Exception as e:
                    logger.warning(f"CUDA move failed, using CPU: {e}")
            logger.info("Translation model loaded successfully.")
        except Exception as e:
            _last_load_error = str(e)
            logger.error(f"Failed to load translation model: {e}", exc_info=True)
            tokenizer, trans_model = None, None
    return tokenizer, trans_model


def _normalize_glossary_path(glossary: str) -> str:
    glossary = (glossary or "").strip()
    if not glossary:
        return ""
    if glossary.startswith("projects/"):
        return glossary
    return (
        f"projects/{GOOGLE_CLOUD_PROJECT_ID}/locations/"
        f"{GOOGLE_CLOUD_LOCATION}/glossaries/{glossary}"
    )


def _normalize_model_path(model: str) -> str:
    model = (model or "").strip()
    if not model:
        return ""
    # Only return as-is if it's already a fully-qualified resource path
    if model.startswith("projects/"):
        return model
    return (
        f"projects/{GOOGLE_CLOUD_PROJECT_ID}/locations/"
        f"{GOOGLE_CLOUD_LOCATION}/models/{model}"
    )


def _google_cloud_translate_rest(tamil_text: str) -> str:
    import httpx

    # Join lines with spaces — Google Translate website sends the whole text as
    # one continuous paragraph. Newlines cause the v2 API to split the text into
    # independent fragments, producing fragmented/mixed-language garbage output.
    paragraph = " ".join(
        line.strip() for line in tamil_text.splitlines() if line.strip()
    )

    response = httpx.post(
        "https://translation.googleapis.com/language/translate/v2",
        params={"key": GOOGLE_TRANSLATE_API_KEY},
        data={
            "q": paragraph,
            "source": "ta",
            "target": "en",
            "format": "text",
        },
        timeout=20.0,
    )
    response.raise_for_status()
    payload = response.json()
    translations = payload.get("data", {}).get("translations", [])
    if not translations:
        return ""
    return translations[0].get("translatedText", "")


def _google_cloud_translate_v3(tamil_text: str) -> str:
    if not GOOGLE_CLOUD_PROJECT_ID:
        raise RuntimeError("GOOGLE_CLOUD_PROJECT_ID is not set")

    if not GOOGLE_APPLICATION_CREDENTIALS:
        raise RuntimeError("GOOGLE_APPLICATION_CREDENTIALS is not set")

    from google.cloud import translate_v3 as translate

    client = translate.TranslationServiceClient()
    parent = f"projects/{GOOGLE_CLOUD_PROJECT_ID}/locations/{GOOGLE_CLOUD_LOCATION}"

    if not tamil_text.strip():
        return ""

    # Send as ONE single block — same as Google Translate website.
    # This gives the NMT model full context across all lines, producing
    # a coherent flowing translation instead of fragmented word-by-word output.
    request = {
        "parent": parent,
        "contents": [tamil_text],
        "mime_type": "text/plain",
        "source_language_code": "ta",
        "target_language_code": "en",
    }

    glossary_path = _normalize_glossary_path(GOOGLE_CLOUD_GLOSSARY)
    if glossary_path:
        request["glossary_config"] = {"glossary": glossary_path}

    model_path = _normalize_model_path(GOOGLE_CLOUD_MODEL)
    if model_path:
        request["model"] = model_path

    response = client.translate_text(request=request)
    if glossary_path and response.glossary_translations:
        translations = response.glossary_translations
    else:
        translations = response.translations

    if not translations:
        return ""

    return translations[0].translated_text


def _google_cloud_translate(tamil_text: str) -> str:
    if GOOGLE_TRANSLATE_API_KEY:
        translated_text = _google_cloud_translate_rest(tamil_text)
        if translated_text:
            return translated_text

    if not GOOGLE_APPLICATION_CREDENTIALS:
        raise RuntimeError(
            "Google Cloud ADC not configured (set GOOGLE_APPLICATION_CREDENTIALS)"
        )

    try:
        from google.cloud import translate_v2 as translate

        client = translate.Client()
        result = client.translate(
            tamil_text,
            source_language="ta",
            target_language="en",
            format_="text",
        )
        if isinstance(result, list):
            return result[0].get("translatedText", "")
        return result.get("translatedText", "")
    except Exception as e:
        logger.warning(f"Google Cloud ADC client failed: {e}")
        raise


def _gemini_translate(tamil_text: str) -> str:
    """Translate Tamil to English using Gemini LLM."""
    if not GEMINI_API_KEY:
        raise RuntimeError("GEMINI_API_KEY is not set")

    from google import genai

    client = genai.Client(api_key=GEMINI_API_KEY)

    # Join all OCR lines into one paragraph — same as Google Translate website input
    paragraph = " ".join(
        line.strip() for line in tamil_text.splitlines() if line.strip()
    )

    prompt = (
        "Translate the following Tamil text to English.\n"
        "Output ONLY the English translation, nothing else.\n\n"
        f"Tamil:\n{paragraph}"
    )

    response = client.models.generate_content(
        model=GEMINI_MODEL,
        contents=prompt
    )
    return response.text.strip()


def _hybrid_translate(tamil_text: str, base_translation: str) -> str:
    """Refine a baseline translation using Gemini LLM with structured output."""
    if not GEMINI_API_KEY:
        raise RuntimeError("GEMINI_API_KEY is not set")

    from google import genai
    from google.genai import types
    import json

    client = genai.Client(api_key=GEMINI_API_KEY)

    paragraph = " ".join(
        line.strip() for line in tamil_text.splitlines() if line.strip()
    )

    prompt = (
        "You are a master epigrapher and expert translator specializing in ancient Tamil palm leaf manuscripts.\n"
        "You must output a valid JSON object with exactly two keys: 'corrected_tamil' and 'english_translation'.\n\n"
        "Step 1: Read the raw Tamil OCR text and its literal machine translation.\n"
        "Step 2: Correct any obvious OCR garbling or misspellings in the Tamil text based on context. Place this in the 'corrected_tamil' key.\n"
        "Step 3: Translate the text IN FULL. Do NOT summarize, condense, or skip any sentences. Provide a highly accurate, natural, and historically appropriate English translation of the ENTIRE text. Place this in the 'english_translation' key.\n\n"
        "CRITICAL RULE: The raw OCR text is from an ancient, degraded palm leaf. It WILL be highly corrupted, noisy, and contain unintelligible characters. YOU MUST NEVER REFUSE TO TRANSLATE. You must make your absolute best guess, infer missing words, and provide a full English translation, no matter how corrupted the source text is. If it's pure gibberish, refine the literal machine translation instead. NEVER output a refusal or state that the text is too corrupted.\n\n"
        f"Raw Tamil OCR Text:\n{paragraph}\n\n"
        f"Literal Machine Translation:\n{base_translation}"
    )

    try:
        response = client.models.generate_content(
            model=GEMINI_MODEL,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
            )
        )
        
        data = json.loads(response.text)
        return data.get("english_translation", base_translation).strip()
    except Exception as e:
        logger.error(f"Structured Gemini refinement failed: {e}")
        return base_translation.strip()



def translate_tamil_to_english(tamil_text: str) -> tuple[str, float, str]:
    """
    Translates cleaned Tamil text to English.
    Returns (english_translation, confidence_score, provider).
    """
    lines = [line.strip() for line in tamil_text.split('\n') if line.strip()]
    if not lines:
        return "", 0.0, "none"

    debug_err = ""
    provider = TRANSLATION_PROVIDER_NAME
    
    use_hybrid = provider in (
        "hybrid",
        "gemini_hybrid",
        "google_gemini_hybrid",
    ) or (
        provider == "auto"
        and bool(GEMINI_API_KEY)
    )

    use_gemini = provider in (
        "gemini",
        "google_gemini",
        "gemini_api",
    ) or (
        provider == "auto"
        and bool(GEMINI_API_KEY)
        and not use_hybrid
    )
    use_google_cloud_v3 = provider in (
        "google_cloud_v3",
        "google_cloud_advanced",
        "google_cloud_advanced_v3",
        "gcloud_v3",
        "gcloud_advanced",
        "google_v3",
    ) or (
        provider == "auto"
        and GOOGLE_APPLICATION_CREDENTIALS
        and GOOGLE_CLOUD_PROJECT_ID
        and not use_hybrid
    )
    use_google_cloud_v2 = provider in (
        "google_cloud",
        "googlecloud",
        "gcloud",
        "google_cloud_translate",
    ) or (
        provider == "auto"
        and not use_google_cloud_v3
        and GOOGLE_TRANSLATE_API_KEY
        and not use_hybrid
    )
    use_google_free = provider in (
        "google",
        "google_translate",
        "google_free",
        "deep_translator",
    ) or (
        provider == "auto"
        and not use_google_cloud_v3
        and not GOOGLE_TRANSLATE_API_KEY
        and not use_hybrid
    )

    if use_hybrid:
        try:
            logger.info("Attempting Hybrid Translation (Google Translate + Gemini)...")
            base_translated_text = ""
            if GOOGLE_APPLICATION_CREDENTIALS and GOOGLE_CLOUD_PROJECT_ID:
                base_translated_text = _google_cloud_translate_v3(tamil_text)
            elif GOOGLE_TRANSLATE_API_KEY:
                base_translated_text = _google_cloud_translate(tamil_text)
            else:
                from deep_translator import GoogleTranslator
                base_translated_text = GoogleTranslator(source='ta', target='en').translate(tamil_text)
            
            base_translated_text = html.unescape(base_translated_text).strip()
            
            if GEMINI_API_KEY:
                logger.info("Refining base translation with Gemini...")
                final_text = _hybrid_translate(tamil_text, base_translated_text)
                logger.info("Hybrid translation successful!")
                return final_text, 99.0, "hybrid"
            else:
                logger.warning("GEMINI_API_KEY missing, returning base translation.")
                return base_translated_text, 98.0, "google_cloud"
        except Exception as e:
            logger.warning(f"Hybrid translation failed, falling back: {e}")
            debug_err = f"\n\n[Hybrid debug: {repr(e)}]"

    if use_gemini:
        try:
            logger.info(f"Attempting Gemini translation ({GEMINI_MODEL})...")
            translated_text = _gemini_translate(tamil_text)
            logger.info("Gemini translation successful!")
            return translated_text, 99.0, "gemini"
        except Exception as e:
            logger.warning(f"Gemini failed, falling back: {e}")
            debug_err = f"\n\n[Gemini debug: {repr(e)}]"

    if use_google_cloud_v3:
        try:
            logger.info("Attempting Google Cloud Translate v3...")
            translated_text = _google_cloud_translate_v3(tamil_text)
            translated_text = html.unescape(translated_text)

            logger.info("Google Cloud v3 translation successful!")
            return translated_text.strip(), 98.0, "google_cloud_v3"

        except Exception as e:
            logger.warning(f"Google Cloud v3 failed, falling back to local NLLB: {e}")
            debug_err = f"\n\n[Google Cloud v3 debug: {repr(e)}]"

    if use_google_cloud_v2:
        try:
            logger.info("Attempting Google Cloud Translate...")
            translated_text = _google_cloud_translate(tamil_text)
            translated_text = html.unescape(translated_text)

            logger.info("Google Cloud translation successful!")
            return translated_text.strip(), 98.0, "google_cloud"

        except Exception as e:
            logger.warning(f"Google Cloud Translate failed, falling back to local NLLB: {e}")
            debug_err = f"\n\n[Google Cloud Translate debug: {repr(e)}]"

    if use_google_free:
        try:
            from deep_translator import GoogleTranslator
            logger.info("Attempting Google Translate (free)...")

            # Translate the entire block in ONE single request to prevent rate limits
            final_translated = GoogleTranslator(source='ta', target='en').translate(tamil_text)

            logger.info("Google Translate (free) translation successful!")
            return final_translated.strip(), 98.0, "google_free"

        except Exception as e:
            logger.warning(f"Google Translate (free) failed, falling back to local NLLB: {e}")
            debug_err = f"\n\n[Google Translate debug: {repr(e)}]"

    if provider not in ("auto", "local", "nllb"):
        logger.info(f"Skipping Google Translate due to TRANSLATION_PROVIDER={provider}")

    # 2. Local Fallback (NLLB model)
    import torch
    tok, mdl = load_translation_model()

    if tok is None or mdl is None or not hasattr(mdl, "generate"):
        logger.error("Translation model is not available.")
        return "[Translation Model Unavailable]", 0.0, "unavailable"

    device = "cuda" if torch.cuda.is_available() else "cpu"

    translated_lines = []
    total_confidence = 0.0
    valid_confidences = 0

    lang_map = getattr(tok, "lang_code_to_id", {}) or {}
    eng_token_id = lang_map.get("eng_Latn")
    
    generate_kwargs = {
        "max_length": 256,
        "num_beams": 4,
        "output_scores": True,
        "return_dict_in_generate": True,
    }
    if eng_token_id is not None:
        generate_kwargs["forced_bos_token_id"] = eng_token_id

    for line in lines:
        inputs = tok(
            line,
            return_tensors="pt",
            padding=True,
            truncation=True,
            max_length=256
        ).to(device)

        try:
            with torch.no_grad():
                outputs = mdl.generate(**inputs, **generate_kwargs)
            
            translated = tok.decode(outputs.sequences[0], skip_special_tokens=True)
            translated_lines.append(translated)

            if outputs.sequences_scores is not None:
                raw_score = outputs.sequences_scores[0].item()
                confidence = min(100.0, max(0.0, (raw_score + 10) * 10))
                total_confidence += confidence
                valid_confidences += 1
                
        except Exception as e:
            logger.error(f"Translation generation failed for line '{line}': {e}")
            translated_lines.append("[Translation Error]")

    final_translated = "\n".join(translated_lines) + debug_err
    final_confidence = total_confidence / valid_confidences if valid_confidences > 0 else 0.0

    return final_translated.strip(), round(final_confidence, 2), "nllb"

