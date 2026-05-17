import os, codecs, logging
logging.basicConfig(level=logging.INFO)
from models.translation_model import translate_tamil_to_english

tamil_text = """அருளுட்டார் சார்கள்தான்
ூடோட்டில் டிராட்டா டிரைவுட்ட
பாராடிய டாலர்ஸ் வாழ்வ டாலர்
யமாயா ப்ராங்க யும்பூர்
கூடிவிட்டால் பாடாய பூசாட்டுப்
யாழ்வுநெற்றோம் மாமாவும்"""

en, conf, prov = translate_tamil_to_english(tamil_text)
with codecs.open("scratch_translation.txt", "w", "utf-8") as f:
    f.write(f"Provider: {prov}\nConf: {conf}\n\n{en}")
print(f"SUCCESS via {prov}!")
