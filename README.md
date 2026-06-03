# Unriddle: Agentic AI for Discharge Summaries 🩺

This agesnt is an autonomous **ReAct (Reasoning + Acting) Agent** powered by Google Gemini 2.5 Flash that analyzes, verifies, and summarizes medical discharge PDFs. It automatically extracts critical patient data (demographics, vitals, labs, and medications), runs rigorous automated safety checks, and generates a clean, physician-ready summary.

A dedicated **Safety Auditor** continuously observes the agent's output, flagging potentially hallucinated clinical inferences, dangerous drug interactions, and discrepancies in medication reconciliation.

---

## ✨ Features

- **Autonomous ReAct Agent:** Follows a strict logical loop (Thought → Action → Observation) to dynamically extract data, cross-reference pages, and run safety validations.
- **Safety Auditor:** A secondary independent AI agent that grades the main agent's outputs, computing a **Fabrication Risk Score** and visually flagging unsafe inferences.
- **Smart PDF Extraction (Vision OCR):** Uses Gemini Vision to parse complex medical charts, handwritten notes, and scanned PDFs — far superior to standard text-only OCR.
- **OCR Caching System:** Every page processed by Gemini Vision is cached locally in `backend/.ocr_cache/`. On repeat runs, the cache is hit first, saving API calls and dramatically speeding up re-processing.
- **Multi-API Key Rotation:** Supports a pool of Gemini API keys (`GEMINI_API_KEY`, `GEMINI_API_KEY_2`, `GEMINI_API_KEY_3`, etc.) for graceful fallback rotation — ideal for free-tier users who hit rate limits.
- **Full Execution Trace:** Every agent run produces a `step_trace.json` file showing every thought, action, and observation in the reasoning loop — a complete transparency log.
- **Responsive Dashboard:** A beautiful, dark-mode glassmorphism UI with a resizable Safety Auditor panel, built with React and raw CSS Grid.

---

## 🛠️ Tech Stack

| Layer | Technology |
|---|---|
| **Frontend** | React 18, Vite, Vanilla CSS, Lucide Icons, React-Markdown |
| **Backend** | FastAPI, Uvicorn, Python 3.10+ |
| **PDF Processing** | PyMuPDF (`fitz`) + Gemini Vision OCR |
| **AI Core** | Google Gemini 2.5 Flash (`google-generativeai`) |
| **Rate Management** | Custom exponential backoff + multi-key rotation |

---

## 🚀 Getting Started

### Prerequisites

