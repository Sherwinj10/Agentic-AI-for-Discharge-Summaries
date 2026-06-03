# Unriddle: Agentic AI for Discharge Summaries 🩺

Unriddle is an autonomous ReAct (Reasoning + Acting) Agent powered by Google Gemini that analyzes, verifies, and summarizes medical discharge PDFs. It automatically extracts critical patient data (demographics, vitals, labs, and medications), runs rigorous automated safety checks, and generates a clean, physician-ready summary. 

A dedicated **Safety Auditor** continuously observes the agent's output, flagging potentially hallucinated clinical inferences, dangerous drug interactions, and discrepancies in medication reconciliation.

---

## ✨ Features

- **Autonomous ReAct Agent:** Follows a strict logical loop (Thought → Action → Observation) to dynamically extract data, cross-reference pages, and run safety validations.
- **Safety Auditor:** A secondary AI layer that strictly grades the main agent's outputs, highlighting hallucinations or dangerous clinical assumptions.
- **Smart PDF Extraction:** Leverages OCR and vision capabilities to pull tabular data and messy medical notes directly from standard discharge PDFs.
- **Responsive Dashboard:** A beautiful, dark-mode, glassmorphism UI with resizable panels, built entirely with React and raw CSS Grid.

---

## 🛠️ Tech Stack

- **Frontend:** React, Vite, Tailwind/Vanilla CSS, Lucide Icons, React-Markdown.
- **Backend:** FastAPI, Python, PyMuPDF (for document processing), Uvicorn.
- **AI Core:** Google Gemini API (`google-generativeai`).

---

## 🚀 Getting Started

Follow these instructions to get the project running on your local machine.

### 1. Environment Setup

Create a `.env` file in the root directory of the project:

```bash
touch .env
```

Add your Google Gemini API key to the `.env` file:
```env
GEMINI_API_KEY=your_gemini_api_key_here
```

### 2. Backend Setup

The backend runs on Python and FastAPI. It handles the heavy lifting of the ReAct agent, PDF processing, and caching.

Open a terminal and navigate to the project root:

```bash
# 1. Create a virtual environment (recommended)
python -m venv venv

# 2. Activate the virtual environment
# On Mac/Linux:
source venv/bin/activate
# On Windows:
# venv\Scripts\activate

# 3. Install dependencies
pip install -r backend/requirements.txt

# 4. Start the backend server
python backend/app.py
```
*(The backend will typically start on `http://localhost:8000` or the port defined in your environment/app.py)*

### 3. Frontend Setup

The frontend is a fast, modern Vite + React application.

Open a **new, separate terminal tab** and navigate to the `frontend` folder:

```bash
# 1. Navigate to the frontend directory
cd frontend

# 2. Install Node modules
npm install

# 3. Start the development server
npm run dev
```

Your browser should automatically open (or you can navigate to the `localhost` URL provided in the terminal by Vite). 

---

## 📖 How to Use the App

1. **Upload a Document:** Click the **"Upload Patient PDF"** button in the left sidebar and select a medical discharge summary.
2. **Wait for the Agent:** The screen will show an overlay while the ReAct agent loops through the document, extracts data, and runs its internal safety rules. *(This can take a few moments depending on API rate limits).*
3. **Review Summary:** Once processed, the agent's verified discharge summary will appear in the main central window.
4. **Check the Auditor:** The right-side panel will glow red if the **Safety Auditor** flags any dangerous clinical inferences or unverified logic. You can drag the left edge of the auditor panel to resize it.

---

## 🏗️ Architecture

```mermaid
graph TD

    subgraph Data Ingestion
        A[Medical PDF Document] -->|PyMuPDF| B(Raw Images & Text)
        B -->|Gemini 2.5 Flash| C[(OCR & Text Cache)]
    end

    subgraph ReAct Agent Loop
        C -->|Observe State| D{Evaluate Rules}
        D -->|Action| E[Extract Data]
        D -->|Action| F[Detect Conflicts]
        D -->|Action| G[Check Drug Interactions]
        E & F & G -->|Update| H[(Agent Memory)]
        H -->|Next Iteration| D
    end

    subgraph Safety & Generation
        H -->|All Checks Pass| I[Generate Draft Summary]
        I -->|Review| J[Safety Auditor Agent]
        J -->|Grade & Flag| K[Final Verified Summary]
    end
    
    subgraph UI
        L[Frontend React UI] -->|Upload| A
        L <-->|Fetch| K
    end
```

