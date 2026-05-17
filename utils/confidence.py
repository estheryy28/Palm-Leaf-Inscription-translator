def build_confidence_report(ocr_confidence: float, translation_confidence: float) -> dict:
    """Returns a structured confidence report."""
    overall = round((ocr_confidence + translation_confidence) / 2, 2)

    def label(score: float) -> str:
        if score >= 85:
            return "High"
        elif score >= 65:
            return "Medium"
        else:
            return "Low"

    return {
        "ocr_confidence_pct": ocr_confidence,
        "translation_confidence_pct": translation_confidence,
        "overall_confidence_pct": overall,
        "ocr_quality": label(ocr_confidence),
        "translation_quality": label(translation_confidence),
    }
