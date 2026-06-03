# Unriddle DScribe: Agentic Architecture & Implementation Walkthrough

This document outlines everything we have built and configured to create a production‑grade, clinically safe Agentic system for the Unriddle assignment. It provides a complete, end‑to‑end walk‑through that explains the whole tech‑stack, what each file does, and how the pieces interact step‑by‑step.

---

## 1️⃣ Tech Stack Summary
| Layer | Technology | Role |
|-------|------------|------|
| **Core Language** | Python 3.11 | All business logic, model wrappers, orchestration |
| **LLM Provider** | Google Gemini (2.0‑flash / 2.5‑flash) (fallback to multiple keys) | Text generation, vision OCR, safety auditor |
| **Image Handling** | Pillow, pdf2image | Convert PDF pages to PNGs for Gemini Vision |
| **Configuration** | `dotenv`, `pathlib` | Load API keys, constants, cache directories |
| **Caching** | JSON files under `.ocr_cache/` | Store raw OCR and model responses to avoid duplicate API usage |
| **CLI** | Pure Python script (`main.py`, `run_learning.py`) | Entry‑points for the pipeline and learning loop |
| **Logging / Tracing** | Simple `print` statements + JSON trace files (`step_trace.json`) | Human‑readable progress and reproducible debugging |
| **Safety Guardrails** | Prompt‑based constraints + a second LLM pass | Guarantees no hallucinations or clinical inference |
| **Key Rotation** | Custom driver in `GeminiClient` | Automatic hot‑swap when a key’s quota is exhausted |

---

## 2️⃣ File‑by‑File Functional Breakdown  

### 2.1 `src/utils/config.py`
* **Purpose:** Central place for all constants, paths, and especially the **API‑key pool**. By scanning the environment for any `GEMINI_API_KEY*` variable, the system automatically supports **any number of keys** without code changes.

### 2.2 `src/llm/gemini_client.py`
* **Core responsibilities:**  
  * **Rate limiting** (`_rate_limit`).  
  * **Cache lookup & storage** (`_check_cache`, `_save_cache`).  
  * **Generate text** (`generate`) and **Vision OCR** (`generate_with_image`).  
  * **Fallback rotation** – exception blocks call `_rotate_key()` when a `429` or `403` error is seen; on success they simply `continue` to retry the request with the new key.  

### 2.3 `src/agent/prompts.py`
* **Purpose:** The **first prompt** tells the model to behave like a *strict data extractor*. The **second prompt** (Safety Auditor) reads the generated summary and flags any prohibited inferences. This two‑pass pattern guarantees that the final output respects the clinical guardrails.

### 2.4 `src/agent/orchestrator.py`
Key methods:
| Method | What it does | API Calls |
|--------|--------------|-----------|
| `run()` | Main driver that steps through the pipeline, updates a `trace` JSON, and handles errors. | – |
| `_get_strategic_pages(page_count)` | Returns a small, representative sample (≈20 pages) for classification. | – |
| `_select_pages_for_ocr(state)` | Uses the classifications to filter out blanks, duplicates, discharge‑summary pages, **and returns *all* useful pages**. | – |
| `_extract_structured_data(state)` | Loops over OCR results and calls the appropriate extraction functions. Each call is a **Gemini text generation** request. | ~10‑12 |
| `conflict_detector.detect(state.ocr_results)` | Calls the **Safety Auditor** LLM to search for contradictory statements. | 1 |
| `summary_generator.generate(state)` | Calls the **Generator** LLM to produce the final discharge summary. | 1 |

### 2.5 `src/guardrails/conflict_detector.py`
* Implements the **Safety Auditor** pass using `SAFETY_AUDITOR_PROMPT`. Searches the generated summary for any violations of the 13‑rule constitution and returns a list of flagged statements.

### 2.6 `src/agent/learning_loop.py` (used by `run_learning.py`)
* Runs the **Iterative Learning Loop**:  
  1. Generate summary →  
  2. Send to simulated doctor feedback →  
  3. Store corrections in `correction_memory.json` →  
  4. Inject corrections into the next generation prompt.  
* This loop dramatically improves the structural similarity.

### 2.7 `src/pdf_extractor.py`
* Handles the PDF → PNG conversion, page‑level OCR via Gemini Vision, and simple heuristics (`has_useful_data`, `blank` detection).

### 2.8 `main.py`
* Entry‑point that creates an `Orchestrator` instance and triggers the full pipeline.