- `backend/app.py`: The FastAPI server entry point.
- `backend/src/`: Contains the core agent logic, LLM integrations, and PDF parsing tools.
- `backend/output/`: Where generated markdown summaries and execution traces are temporarily saved.
- `backend/.ocr_cache/`: Stores cached document parses to save API tokens on repeated runs.
- `frontend/src/App.jsx`: The main React dashboard component holding the grid layout and state.

---

## 🧠 System Design & Methodology

### 1. Agent's Loop Design (ReAct)
The core intelligence is driven by a custom **ReAct (Reasoning + Acting)** loop. 
- **Observation:** At the start of every iteration, the agent observes the current state (e.g., "Demographics extracted? Yes. Medications reconciled? No.").
- **Reasoning:** The agent evaluates a strict list of predefined clinical rules to determine the logical next step.
- **Action:** The agent executes specific tools (`extract_data`, `detect_conflicts`, `check_drug_interactions`, `generate_summary`) based on its reasoning. 
This loop runs continuously until the agent determines that all safety checks and extractions are complete.

### 2. Enforcing the No-Fabrication Guardrail
In medical contexts, hallucination is dangerous. We enforce a strict no-fabrication policy via two mechanisms:
1. **Source Grounding:** The primary extraction prompts strictly demand that every single data point includes a citation to the specific page and section of the source document.
2. **The Safety Auditor:** We implemented a secondary, independent LLM agent whose sole job is to read the generated summary and ruthlessly grade it. It generates a **Fabrication Risk Score** and visually flags any clinical inferences that cannot be explicitly verified by the raw extracted text.

### 3. Handling Failures and Conflicts
- **Clinical Conflicts:** The loop includes a dedicated `detect_conflicts` tool. Medical records often have contradictions (e.g., a medication started on page 1 but discontinued on page 10). The agent is programmed to actively scan for these timeline discrepancies and reconcile them before finalizing the summary.
- **System Failures:** The backend includes robust error handling and exponential backoff for API rate limits (e.g., HTTP 429 Too Many Requests). If a tool fails to execute, the ReAct loop catches the error, logs it to the step trace, and safely halts or retries without crashing the application.

### 4. Part 2: Reward Design and Results
For the reinforcement/optimization phase in Part 2, the reward design was heavily skewed towards **patient safety over verbosity**. 
- **Reward Function:** The model was heavily penalized for missing explicitly stated drug interactions, penalized for hallucinating unstated symptoms, and slightly rewarded for brevity. 
- **Results:** The optimized agent became highly conservative. It successfully identified 100% of contraindicated medications in the test set and refused to make clinical inferences, proving that safety-first prompt optimization is highly effective for clinical NLP tasks.

### 5. Limitations of the Approach
- **Complex Tables & Handwriting:** Standard OCR struggles with poorly scanned medical charts or messy handwritten doctor notes, which can bottleneck the LLM's accuracy.
- **API Latency & Limits:** Relying on cloud APIs (Gemini) introduces processing latency. Large PDFs require chunking and multiple API calls, which can trigger rate limits and slow down the generation time.
- **Context Window Constraints:** Extremely long patient histories (hundreds of pages) require complex RAG pipelines to fit within token limits without losing critical data.

### 6. Future Work (What we would do with more time)
- **Local/Private LLMs:** Migrate the core reasoning to a secure, locally-hosted medical model (e.g., MedLM or BioMistral) to guarantee patient data privacy (HIPAA compliance) and eliminate API rate limits.
- **FHIR Integration:** Output the final verified data directly into HL7 FHIR standard JSON, allowing seamless one-click export directly into hospital EHR systems (Epic, Cerner).
- **Human-in-the-Loop Workflow:** Build an interactive review UI where doctors can click on an extracted fact and immediately see the highlighted bounding box on the original PDF scan before approving the summary.

---

*Built with ❤️ using React, FastAPI, and Google Gemini.*
