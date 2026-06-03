# 🏥 DScribe Agentic Discharge Summary System — Complete Reference Guide

> **Purpose of this document**: This is a full backup of everything we planned, built, and learned while building this project. If the chat is deleted, this file has everything you need to understand, run, modify, and present the system.

---

## Table of Contents

1. [The Assignment](#1-the-assignment)
2. [What We Built](#2-what-we-built)
3. [The Patient Data (PDF)](#3-the-patient-data-pdf)
4. [Architecture Overview](#4-architecture-overview)
5. [The ReAct Agent Loop — How It Works](#5-the-react-agent-loop--how-it-works)
6. [Project Structure & Every File Explained](#6-project-structure--every-file-explained)
7. [Module Deep Dives](#7-module-deep-dives)
8. [Part 2: The Learning Loop](#8-part-2-the-learning-loop)
9. [How to Run](#9-how-to-run)
10. [Key Design Decisions & Why](#10-key-design-decisions--why)
11. [What to Say in the Video Demo](#11-what-to-say-in-the-video-demo)
12. [Troubleshooting](#12-troubleshooting)

---

## 1. The Assignment

### Company
**Unriddle Technologies Private Limited** — a healthtech startup building **DScribe**, India's most intuitive paperless IPD (In-Patient Department) system. They digitize hospital records for hospitals across Karnataka.

### Role
**Associate AI Engineer** (LLMs | Agentic AI | Voice AI | RAG/Agentic RAG | OCR | Production Integration)

### What They Asked Us To Build

**Part 1 — Agentic Discharge Summary Generation:**
- Given scanned patient source-note PDFs (handwritten + printed), build an **agentic AI system** that:
  - Reads/OCRs the scanned documents
  - Extracts clinical data (demographics, vitals, labs, medications, diagnoses)
  - Generates a structured, clinically safe **discharge summary**
  - Includes: medication reconciliation, drug interaction checking, conflict detection, no-fabrication guardrails
  - Full observability (step-by-step trace of agent reasoning)

**Part 2 — Learning from Simulated Edits:**
- Build a feedback loop where:
  - A simulated doctor reviews and edits the AI-generated summary
  - The system learns from those corrections
  - Re-generates improved summaries
  - Shows measurable improvement over iterations (edit distance decreasing, quality score increasing)

**Deliverables:**
- Working code (GitHub repo)
- 1-2 page writeup (README)
- Video demo (2-5 min screen recording)

---

## 2. What We Built

A **from-scratch agentic AI system** (no frameworks like LangChain/CrewAI — built with raw Python + Gemini API) that:

### Part 1: The Agent Pipeline
```
Scanned PDF → Extract Images → Classify Pages → OCR (Gemini Vision) → Extract Structured Data → 
Safety Checks (conflicts, drug interactions, med reconciliation) → Generate Discharge Summary → 
Verify No Fabrication → Save Outputs
```

### Part 2: The Learning Loop
```
Generate Summary → Simulated Doctor Reviews → Records Corrections → 
Injects Learned Patterns → Re-generates → Measures Improvement → Repeat
```

### Key Features
| Feature | What It Does | Why It Matters |
|---------|-------------|----------------|
| **Gemini Vision OCR** | Reads scanned/handwritten medical documents | No Tesseract needed; handles handwriting |
| **Smart Page Selection** | Only processes pages with useful data | Saves API calls on free tier |
| **Response Caching** | Caches every API response | Never re-processes the same page twice |
| **Rate Limiting** | ~13 requests/min with auto-wait | Stays within Gemini free tier limits |
| **Document Classification** | Identifies doc type (lab, admission, etc.) | Knows what data to extract from each page |
| **Structured Extraction** | Pulls vitals, labs, meds into JSON | Makes data machine-readable |
| **Drug Interaction Check** | Flags dangerous drug combinations | Clinical safety |
| **Medication Reconciliation** | Compares admission vs discharge meds | Required for real discharge summaries |
| **Conflict Detection** | Finds contradictions across notes | E.g., different diagnoses in different notes |
| **No-Fabrication Guard** | Verifies every claim has a source | AI must not invent medical facts |
| **Step Trace Logging** | Records every Thought→Action→Observation | Full observability for debugging |
| **Correction Memory** | Stores patterns from doctor edits | Enables learning across iterations |
| **Improvement Metrics** | Edit distance, quality scores | Proves the system actually improves |

---

## 3. The Patient Data (PDF)

### File: `patient 2 (1).pdf` → copied to `data/patient_2/patient_2.pdf`
- **71 pages**, all scanned images (no embedded text layer)
- **Single patient** encounter (one hospital stay)
- Mix of **printed** (lab reports, forms) and **handwritten** (doctor notes, prescriptions) content

### Document Map (What's on Each Page)

| Pages (approx) | Document Type | Content | Printed/Handwritten |
|----------------|--------------|---------|---------------------|
| 1-2 | **Discharge Summary** (already typed!) | Medications table, condition at discharge, follow-up instructions | Printed |
| 3-4 | **ER Observation Chart** | Vitals, diagnosis (DKA), triage (Yellow), IV cannulation, meds given (Inj PAN, Inj EMESET), admitted to SDICU | Mix (printed form, handwritten values) |
| 5 | **Admission Form** | Patient demographics, next of kin | Mix |
| ~10 | **Nursing Assessment** | Clinical observations, nursing care plan | Handwritten |
| ~20 | **Doctor's Orders / Progress Notes** | Treatment plan, clinical decisions | Handwritten |
| ~30 | **Lab Reports** | Biochemistry (liver function, kidney function, electrolytes) | Printed |
| ~40 | **Lab Reports** | Serum creatinine (1.04 mg/dL), CBC/Haematology (Hb 10.7, WBC 11560, Platelets 1.60 lakhs) | Printed |
| ~50 | **Consultation Sheet** | 2D Echo findings (LVEF 60%, sinus tachycardia, normal LV function, trivial AR/MR, no PAH) | Handwritten |
| ~60 | **Graphic TPR Chart** | Temperature/Pulse/Respiration trend graph, dates 28/2/26 to 2/3/26, fever spike noted | Mix (printed grid, handwritten data) |
| ~70 | **Medication/Nursing Records** | More clinical notes | Handwritten |

### Critical Insight
**Pages 1-2 already contain a typed discharge summary!** This is our **ground truth** — we can compare our AI-generated summary against it to validate accuracy. The agent is told to **skip pages 1-2** (they're the output we're trying to generate) and only process pages 3-71 (the source notes).

### Clinical Summary of This Patient
- **Diagnosis**: DKA (Diabetic Ketoacidosis) — this is a serious diabetic emergency
- **Admission**: Via ER, Yellow triage, admitted to SDICU
- **Key findings**: High blood sugar (443 mg/dl), tachycardia (HR 116), BP 87/50 (low), fever spike during stay
- **Investigations**: USG showed Grade-I fatty liver, possible colitis. Labs showed elevated WBC. 2D Echo normal (LVEF 60%)
- **Treatment**: IV fluids (NS), IV antibiotics, IV PPIs, IV antiemetics
- **Discharge**: Hemodynamically stable, discharged at request (attenders not willing to stay)
- **Discharge Meds**: 8 medications (Raciper/Pantoprazole, Emeset/Ondansetron, Oflox TZ, M Strong, Zedott, Entro, Meftal Spas, Lopiramide/Loperamide)
- **Follow-up**: Review on 09.03.2026, urine culture pending, watch for fever/loose stools/vomiting

---

## 4. Architecture Overview

### High-Level Flow

```
                    ┌─────────────────────────────┐
                    │         main.py              │
                    │   (Entry point — CLI args)   │
                    └──────────┬──────────────────┘
                               │
                    ┌──────────▼──────────────────┐
                    │     Orchestrator             │
                    │  (The ReAct Agent Loop)      │
                    │  src/agent/orchestrator.py   │
                    └──────────┬──────────────────┘
                               │
          ┌────────────────────┼────────────────────┐
          │                    │                     │
    ┌─────▼──────┐     ┌──────▼───────┐     ┌──────▼───────┐
    │   Tools    │     │  Guardrails  │     │     LLM      │
    │            │     │              │     │              │
    │ - PDF      │     │ - No Fabr.   │     │ - Gemini     │
    │   Extractor│     │ - Conflict   │     │   Client     │
    │ - Doc      │     │   Detector   │     │ - Rate Limit │
    │   Classify │     │              │     │ - Cache      │
    │ - Drug     │     └──────────────┘     │ - Retry      │
    │   Interact │                          └──────────────┘
    │ - Med      │
    │   Reconcile│
    └────────────┘
          │
    ┌─────▼──────┐     ┌──────────────┐     ┌──────────────┐
    │ Agent State│     │ Trace Logger │     │   Prompts    │
    │ (Memory)   │     │ (Observ.)    │     │ (All LLM     │
    │            │     │              │     │  prompts)    │
    └────────────┘     └──────────────┘     └──────────────┘
```

### Part 2: Learning Loop

```
    ┌─────────────┐     ┌──────────────┐     ┌──────────────┐
    │  Generate   │────▶│  Simulated   │────▶│  Correction  │
    │  Summary    │     │  Doctor      │     │  Memory      │
    │             │     │  Review      │     │  (stores     │
    │             │     │              │     │   patterns)  │
    └─────────────┘     └──────────────┘     └──────┬───────┘
          ▲                                         │
          │              ┌──────────────┐           │
          └──────────────│   Metrics    │◀──────────┘
           (inject       │  (edit dist, │
            patterns)    │   quality)   │
                         └──────────────┘
```

---

## 5. The ReAct Agent Loop — How It Works

### What is ReAct?
**ReAct = Reason + Act**. It's an AI agent pattern where the model:
1. **Reasons** about what to do next (Thought)
2. **Acts** by calling a tool (Action)
3. **Observes** the result (Observation)
4. Repeats until the task is done

This is different from a fixed pipeline — the agent **dynamically decides** its next step based on what it has learned so far.

### Our Agent's Step-by-Step Process

```
Step 1: EXTRACT — Convert PDF pages to images using PyMuPDF
         ↓
Step 2: CLASSIFY — Identify what type each page is (admission form? lab report?)
         ↓         Uses strategic sampling (not all 71 pages — saves API calls)
         ↓
Step 3: OCR — Run Gemini Vision on key pages to extract text
         ↓     Skips pages 1-2 (ground truth) and blank pages
         ↓
Step 4: EXTRACT DATA — Pull structured info from OCR text
         ↓              Demographics, vitals, labs, medications → JSON
         ↓
Step 5: SAFETY CHECKS — Run clinical guardrails
         ↓   5a: Conflict detection (contradictions across documents)
         ↓   5b: Drug interaction check (dangerous med combinations)
         ↓   5c: Medication reconciliation (admission vs discharge meds)
         ↓
Step 6: GENERATE — Create the discharge summary from all accumulated data
         ↓
Step 7: VERIFY — Check that nothing was fabricated (no-fabrication guard)
         ↓
Step 8: SAVE — Write summary, trace, and extracted data to files
```

### Tools the Agent Can Use

| Tool | File | What It Does |
|------|------|-------------|
| `extract_pdf_pages` | `pdf_extractor.py` | Converts PDF → images, runs OCR via Gemini Vision |
| `classify_document` | `document_classifier.py` | Identifies document type from OCR text |
| `check_drug_interactions` | `drug_interaction.py` | Mock drug-drug interaction database |
| `reconcile_medications` | `med_reconciliation.py` | Compares admission vs discharge medications |
| `detect_conflicts` | `conflict_detector.py` | Finds contradictions across different notes |
| `verify_no_fabrication` | `no_fabrication.py` | Ensures every claim has a source document |

---

## 6. Project Structure & Every File Explained

```
Unriddle/
├── main.py                          # 🚀 Entry point for Part 1 (run the agent)
├── run_learning.py                  # 🎓 Entry point for Part 2 (learning loop)
├── requirements.txt                 # 📦 Python dependencies
├── .env.example                     # 🔑 Template for API key
├── .env                             # 🔑 YOUR actual API key (create this!)
│
├── data/
│   └── patient_2/
│       └── patient_2.pdf            # 📄 The 71-page scanned PDF
│
├── output/                          # 📂 All generated outputs go here
│   └── patient_2/
│       ├── discharge_summary.md     # The AI-generated discharge summary
│       ├── extracted_data.json      # All structured clinical data
│       ├── step_trace.json          # Full agent reasoning trace
│       ├── pages/                   # Extracted page images
│       ├── learning_report.txt      # Part 2: improvement metrics
│       ├── learning_metrics.json    # Part 2: detailed metrics per iteration
│       ├── correction_memory.json   # Part 2: stored correction patterns
│       ├── iteration_1/            # Part 2: outputs from each iteration
│       ├── iteration_2/
│       └── iteration_3/
│
├── src/
│   ├── __init__.py
│   │
│   ├── agent/                       # 🧠 The Agent Core
│   │   ├── __init__.py
│   │   ├── orchestrator.py          # THE MAIN FILE — ReAct agent loop
│   │   ├── state.py                 # Agent's working memory (dataclass)
│   │   └── prompts.py               # All LLM prompts in one place
│   │
│   ├── tools/                       # 🔧 Agent Tools
│   │   ├── __init__.py
│   │   ├── pdf_extractor.py         # PDF → images → OCR (Gemini Vision)
│   │   ├── document_classifier.py   # Classify document types
│   │   ├── drug_interaction.py      # Mock drug interaction checker
│   │   └── med_reconciliation.py    # Compare admission vs discharge meds
│   │
│   ├── guardrails/                  # 🛡️ Safety Guardrails
│   │   ├── __init__.py
│   │   ├── no_fabrication.py        # Verify claims against sources
│   │   └── conflict_detector.py     # Find contradictions across notes
│   │
│   ├── llm/                         # 🤖 LLM Client
│   │   ├── __init__.py
│   │   └── gemini_client.py         # Gemini API wrapper (retry, cache, rate limit)
│   │
│   ├── learning/                    # 🎓 Part 2: Learning System
│   │   ├── __init__.py
│   │   ├── simulated_reviewer.py    # Simulated doctor editing summaries
│   │   ├── correction_memory.py     # Store & retrieve correction patterns
│   │   └── metrics.py               # Edit distance & improvement tracking
│   │
│   └── utils/                       # 🛠️ Utilities
│       ├── __init__.py
│       ├── config.py                # All configuration & constants
│       └── trace_logger.py          # Step-by-step observability logging
│
├── .ocr_cache/                      # 💾 Cached API responses (auto-created)
├── pdf_pages_sample/                # 📸 Sample pages we extracted during analysis
├── analyze_pdf.py                   # 🔍 Script we used to analyze the PDF
└── peek_pdf.py                      # 🔍 Script we used to peek at PDF metadata
```

---

## 7. Module Deep Dives

### 7.1 Gemini Client (`src/llm/gemini_client.py`)

This is the wrapper around Google's Gemini API. Key features:

- **Rate Limiting**: Waits ~4.5 seconds between requests (stays under 15 RPM free tier limit)
- **Retry Logic**: Retries up to 3 times with exponential backoff on rate limit errors (429)
- **Response Caching**: Every API response is saved to `.ocr_cache/` as a JSON file (MD5 hash of the prompt). If you run the system again, it won't re-call the API for the same prompt.
- **Image Resizing**: Before sending images to Gemini Vision, resizes to max 1200px width to save tokens.
- **Two modes**: `generate()` for text-only, `generate_with_image()` for vision/OCR.

**Why this matters**: On the free tier, you get 15 requests/minute and 1500 requests/day. The caching and rate limiting ensure you never hit limits even during development.

### 7.2 PDF Extractor (`src/tools/pdf_extractor.py`)

Converts the scanned PDF into usable text:

1. **PyMuPDF (`fitz`)** extracts each page as a PNG image — no system dependencies needed (unlike `pdf2image` which needs `poppler`)
2. **Classify first, OCR later**: Quick classification call identifies blank/useless pages → skips them → saves API calls
3. **Full OCR via Gemini Vision**: Sends page images with a detailed medical OCR prompt that handles:
   - Handwritten text → `[ILLEGIBLE]` for unreadable parts
   - Tables → markdown table format
   - Checkboxes → `[✓]` or `[ ]`
   - All numbers/dates preserved exactly

**The OCR prompt** is carefully designed to:
- Output a `[DOC_TYPE: ...]` tag on the first line (auto-classification)
- Preserve document structure (headings, tables, sections)
- Handle medical abbreviations (BP, HR, GCS, SpO2)

### 7.3 Agent State (`src/agent/state.py`)

A Python `dataclass` that holds everything the agent has learned:

```python
@dataclass
class AgentState:
    patient_demographics: dict      # Name, age, MRN, etc.
    vital_signs: list[dict]         # All vital readings with timestamps
    lab_results: list[dict]         # Test name, value, unit, reference range
    medications_admission: list     # Meds at admission
    medications_discharge: list     # Meds at discharge
    diagnoses: list[str]            # DKA, etc.
    clinical_notes: list[dict]      # Progress notes, consultations
    generated_sections: dict        # The final summary sections
    conflicts: list[dict]           # Contradictions found
    # ... and more
```

### 7.4 Prompts (`src/agent/prompts.py`)

All LLM prompts centralized in one file. Includes:

- **System prompt**: Safety rules (never fabricate, always cite sources, mark missing data)
- **Summary generation prompt**: Full discharge summary template with all required sections
- **Data extraction prompts**: Separate prompts for demographics, vitals, labs, medications — each returns structured JSON
- **Section generation prompt**: Alternative approach to generate summary section-by-section

### 7.5 Drug Interaction Checker (`src/tools/drug_interaction.py`)

A **mock** drug interaction database (in production, you'd connect to DrugBank or RxNorm). It:

- Maps brand names to generic names (e.g., "Raciper" → "pantoprazole", "Emeset" → "ondansetron")
- Checks all medication pairs against known interactions
- Already found a real interaction in our patient's data: **Ofloxacin ↔ Loperamide** (loperamide may be contraindicated in infectious diarrhea — the patient has possible colitis!)

### 7.6 No-Fabrication Guardrail (`src/guardrails/no_fabrication.py`)

The most important safety feature. After the summary is generated, it:

1. Takes the summary + all source documents
2. Asks Gemini to verify EVERY claim against sources
3. Categorizes claims as: **verified** (has source), **inferred** (reasonable clinical inference), or **unsupported** (fabricated!)
4. Produces a `fabrication_risk_score` (0.0 = safe, 1.0 = dangerous)
5. Lists any **missing required data**

### 7.7 Orchestrator (`src/agent/orchestrator.py`)

**This is the main file — the brain of the system.** It:

1. Initializes all tools and guardrails
2. Runs the 8-step agent pipeline
3. Uses `_get_strategic_pages()` to smartly sample pages (first 5, every 5th, last 3) instead of classifying all 71
4. Skips pages 1-2 (the existing discharge summary — our ground truth)
5. Coordinates all tools and accumulates data in `AgentState`
6. Logs every step to `TraceLogger` for observability
7. Handles errors gracefully (doesn't crash if one page fails)

---

## 8. Part 2: The Learning Loop

### How It Works

```
Iteration 1:
  → Generate discharge summary (from the full agent pipeline)
  → Simulated doctor reviews it, makes 10+ edits
  → Store corrections in CorrectionMemory
  → Measure: edit distance = X, quality = Y/10

Iteration 2:
  → Inject learned patterns from CorrectionMemory into the prompt
  → Re-generate summary (should be better this time)
  → Doctor reviews again, makes fewer edits
  → Measure: edit distance < X, quality > Y/10

Iteration 3:
  → More patterns injected
  → Re-generate (even better)
  → Doctor makes even fewer edits
  → Measure: improvement confirmed!
```

### Key Components

**Simulated Reviewer** (`simulated_reviewer.py`):
- Acts as a doctor with a hidden "editing policy"
- Makes specific types of corrections: add missing details, fix terminology, remove fabrications, restructure sections
- Returns both the edited summary AND a structured list of changes with reasons

**Correction Memory** (`correction_memory.py`):
- Stores every correction the doctor made
- Identifies **recurring patterns** (e.g., "the AI always forgets to include GCS" → pattern)
- Generates a **prompt insert** that gets injected into future generation prompts
- This is how the system "learns" — it's essentially in-context learning with accumulated correction examples

**Metrics** (`metrics.py`):
- **Levenshtein edit distance**: How many character-level changes were needed
- **Normalized edit distance**: 0.0 (identical) to 1.0 (completely different)
- **Quality score**: Doctor's 1-10 rating
- **Improvement report**: Shows the curve across iterations in a table

### Expected Output

```
  Iter | Edit Dist (norm) | Edits | Quality | Similarity
  -----+------------------+-------+---------+-----------
     1 |           0.3500 |    12 |     5.0 |   65.00%
     2 |           0.2100 |     7 |     7.0 |   79.00%
     3 |           0.1200 |     4 |     8.5 |   88.00%
  
  Improvement (first → last):
    Edit Distance:  +0.2300 (↓ improved)
    Quality Score:  +3.5 (↑ improved)
    Similarity:     +23.00% (↑ improved)
```

---

## 9. How to Run

### Prerequisites
- Python 3.10+
- Gemini API key (free): https://aistudio.google.com/app/apikey

### Setup

```bash
# 1. Navigate to project
cd /Users/sherwinj/VSCode/Unriddle

# 2. Install dependencies (already done, but just in case)
pip install -r requirements.txt

# 3. Set up your API key
echo "GEMINI_API_KEY=your_actual_api_key_here" > .env
```

### Run Part 1: Generate Discharge Summary

```bash
python main.py
```

This will:
- Process the patient_2 PDF
- Extract, classify, OCR pages
- Run safety checks
- Generate the discharge summary
- Save everything to `output/patient_2/`

Expected output files:
- `output/patient_2/discharge_summary.md` — The generated summary
- `output/patient_2/extracted_data.json` — All structured clinical data
- `output/patient_2/step_trace.json` — Full agent trace

### Run Part 2: Learning Loop

```bash
python run_learning.py --iterations 3
```

This will:
- Use the summary from Part 1 (or run Part 1 first if needed)
- Run 3 iterations of: generate → review → learn → re-generate
- Save iteration outputs and improvement metrics
- Print the improvement report

### Command Options

```bash
# Part 1
python main.py --patient patient_2              # Specify patient
python main.py --pdf /path/to/custom.pdf        # Use custom PDF
python main.py --output /custom/output/dir      # Custom output dir

# Part 2
python run_learning.py --patient patient_2 --iterations 5
```

### API Call Budget

With the free tier (1500 requests/day), here's approximately how many calls each run uses:

| Step | Approximate API Calls |
|------|----------------------|
| Page classification (~20 pages sampled) | ~20 |
| Full OCR (~15 useful pages) | ~15 |
| Structured data extraction | ~10 |
| Conflict detection | ~1 |
| Med reconciliation | ~1 |
| Summary generation | ~1 |
| Fabrication verification | ~1 |
| **Part 1 Total** | **~50** |
| Learning loop (per iteration) | ~2-3 |
| **Part 2 (3 iterations)** | **~9** |
| **Grand Total** | **~60 calls** |

And with caching, running it again costs **0 calls** (everything is cached).

---

## 10. Key Design Decisions & Why

### Why Gemini Vision instead of Tesseract for OCR?
- **Tesseract isn't installed** on the system (and requires system-level `brew install`)
- Gemini Vision handles **handwritten text** much better than Tesseract
- Since we're already using Gemini for everything else, it's simpler
- **Trade-off**: Uses more API calls, but caching mitigates this

### Why no LangChain/CrewAI/AutoGen?
- The assignment says "from-scratch agent loops preferred"
- Shows deeper understanding of how agents work
- No unnecessary dependencies
- Total control over rate limiting and caching
- **Much more impressive** in an interview — you can explain every line of code

### Why skip pages 1-2?
- Pages 1-2 already contain a typed discharge summary (the hospital's version)
- Our job is to generate a summary from the **source notes** (pages 3-71)
- Pages 1-2 serve as **ground truth** for validation

### Why strategic page sampling?
- 71 pages × 2 API calls each = 142 calls just for classification
- Instead, we sample: first 5 + every 5th + last 3 = ~20 pages
- This catches all document types without wasting calls

### Why response caching?
- During development, you'll run the system many times
- Without caching, each run costs ~50 API calls
- With caching, subsequent runs cost 0 calls
- Cached in `.ocr_cache/` as JSON files keyed by MD5 hash of the prompt

### Why a mock drug interaction database?
- Real drug databases (DrugBank, RxNorm) require paid subscriptions or complex setup
- The mock database has interactions relevant to **this patient's actual medications**
- Shows the architecture; in production, swap in a real API

---

## 11. What to Say in the Video Demo

### Script Outline (2-5 minutes)

**Opening (30s):**
"Hi, I'm Sherwin. I built an agentic AI system for DScribe that automatically generates clinically safe discharge summaries from scanned patient records. Let me walk you through it."

**Show the PDF (30s):**
"Here's our input — a 71-page scanned PDF of a patient admitted with DKA. It contains handwritten notes, printed lab reports, ER charts, and more."

**Run Part 1 (60s):**
"Let's run the agent. `python main.py`"
- Show the console output as it processes each step
- Highlight: "Notice how it skips blank pages and only OCRs useful ones — saving API calls"
- Show the generated discharge summary
- Show the step trace: "Here's the full reasoning chain"

**Show Safety Features (45s):**
- Open `extracted_data.json`
- Show drug interaction found: "The system caught that Ofloxacin and Loperamide may be contraindicated together"
- Show the no-fabrication check: "Every claim is verified against source documents"

**Run Part 2 (45s):**
"Now Part 2 — the learning loop. `python run_learning.py`"
- Show the improvement table
- "Edit distance decreasing, quality scores increasing — the system is learning"

**Architecture (30s):**
- Briefly show the project structure
- "Built from scratch — no LangChain or frameworks. Pure Python + Gemini API."
- "Full observability with step traces, response caching, rate limiting for free tier"

**Closing (15s):**
"This system demonstrates production-grade thinking: clinical safety guardrails, medication reconciliation, conflict detection, and iterative improvement from feedback. Thank you."

---

## 12. Troubleshooting

### "GEMINI_API_KEY not set"
```bash
echo "GEMINI_API_KEY=your_key_here" > .env
```

### "Rate limited" or 429 errors
The system auto-retries with backoff. If it keeps happening:
- Wait a few minutes (free tier resets every minute)
- Cached responses don't count against limits
- Clear `.ocr_cache/` if you want to force re-processing

### "Module not found" errors
```bash
pip install -r requirements.txt
```
Make sure you're running from the `Unriddle/` directory.

### The summary looks weird or incomplete
- Check `output/patient_2/step_trace.json` to see where things went wrong
- Check `.ocr_cache/` to see what OCR text was extracted
- The OCR quality depends on image clarity — handwritten pages may have `[ILLEGIBLE]` sections

### Want to re-run from scratch (clear all caches)
```bash
rm -rf .ocr_cache/ output/patient_2/
python main.py
```

---

## Tech Stack Summary

| Component | Technology | Why |
|-----------|-----------|-----|
| Language | Python 3.10+ | Standard for ML/AI |
| LLM | Google Gemini 2.0 Flash | Free tier, vision support, fast |
| PDF → Images | PyMuPDF (`fitz`) | No system dependencies (unlike poppler) |
| OCR | Gemini Vision | Handles handwriting, no Tesseract needed |
| API Client | `google-generativeai` | Official Google SDK |
| Config | `python-dotenv` | Secure API key management |
| Edit Distance | `python-Levenshtein` | Fast C implementation |
| Image Processing | `Pillow` | Resize images to save tokens |

---

## Dependencies Installed

```
google-generativeai>=0.8.0    # Gemini API
PyMuPDF>=1.24.0               # PDF page extraction
Pillow>=10.0.0                # Image processing
python-dotenv>=1.0.0          # .env file loading
python-Levenshtein>=0.25.0    # Edit distance metrics
```

---

*Last updated: June 2, 2026*
*Built for: Unriddle Technologies — DScribe IPD System*
*Assignment: Associate AI Engineer*