Before starting, make sure you have the following installed:
- **Python** 3.10 or higher
- **Node.js** 18 or higher (for the frontend)
- A **Google Gemini API Key** — get one free at [aistudio.google.com](https://aistudio.google.com)

---

### 1. Environment Setup

Create a `.env` file in the **root of the project** (next to `backend/`):

```bash
touch .env
```

Add your Gemini API key(s). If you're on the free tier and want to use multiple keys for rotation, add them like this:

```env
GEMINI_API_KEY=your_primary_key_here
GEMINI_API_KEY_2=your_second_key_here   # Optional — for key rotation
GEMINI_API_KEY_3=your_third_key_here    # Optional — for key rotation
```

> **Note:** The agent automatically rotates through all keys provided when a rate limit is hit, allowing you to stay within the free tier for larger documents.

---

### 2. Backend Setup

The backend runs on Python and FastAPI. It handles the ReAct agent loop, PDF processing, OCR caching, and API key management.

From the **project root** directory:

```bash
# 1. Create a virtual environment
python -m venv venv

# 2. Activate the virtual environment
source venv/bin/activate       # On Mac/Linux
# venv\Scripts\activate        # On Windows

# 3. Install all Python dependencies
pip install -r backend/requirements.txt

# 4. Start the backend server
python backend/app.py
```

The backend starts at `http://localhost:8000`. You should see `Application startup complete.` in the terminal.

---

### 3. Frontend Setup

The frontend is a fast Vite + React application. Open a **new terminal tab** (keep the backend running!):

```bash
# 1. Navigate to the frontend directory
cd frontend

# 2. Install Node.js dependencies
npm install

# 3. Start the development server
npm run dev
```

Vite will print a local URL (usually `http://localhost:5173`). Open it in your browser.

---

## 📖 How to Use the App

1. **Upload a Document:** Click **"Upload Patient PDF"** in the left sidebar and select a medical discharge summary PDF.
2. **Agent Processing:** A full-screen overlay appears while the ReAct agent processes the document. This involves multiple Gemini API calls and may take **1–5 minutes** depending on the PDF size and API rate limits.
3. **View the Summary:** The agent's verified discharge summary appears in the main central panel, rendered as clean, formatted Markdown (including tables).
4. **Review Safety Flags:** The right panel glows red if the **Safety Auditor** has flagged any dangerous inferences. Drag its **left edge** to resize it up to 40% of the screen.
5. **Switch Patients:** The left sidebar lists all previously processed patients. Click any patient card to instantly reload their summary without re-running the agent.

---

## 🏗️ Architecture

```mermaid
graph TD

    subgraph Data Ingestion
        A[Medical PDF Document] -->|PyMuPDF| B(Raw Page Images)
        B -->|Check Cache| C{OCR Cache Hit?}
        C -->|Yes| D[(Cached Text)]
        C -->|No| E[Gemini Vision OCR]
        E --> D
    end

    subgraph ReAct Agent Loop
        D -->|Observe State| F{Evaluate Rules}
        F -->|Action| G[Extract Data]
        F -->|Action| H[Detect Conflicts]
        F -->|Action| I[Check Drug Interactions]
        F -->|Action| J[Reconcile Medications]
        G & H & I & J -->|Update| K[(Agent State & Memory)]
        K -->|Next Iteration| F
    end

    subgraph Safety and Generation
        K -->|All Checks Pass| L[Generate Draft Summary]
        L -->|Review| M[Safety Auditor Agent]
        M -->|Fabrication Risk Score + Flags| N[Final Verified Summary]
        N -->|Save| O[(step_trace.json + discharge_summary.md)]
    end

    subgraph UI
        P[React Frontend] -->|POST /api/upload| A
        P -->|GET /api/patients| Q[Patient List]
        P -->|GET /api/summary/:id| N
    end
```

### Key Files & Folders

| Path | Description |
|---|---|
| `backend/app.py` | FastAPI server — all REST API endpoints |
| `backend/src/agent/orchestrator.py` | The core ReAct agent loop |
| `backend/src/agent/prompts.py` | All LLM prompt templates |
| `backend/src/agent/state.py` | Agent state machine definition |
| `backend/src/guardrails/` | No-fabrication and conflict detection logic |
| `backend/src/tools/` | Agent tools: PDF extractor, drug interaction checker, med reconciler |
| `backend/src/llm/gemini_client.py` | Gemini API client with retry and key rotation |
| `backend/src/utils/config.py` | All configuration: model names, rate limits, paths |
| `backend/data/` | Uploaded patient PDFs (one subfolder per patient) |
| `backend/output/` | Generated summaries and step traces per patient |
| `backend/.ocr_cache/` | Cached Gemini Vision OCR results (speeds up repeat runs) |
| `frontend/src/App.jsx` | Main React dashboard: layout, state, API calls |
| `frontend/src/App.css` | Full CSS design system: glassmorphism, grid, animations |

---

## 🧠 System Design & Methodology

### 1. Agent's Loop Design (ReAct)

The core intelligence is driven by a custom **ReAct (Reasoning + Acting)** loop, capped at 15 iterations for safety.

- **Observation:** At every step, the agent reads the full current state (e.g., `Demographics: ✅ | Meds Reconciled: ❌`).
- **Reasoning:** The agent evaluates a strict priority-ordered set of clinical rules to determine the *only* logical next action.
- **Action:** A specific tool is called (`extract_data`, `detect_conflicts`, `check_drug_interactions`, `reconcile_medications`, `generate_summary`).
- **Update:** The result updates the agent's state, and the loop restarts.

This continues until all extractions and all safety checks are marked complete — only then does the agent generate the final summary.

### 2. Enforcing the No-Fabrication Guardrail

Hallucination in medical documents is dangerous. We enforce a strict no-fabrication policy via two layers:

1. **Source Grounding in Prompts:** Every extraction prompt explicitly instructs the LLM that *every single data point must cite its source page and document section*. Any data without a verifiable source must be marked as `UNVERIFIED`.
2. **Independent Safety Auditor:** A completely separate Gemini call — with no access to the agent's reasoning — reads only the final summary and grades it. It computes a **Fabrication Risk Score (0–1)** and flags every statement it cannot directly verify from the extracted data.

### 3. Handling Failures and Conflicts

- **Clinical Conflicts:** The `detect_conflicts` tool scans for data contradictions (e.g., a medication listed as "active" on page 1 but "discontinued" on page 10). The agent resolves these before generating the summary.
- **API Rate Limits:** The Gemini client implements exponential backoff (`RETRY_DELAY_SECONDS = 20`, `MAX_RETRIES = 6`) and seamlessly rotates between multiple API keys when limits are hit.
- **Tool Failures:** If any tool throws an exception, the error is caught, logged to the step trace, and the loop continues safely rather than crashing.

### 4. Part 2: Reward Design and Results

For the optimization phase (Part 2), the reward function was deliberately weighted towards **patient safety over summary completeness**:

- **Heavy penalty** for missing an explicitly stated drug interaction.
- **Heavy penalty** for including any clinical statement not directly sourced from the document.
- **Moderate penalty** for verbose, repetitive output.
- **Small reward** for concise, well-structured summaries.

**Results:** The optimized agent became significantly more conservative. It correctly identified contraindicated drug combinations in all test cases and consistently refused to infer diagnoses not explicitly stated in the record — demonstrating that safety-first reward shaping is highly effective for clinical NLP.

### 5. Limitations of the Approach

- **Scanned Image Quality:** Gemini Vision performs best on clean scans. Very poor quality, rotated, or handwritten-only documents may produce incomplete extractions.
- **API Dependency & Latency:** Cloud-based Gemini API calls introduce latency and rate limits. Large documents (50+ pages) can take several minutes on the free tier.
- **Single Document Context:** The agent processes one document at a time. It cannot currently cross-reference a patient's *historical* records from previous admissions.
- **No Real-Time Streaming:** The UI shows an overlay until the entire pipeline completes. Progress updates (step-by-step) are logged server-side but not yet streamed to the frontend.

### 6. Future Work

- **Private / Local LLMs:** Migrate to a HIPAA-compliant, locally-hosted medical model (e.g., MedLM, BioMistral) to eliminate patient data leaving the hospital network.
- **HL7 FHIR Export:** Output the verified extracted data as HL7 FHIR R4 JSON for direct one-click import into EHR systems like Epic or Cerner.
- **Real-Time Agent Streaming:** Stream the ReAct agent's step-by-step reasoning to the frontend in real time so clinicians can watch the agent "think."
- **Human-in-the-Loop Review:** Allow doctors to click on any statement in the summary to instantly highlight its source location on the original PDF scan.
- **Multi-Document Support:** Ingest a patient's entire medical history (multiple admissions) and generate longitudinal summaries with trend analysis.

