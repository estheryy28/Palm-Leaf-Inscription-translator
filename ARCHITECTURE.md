# System Architecture & Technical Documentation
## PALM LEAF TRANSLATION

Welcome to the comprehensive system documentation for the **PALM LEAF TRANSLATION** platform. This production-grade platform is engineered to ingest high-resolution scans of ancient Tamil palm leaf manuscripts, run advanced Computer Vision and deep learning pipelines to segment and extract the characters (OCR), and perform premium semantic translations into English using a hybrid LLM-NMT translation model.

---

## 1. System Overview & Goals
Ancient palm leaf manuscripts contain invaluable historical, medical, and scientific knowledge written in old forms of the Tamil script. However, translating them is heavily bottle-necked by physical degradation, tight line spacing, and rare historical vocabulary.

This platform bridges the gap by providing:
1. **Robust Computer Vision Preprocessing:** Standardizes contrast, sharpens characters, and crops bounding bands from damaged organic backgrounds.
2. **High-Accuracy Local OCR:** Leverages a hybrid local machine learning approach (PaddleOCR for spatial block layout detection + a fine-tuned Vision-Encoder-Decoder TrOCR model for character recognition).
3. **Advanced Semantic Translation:** Combines traditional Machine Translation (Google Translate NMT) and Large Language Models (Gemini 2.5 Flash) into a **hybrid translation pipeline** that recovers grammar, context, and archaic registers.
4. **Aesthetic & Professional UI:** A minimalist, premium dark-mode dashboard tailored for researchers, stripping away casual elements for an academic, publication-grade feel.

---

## 2. High-Level Architecture Diagram
The system is divided into a lightweight Next.js static frontend served directly by a high-performance FastAPI backend, storing data in SQLite, and executing machine learning models locally on the CPU or GPU.

```mermaid
graph TD
    %% Frontend Subsystem
    subgraph Frontend [Next.js Static UI]
        UI[React Interface: palm-leaf-interface.tsx]
        UploadPanel[File Dropper / PDF Reader]
        VisualCard[Sample Translation Display]
        ResultView[2-Column: Raw OCR & English]
        HistoryPanel[Historic Results List]
    end

    %% Backend Server
    subgraph Backend [FastAPI Server: app.py]
        Router[API Router: api/routes.py]
        DB[(SQLite Database: database.db)]
        FileStore[(Uploads Directory: uploads/)]
    end

    %% ML Pipelines
    subgraph ML [Local Inference Pipeline]
        CV[CV Processing: preprocessing/image_enhancement.py]
        Seg[Line Segmentation: preprocessing/segmentation.py]
        Paddle[PaddleOCR DBNet: Word Layout Bboxes]
        TrOCR[TrOCR Tamil Transformer: Line OCR]
        Post[Tamil Spell Correction & Clean Up]
    end

    %% External APIs
    subgraph External [Cloud Translation & Reasoning Services]
        Gemini[Gemini 2.5 Flash API]
        GTranslate[Google Cloud NMT API]
    end

    %% Interactions
    UI -->|1. Upload File| Router
    Router -->|Save original| FileStore
    UI -->|2. Trigger Analysis| Router
    Router -->|Send image path| CV
    CV -->|Enhance & segment| Seg
    Seg -->|Crop lines| Paddle
    Paddle -->|Raw line inputs| TrOCR
    TrOCR -->|Recognized Tamil text| Post
    Post -->|Final Raw OCR| Router
    Router -->|3. Perform Translation| Gemini
    Router -->|Validate translation| GTranslate
    Router -->|4. Save Result Record| DB
    Router -->|5. Return JSON payload| UI
```

---

## 3. The Deep Learning & CV Processing Pipeline
Processing tightly-packed, degraded palm leaf inscriptions requires a sequential multi-stage computer vision and deep learning pipeline.

```mermaid
flowchart LR
    Start([Raw Image]) --> Resize[Resize if >20MB]
    Resize --> Enhance[Enhance: CLAHE & Adaptive Threshold]
    Enhance --> Bbox[Text Band Crop]
    Bbox --> Layout[PaddleOCR DBNet Bounding Boxes]
    Layout --> Sorting[Y-coordinate Line Grouping & Sort]
    Sorting --> TrOCR_Inf[TrOCR Tamil Line OCR Inference]
    TrOCR_Inf --> Clean[Postprocess Tamil Script]
    Clean --> NMT[Hybrid Translation Pipeline]
    NMT --> Done([Final JSON Record])
```

