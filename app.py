import os
# Fix: OpenMP deadlock between PyTorch and PaddlePaddle
os.environ["OMP_NUM_THREADS"] = "1"
os.environ["MKL_NUM_THREADS"] = "1"

# Fix: protobuf v5+ breaks PaddleOCR's generated _pb2.py files.
# Must be set BEFORE paddle/paddleocr is imported.
os.environ.setdefault("PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION", "python")

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pathlib import Path
from api.routes import router
from database.db import engine, Base, ensure_results_schema
import logging

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)

# Create all DB tables on startup
Base.metadata.create_all(bind=engine)
ensure_results_schema()

# Ensure required directories exist
Path("uploads").mkdir(exist_ok=True)
Path("outputs").mkdir(exist_ok=True)
Path("static").mkdir(exist_ok=True)

app = FastAPI(
    title="Antigravity Palm Leaf OCR API",
    description=(
        "TrOCR + IndicTrans2 pipeline for Tamil palm leaf inscriptions. "
        "Upload an image, run OCR, get the Tamil text and English translation."
    ),
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

# Allow all origins for local development — tighten in production
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register all API routes
app.include_router(router, prefix="/api")

# Mount the frontend static files at root (after API routes)
app.mount("/", StaticFiles(directory="static", html=True), name="static")
