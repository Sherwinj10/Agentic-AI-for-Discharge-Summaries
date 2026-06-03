"""
Configuration and constants for the Agentic Discharge Summary system.
"""
import os
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# ─── Paths ───────────────────────────────────────────────────────────────────
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
DATA_DIR = PROJECT_ROOT / "data"
OUTPUT_DIR = PROJECT_ROOT / "output"
SRC_DIR = PROJECT_ROOT / "src"

# ─── Gemini API ──────────────────────────────────────────────────────────────
# We now support a pool of API keys for Fallback Rotation!
# We look for GEMINI_API_KEY, GEMINI_API_KEY_2, GEMINI_API_KEY_3, etc.
from dotenv import dotenv_values
env_config = dotenv_values()
GEMINI_API_KEYS = []
for k, v in env_config.items():
    if k.startswith("GEMINI_API_KEY") and v and v.strip():
        GEMINI_API_KEYS.append(v.strip())

# Default to empty string if somehow nothing was found, validation will catch it
GEMINI_API_KEY = GEMINI_API_KEYS[0] if GEMINI_API_KEYS else ""

GEMINI_MODEL = "gemini-2.5-flash"           # Reverted to 2.0-flash for the 1500 limit!
GEMINI_VISION_MODEL = "gemini-2.5-flash"    # Same model handles vision

# ─── Rate Limiting (Free Tier) ───────────────────────────────────────────────
# Gemini free tier: 15 RPM, 1M TPM, 1500 RPD
MAX_REQUESTS_PER_MINUTE = 10   # Stay under 15 RPM
REQUEST_DELAY_SECONDS = 6.5    # Increased to 6.5s to ensure we never hit 15 RPM
MAX_RETRIES = 6
RETRY_DELAY_SECONDS = 20

# ─── Agent Configuration ─────────────────────────────────────────────────────
MAX_AGENT_STEPS = 25           # Safety cap on reasoning loops
PAGES_PER_BATCH = 5            # Process PDF pages in batches to save tokens

# ─── OCR Strategy ────────────────────────────────────────────────────────────
# Using Gemini Vision for OCR since tesseract is not installed.
# This gives much better results on handwritten text anyway.
# To save tokens, we'll:
#   1. Only process pages we actually need (not blank/duplicate pages)
#   2. Send images at reduced resolution where possible
#   3. Cache OCR results to avoid re-processing
OCR_IMAGE_MAX_WIDTH = 1200     # Resize images before sending to Gemini Vision
OCR_CACHE_DIR = PROJECT_ROOT / ".ocr_cache"

# ─── Document Types ──────────────────────────────────────────────────────────
DOCUMENT_TYPES = [
    "discharge_summary",
    "admission_form",
    "er_observation_chart",
    "progress_notes",
    "doctor_orders",
    "nursing_assessment",
    "lab_report",
    "consultation_sheet",
    "medication_chart",
    "vital_signs_chart",
    "consent_form",
    "investigation_report",
    "graphic_tpr_chart",
    "other",
]

# ─── Discharge Summary Sections ──────────────────────────────────────────────
DISCHARGE_SUMMARY_SECTIONS = [
    "patient_demographics",
    "admission_details",
    "presenting_complaints",
    "history_of_present_illness",
    "past_medical_history",
    "examination_findings",
    "investigations",
    "diagnosis",
    "treatment_given",
    "condition_at_discharge",
    "discharge_medications",
    "follow_up_instructions",
]

# ─── Validation ──────────────────────────────────────────────────────────────
def validate_config():
    """Check that required config values are set."""
    issues = []
    if not GEMINI_API_KEY:
        issues.append("GEMINI_API_KEY not set. Copy .env.example to .env and add your key.")
    if issues:
        print("⚠️  Configuration Issues:")
        for issue in issues:
            print(f"   → {issue}")
        return False
    return True