### Stage 3.1: Image Enhancement & Preprocessing
*Located in `preprocessing/image_enhancement.py`*
*   **CLAHE (Contrast Limited Adaptive Histogram Equalization):** Balances organic leaf grain and dark physical indentations, boosting character edges without blowing out the highlights.
*   **Adaptive Thresholding:** Binarizes the image using local pixel neighborhoods, isolating the inscribed grooves from the yellow/brown palm leaf background.
*   **Resizing Safeguard:** Limits memory footprint on dense inputs while maintaining structural line thickness.

### Stage 3.2: Spatial Line Segmentation
*Located in `preprocessing/segmentation.py`*
*   **Layout Parser:** Leverages PaddleOCR's DBNet detector to identify coordinate arrays containing text.
*   **Y-Coordinate Sorting & Grouping:** The horizontal bounding boxes are sorted by their visual baseline coordinates. Elements overlapping on the vertical plane are grouped together into single horizontal lines to guarantee the natural reading flow of the Tamil manuscript is preserved.

### Stage 3.3: OCR Character Recognition
*Located in `models/trocr_model.py`*
*   **Line-Level Model:** Utilizes `sabaridsnfuji/Tamil_Offline_Handwritten_OCR` (a fine-tuned Hugging Face Vision-Encoder-Decoder Transformer model).
*   **Inference:** Slices the preprocessed image along the sorted spatial line coordinates, passes each slice through the TrOCR encoder-decoder, and merges the text back into a complete paragraph structure.

### Stage 3.4: Hybrid Translation Engine
*Located in `models/translation_model.py`*
*   **Google Translate (NMT):** Decodes direct, word-for-word grammatical mappings.
*   **Gemini 2.5 Flash:** Ingests the raw OCR, corrects missing structural elements, and conducts **historical context translation**. This translates archaic Tamil registers into fluent English academic prose, reconstructing missing line pieces due to leaf cracking or woodworms.
*   **Hybrid Provider Fallback:** Employs Gemini as the primary semantic engine with a seamless fallback to Google Cloud NMT in case of quota limits or service interruptions.

---

## 4. Stability, Threading & Concurrency Model
During early deployment, concurrent user requests caused Python virtual environments to freeze or crash without returning errors. Two primary optimizations resolved these backend bottlenecks:

### 4.1. Preventing C++-Level OpenMP Threading Deadlocks
*Located in `app.py`*
*   **The Conflict:** PyTorch (powering TrOCR) and PaddlePaddle (powering PaddleOCR) both load underlying compiled C++ engines that attempt to manage CPU threads using OpenMP. When run concurrently under FastAPI, they contested the CPU resources, creating a C++ deadlock.
*   **The Solution:** Enforced thread environment variables directly at startup before any external ML packages are initialized:
    ```python
    import os
    os.environ["OMP_NUM_THREADS"] = "1"
    os.environ["MKL_NUM_THREADS"] = "1"
    os.environ["PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION"] = "python"
    ```
    This forces both engines to utilize a predictable single-thread CPU allocation per inference process, eliminating resource thrashing.

### 4.2. Offloading Heavy Inference to the FastAPI Threadpool
*Located in `api/routes.py`*
*   **The Conflict:** The `/process` route was originally defined as an asynchronous function (`async def`). Because machine learning inference is highly CPU-bound, executing it in an `async` handler blocked the main single-threaded Python event loop, causing the server to ignore concurrent upload requests.
*   **The Solution:** Converted `/process` to a synchronous handler (`def`):
    ```python
    @router.post("/process", summary="Run OCR + translation pipeline")
    def process_image(file_path: str = Body(..., embed=True), db: Session = Depends(get_db)):
        # Heavy ML execution here ...
    ```
    FastAPI automatically detects the synchronous signature and runs the handler in its built-in external thread pool (`anyio` worker pool). This frees the main event loop to immediately handle other API network and upload tasks.

---

## 5. Database Schema & Data Models
Data persistence is handled via a SQLite engine managed by SQLAlchemy. 

### `results` Table Schema
*Located in `database/models.py`*

| Column Name | SQLAlchemy Type | Purpose |
| :--- | :--- | :--- |
| `id` | `Integer (PK, Index)` | Auto-incrementing primary key. |
| `image_filename` | `String (Nullable=False)`| Path to the processed image file in `/uploads`. |
| `raw_ocr_text` | `Text` | The consolidated raw Tamil text recognized by TrOCR. |
| `cleaned_tamil_text` | `Text` | Place-holder for post-processed/spell-corrected Tamil text. |
| `english_translation`| `Text` | The final translated English text. |
| `ocr_confidence` | `Float` | Spatial/Character recognition confidence score. |
| `translation_confidence` | `Float` | Language alignment probability. |
| `translation_provider` | `String` | Indicator of provider (`hybrid`, `gemini`, `google_cloud`). |
| `timestamp` | `DateTime` | UTC completion date (default: `datetime.utcnow`). |