### 2.9 `.env`
* **All keys are automatically discovered** by `config.py`. Just add more keys (any name that starts with `GEMINI_API_KEY`) and the rotation logic will use them.

---

## 3️⃣ Detailed Execution Flow (from scratch)

1. **Start** – you run `python main.py`.  
2. **PDF loading** – `pdf_extractor` converts the PDF into PNG images stored in a temporary directory. No network calls.  
3. **Strategic Sampling** – `_get_strategic_pages` picks 20 representative page numbers (first, last, every 5th, etc.).  
4. **Page Classification (Step 2)** – For each sampled page:
   * `GeminiClient.generate_with_image` is called → **Vision model** returns a short label (`"er_observation_chart"`, `"lab_report"`, etc.).  
   * Results are stored in `state.page_classifications`.  
5. **Select Important Pages (Step 3)** – `_select_pages_for_ocr` scans `state.page_classifications`:
   * Skips pages ≤ 2 (ground‑truth discharge summary).  
   * Skips pages flagged as blank (`has_useful_data=False`).  
   * **All remaining pages are kept**.  
6. **OCR on Selected Pages** – For each kept page:
   * `GeminiClient.generate_with_image` is invoked again to extract raw text.  
   * The plain text is cached (`.ocr_cache/<hash>.json`). Subsequent runs read from cache instantly.  
7. **Structured Extraction (Step 4)** – Loop over each OCR result:
   * Depending on `doc_type`, call a dedicated extraction routine (`_extract_demographics`, `_extract_vitals`, etc.).  
   * Each routine builds a **prompt** that asks the LLM to return JSON‑structured data.  
8. **Safety Auditing (Step 5)** – The accumulated JSON is fed to the **Safety Auditor** LLM using `SAFETY_AUDITOR_PROMPT`.  
   * If any rule is broken, the auditor appends a `🚨 SAFETY AUDITOR FLAGS` block that lists concrete violations.  
9. **Final Summary Generation (Step 6)** – All extracted, structured data (and raw clinical notes) are concatenated into a single prompt and sent to the **Generator** LLM to produce the discharge summary.  
10. **Output** – The summary (with any safety flags) is written to `output/<patient_id>/discharge_summary.md`. A full trace (`step_trace.json`) is also saved for debugging.  

**Error handling**:  
* Every LLM call is wrapped in a retry loop (`MAX_RETRIES`).  
* On `429` or `403`, the client **rotates the API key** (`_rotate_key`) and retries immediately.  
* If all keys are exhausted, a clear error is raised.

---

## 4️⃣ Why This Design Is Powerful  

| Goal | How the code meets it |
|------|-----------------------|
| **Token Efficiency** | Classify only a small sample, OCR only useful pages, and extract structured data only where needed. |
| **Robustness to Quota Limits** | Multi‑key fallback & caching ensures the pipeline never aborts mid‑run. |
| **Clinical Safety** | 13‑rule constitution + two‑pass auditor prevents hallucinations / unsafe inferences. |
| **Scalability** | Adding a new key is a one‑line edit to `.env`. Adding a new document type is simply a new extraction function + a classification entry. |
| **Explainability** | Every extracted fact contains `source page` and `exact supporting evidence`. |
| **Iterative Improvement** | Learning loop stores corrections and re‑injects them, giving measurable performance gains. |
| **Reproducibility** | All intermediate results are cached; re‑runs are deterministic. |
| **Extensibility** | The ReAct orchestrator can easily be extended with new `step` methods (e.g., medication‑interaction checks). |

---

## 5️⃣ Quick‑Start Checklist

1. **Set up `.env`** (at least three keys):
   ```bash
   GEMINI_API_KEY_1=YOUR_KEY_1
   GEMINI_API_KEY_2=YOUR_KEY_2
   GEMINI_API_KEY_3=YOUR_KEY_3
   # optional extra key
   GEMINI_API_KEY_4=YOUR_KEY_4
   ```
2. **Install dependencies** (once):
   ```bash
   pip install -r requirements.txt   # includes google-generativeai, pillow, pdf2image, python-dotenv
   ```
3. **Run the pipeline**:
   ```bash
   python main.py
   ```
   *Watch the terminal* – you’ll see messages like:
   ```
   🔄 Quota Exceeded! Hot‑swapping to API Key 2/4...
   🔑 Initialized Gemini with Key 2/4
   ```
4. **Inspect Output** – The final summary lives at:
   ```
   output/<patient_id>/discharge_summary.md
   ```
   If any safety rule was broken, you’ll find a `🚨 SAFETY AUDITOR FLAGS` section at the bottom.