---

## 6. Frontend UI/UX Design System
The frontend is a static Next.js Single Page Application served by the FastAPI backend static directory.

### Visual Design Tokens
*   **Palette:** Deep Charcoal (`#09090b`), Sleek Dark Slate (`#18181b`), Neon Purple (`#a78bfa`), Soft Cyan (`#38bdf8`), and Mint Green (`#4ade80`).
*   **Typography:** Outfit & Noto Sans Tamil from Google Fonts.
*   **Aesthetic Principle:** Academic, publication-grade dark mode using glassmorphism borders (`rgba(255,255,255,0.06)`), heavy backdrop-blur filters, and smooth micro-animations.

### Key Layout Features
1. **Interactive Hero Visual:** Displays a live mockup of a Tamil palm-leaf inscription translating into English inside a macOS-style code window, demonstrating the capability immediately.
2. **Simplified Two-Column Workflow:** Displays the analysis output in an intuitive side-by-side view:
   *   **Column 1:** Raw OCR Tamil manuscript output with instant click-to-clipboard functionality.
   *   **Column 2:** Academic English translation with confidence indicators.
3. **Historical Run Tracker:** A chronological table at the bottom tracking past processing sessions. Users can review details in a comparative modal or delete records.

---

## 7. Environment Variables Guide
Configure these keys inside your root `.env` file to customize pipeline behaviors:

```ini
# Protobuf compatibility (forces Python implementation for PaddlePaddle)
PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION=python

# Models Configurations
TROCR_MODEL=sabaridsnfuji/Tamil_Offline_Handwritten_OCR
TRANSLATION_MODEL=facebook/nllb-200-1.3B

# Translation Engine Settings
# Options: hybrid, gemini, google_cloud
TRANSLATION_PROVIDER=hybrid
GEMINI_MODEL=gemini-2.5-flash
GEMINI_API_KEY=your_gemini_api_key_here

# Google Cloud Translate Credentials
GOOGLE_TRANSLATE_API_KEY=your_google_translate_key_here
GOOGLE_APPLICATION_CREDENTIALS=relative/or/absolute/path/to/key.json
GOOGLE_CLOUD_PROJECT_ID=your_gcp_project_id
GOOGLE_CLOUD_LOCATION=global

# Operations
MAX_UPLOAD_MB=20
```

---

## 8. Directory Structure
```text
antigravity-palmleaf/
├── api/                       # API Endpoints
│   ├── __init__.py
│   ├── routes.py              # Main routes (/upload, /process, /history)
│   └── schemas.py             # FastAPI Pydantic Models
├── database/                  # Database Layer
│   ├── __init__.py
│   ├── db.py                  # SQLAlchemy Session setup
│   └── models.py              # ProcessingResult SQLAlchemy model
├── models/                    # AI Inference Engines
│   ├── __init__.py
│   ├── paddleocr_model.py     # PaddleOCR DBNet initializer
│   ├── translation_model.py   # Google Translate & Gemini API client
│   └── trocr_model.py         # TrOCR Hugging Face PyTorch pipeline
├── preprocessing/             # Image Enhancement
│   ├── __init__.py
│   ├── image_enhancement.py   # CLAHE, Binarization, Contrast correction
│   └── segmentation.py        # Text band layout coordinates
├── postprocessing/            # Postprocessing Scripts
│   ├── __init__.py
│   └── tamil_correction.py    # Text correction routines
├── static/                    # Rebuilt Static Next.js Assets (Served by FastAPI)
├── uploads/                   # User uploaded images and PDFs
├── Frontend/                  # Next.js Source Code
│   ├── src/
│   │   ├── app/
│   │   │   ├── layout.tsx     # Global Document Wrapper
│   │   │   ├── page.tsx       # Landing view
│   │   │   └── style.css      # Custom Dark-Mode Stylesheet
│   │   └── components/ui/
│   │       └── palm-leaf-interface.tsx # Core SPA User Interface
│   ├── package.json
│   └── tsconfig.json
├── .env                       # Environment Secret Key configuration
├── .gitignore                 # Safe-push repository file exclusions
├── app.py                     # Main FastAPI Entrypoint
├── requirements.txt           # Main python dependency manifest
└── ARCHITECTURE.md            # This System Architecture Document
```

---
*Document compiled and maintained by the Palm Leaf Translation engineering team.*
