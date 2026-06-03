"""
Orchestrator — The main ReAct (Reason + Act) agent loop.

This is the brain of the system. It:
1. Plans what to do next based on current state
2. Executes tools to gather information
3. Accumulates clinical data
4. Generates the final discharge summary
5. Runs quality checks (guardrails)

Unlike a fixed pipeline, the agent dynamically chooses its next action
based on what it has learned so far.
"""
import json
import time
from pathlib import Path
from typing import Optional

from src.agent.state import AgentState
from src.agent.prompts import (
    AGENT_SYSTEM_PROMPT,
    GENERATE_SUMMARY_PROMPT,
    EXTRACT_DEMOGRAPHICS_PROMPT,
    EXTRACT_VITALS_PROMPT,
    EXTRACT_LAB_RESULTS_PROMPT,
    EXTRACT_MEDICATIONS_PROMPT,
    SAFETY_AUDITOR_PROMPT,
)
from src.llm.gemini_client import GeminiClient
from src.tools.pdf_extractor import PDFExtractor
from src.tools.document_classifier import DocumentClassifier
from src.tools.drug_interaction import DrugInteractionChecker
from src.tools.med_reconciliation import MedicationReconciliation
from src.guardrails.no_fabrication import NoFabricationGuard
from src.guardrails.conflict_detector import ConflictDetector
from src.utils.trace_logger import TraceLogger
from src.utils.config import MAX_AGENT_STEPS


class Orchestrator:
    """
    The ReAct Agent — processes patient records and generates discharge summaries.
    
    Flow:
    1. Extract page images from PDF
    2. Classify each page (what type of document is it?)
    3. OCR pages with useful clinical data
    4. ReAct loop (extract data, check conflicts, generate summary)
    """

    def __init__(self, llm_client: Optional[GeminiClient] = None):
        self.llm = llm_client or GeminiClient()
        self.pdf_extractor = PDFExtractor(self.llm)
        self.classifier = DocumentClassifier(self.llm)
        self.drug_checker = DrugInteractionChecker()
        self.med_reconciler = MedicationReconciliation(self.llm)
        self.fabrication_guard = NoFabricationGuard(self.llm)
        self.conflict_detector = ConflictDetector(self.llm)

    def run(self, pdf_path: str | Path, patient_id: str, output_dir: str | Path) -> dict:
        """
        Run the full agent pipeline on a patient's record.
        
        Args:
            pdf_path: Path to the scanned PDF
            patient_id: Identifier for the patient
            output_dir: Where to save outputs
            
        Returns:
            Dict with the generated summary and trace
        """
        pdf_path = Path(pdf_path)
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        # Initialize state and trace
        state = AgentState(
            patient_id=patient_id,
            pdf_path=str(pdf_path),
            output_dir=str(output_dir),
        )
        trace = TraceLogger(output_dir, patient_id)

        print("\n" + "🏥" * 30)
        print(f"  Agentic Discharge Summary System")
        print(f"  Patient: {patient_id}")
        print(f"  PDF: {pdf_path.name}")
        print("🏥" * 30 + "\n")

        try:
            # ─── Step 1: Extract Page Images ─────────────────────────────
            step = 1
            start = time.time()
            print(f"\n📸 Step {step}: Extracting page images from PDF...")
            
            pages_dir = output_dir / "pages"
            page_count = self.pdf_extractor.get_page_count(pdf_path)
            state.total_pages = page_count
            print(f"   Total pages in PDF: {page_count}")

            # Extract all pages
            image_paths = self.pdf_extractor.extract_all_pages(pdf_path, pages_dir, dpi=150)
            state.page_images = [str(p) for p in image_paths]

            trace.log_step(
                step, 
                f"Need to extract images from {page_count}-page scanned PDF",
                "extract_pdf_pages",
                {"pdf_path": str(pdf_path), "page_count": page_count},
                f"Extracted {len(image_paths)} page images to {pages_dir}",
                (time.time() - start) * 1000,
            )

            # ─── Step 2: Classify Pages ──────────────────────────────────
            step = 2
            start = time.time()
            print(f"\n🏷️  Step {step}: Classifying pages to identify document types...")
            
            # Only classify a strategic sample of pages to save API calls
            sample_pages = self._get_strategic_pages(page_count)
            print(f"   Classifying {len(sample_pages)} strategic pages out of {page_count}...")

            for page_num in sample_pages:
                img_path = image_paths[page_num - 1]
                cls = self.pdf_extractor.classify_page(img_path)
                cls["page_number"] = page_num
                cls["image_path"] = str(img_path)
                state.page_classifications.append(cls)
                print(f"   Page {page_num:3d}: {cls.get('doc_type', '?'):25s} | {cls.get('brief_description', '')[:50]}")

            trace.log_step(
                step,
                f"Classifying pages to determine which contain useful clinical data",
                "classify_pages",
                {"pages_sampled": sample_pages},
                f"Classified {len(sample_pages)} pages. Types found: {set(c.get('doc_type', '?') for c in state.page_classifications)}",
                (time.time() - start) * 1000,
            )

            # ─── Step 3: OCR Key Pages ───────────────────────────────────
            step = 3
            start = time.time()
            print(f"\n📝 Step {step}: Running OCR on key clinical pages...")

            # Select pages to OCR (skip blanks, duplicates, and the discharge summary itself)
            pages_to_ocr = self._select_pages_for_ocr(state)
            print(f"   Selected {len(pages_to_ocr)} pages for full OCR...")

            for page_num in pages_to_ocr:
                img_path = image_paths[page_num - 1]
                print(f"   🔍 OCR page {page_num}...")
                ocr_result = self.pdf_extractor.ocr_page(img_path)
                state.ocr_results.append(ocr_result)

            trace.log_step(
                step,
                f"Running full OCR on {len(pages_to_ocr)} pages with clinical data",
                "ocr_pages",
                {"pages": pages_to_ocr},
                f"OCR complete. Got text from {len(state.ocr_results)} pages",
                (time.time() - start) * 1000,
            )

            # ─── Step 4: ReAct Agent Loop ────────────────────────────────
            step = 4
            start = time.time()
            print(f"\n🧠 Step {step}: Entering ReAct Agent Loop...")

            tools = [
                "extract_data", 
                "detect_conflicts", 
                "check_drug_interactions", 
                "reconcile_medications", 
                "generate_summary"
            ]
            
            iterations = 0
            summary = ""
            
            while iterations < 15:
                iterations += 1
                print(f"\n   [Iteration {iterations}/15]")
                
                state_summary = state.get_processing_summary()
                
                react_prompt = f"""You are a clinical AI agent deciding the next step to process a patient record.
Current state:
{state_summary}
Extracted Demographics: {len(state.patient_demographics) > 0}
Extracted Vitals: {len(state.vital_signs) > 0}
Extracted Labs: {len(state.lab_results) > 0}
Extracted Meds: {len(state.medications_admission) > 0 or len(state.medications_discharge) > 0}
Conflicts Detected: {len(state.conflicts) > 0}
Drug Interactions Checked: {len(state.drug_interactions) > 0}
Medications Reconciled: {len(state.medication_reconciliation) > 0}

Available tools: {tools}

Rules:
1. Always start with 'extract_data' if demographics, vitals, labs, or meds have not been extracted yet.
2. If data is extracted but 'detect_conflicts' hasn't been run, run it.
3. If meds are extracted but 'check_drug_interactions' or 'reconcile_medications' hasn't been run, run them.
4. If all extractions and safety checks are complete, run 'generate_summary'.

Respond in JSON ONLY:
{{
    "reasoning": "Explain your thought process based on the current state.",
    "tool": "exact_tool_name"
}}
"""
                response = self.llm.generate(react_prompt, temperature=0.1, use_cache=False)
                
                try:
                    start_idx = response.find("{")
                    end_idx = response.rfind("}") + 1
                    decision = json.loads(response[start_idx:end_idx])
                    
                    tool = decision.get("tool")
                    reasoning = decision.get("reasoning")
                    
                    print(f"   🤔 Reasoning: {reasoning}")
                    print(f"   🛠️  Action: Calling {tool}()")
                    
                    trace.log_step(
                        step + (iterations * 0.1),
                        f"ReAct Loop Iteration {iterations}",
                        tool,
                        {"reasoning": reasoning},
                        f"Executed {tool}",
                        0
                    )
                    
                    if tool == "extract_data":
                        self._extract_structured_data(state)
                    elif tool == "detect_conflicts":
                        state.conflicts = self.conflict_detector.detect(state.ocr_results)
                        print(f"      → {state.conflicts.get('conflict_count', 0)} conflicts found")
                    elif tool == "check_drug_interactions":
                        med_names = [m.get("name", "") for m in state.medications_discharge if m.get("name")]
                        if med_names:
                            state.drug_interactions = self.drug_checker.check_interactions(med_names)
                            print(f"      → {state.drug_interactions.get('interaction_count', 0)} interactions found")
                    elif tool == "reconcile_medications":
                        adm_meds = "\n".join(f"- {m.get('name', '?')}" for m in state.medications_admission)
                        dis_meds = "\n".join(f"- {m.get('name', '?')}" for m in state.medications_discharge)
                        if dis_meds:
                            state.medication_reconciliation = self.med_reconciler.reconcile(adm_meds, dis_meds, "")
                            print("      → Reconciliation complete")
                    elif tool == "generate_summary":
                        summary = self._generate_discharge_summary(state)
                        auditor_findings = self._run_safety_auditor(summary)
                        if "PASS" not in auditor_findings.upper() or len(auditor_findings) > 20:
                            summary += f"\n\n🚨 SAFETY AUDITOR FLAGS:\n{auditor_findings}"
                            print("      → Auditor flagged clinical inferences.")
                        
                        state.generated_sections["full_summary"] = summary
                        
                        # Run fabrication check
                        state.fabrication_check = self.fabrication_guard.verify(summary, state.ocr_results)
                        print(f"      → Fabrication risk score: {state.fabrication_check.get('fabrication_risk_score', '?')}")
                        
                        break # Exit the ReAct loop!
                    else:
                        print(f"   ⚠️  Unknown tool {tool}, skipping.")
                        
                except Exception as e:
                    print(f"   ⚠️  ReAct loop error parsing JSON: {e}")
                    # Fallback to generating summary to avoid infinite loop
                    break

            # ─── Step 5: Save Outputs ────────────────────────────────────
            step = 5
            start = time.time()
            print(f"\n💾 Step {step}: Saving outputs...")

            # Save discharge summary
            summary_path = output_dir / "discharge_summary.md"
            with open(summary_path, "w") as f:
                f.write(summary)
            print(f"   📄 Discharge summary → {summary_path}")

            # Save structured data
            data_path = output_dir / "extracted_data.json"
            with open(data_path, "w") as f:
                json.dump({
                    "patient_demographics": state.patient_demographics,
                    "vital_signs": state.vital_signs,
                    "lab_results": state.lab_results,
                    "medications_admission": state.medications_admission,
                    "medications_discharge": state.medications_discharge,
                    "diagnoses": state.diagnoses,
                    "procedures": state.procedures,
                    "drug_interactions": state.drug_interactions,
                    "medication_reconciliation": state.medication_reconciliation,
                    "conflicts": state.conflicts,
                    "fabrication_check": state.fabrication_check,
                    "ground_truth": state.ground_truth,
                }, f, indent=2)
            print(f"   📊 Extracted data → {data_path}")

            # Save trace
            trace.log_final_summary(summary, state.to_dict())
            trace_path = trace.save()

            state.is_complete = True

            print(f"\n{'✅' * 30}")
            print(f"  DONE! Discharge summary generated successfully.")
            print(f"  Output directory: {output_dir}")
            print(f"  Summary: {summary_path}")
            print(f"  Trace: {trace_path}")
            print(f"  API calls made: {self.llm.get_stats()['total_requests']}")
            print(f"{'✅' * 30}\n")

            return {
                "success": True,
                "summary_path": str(summary_path),
                "trace_path": str(trace_path),
                "data_path": str(data_path),
                "state": state.to_dict(),
                "api_calls": self.llm.get_stats()["total_requests"],
            }

        except Exception as e:
            state.error = str(e)
            trace.log_error(step, "orchestrator", str(e))
            trace.save()
            print(f"\n❌ Agent failed at step {step}: {e}")
            import traceback
            traceback.print_exc()
            return {
                "success": False,
                "error": str(e),
                "state": state.to_dict(),
                "step_failed": step,
            }

    def _get_strategic_pages(self, total_pages: int) -> list[int]:
        """
        Select a strategic sample of pages to classify.
        
        Instead of classifying all 71 pages (expensive!), we sample:
        - First 5 pages (usually admission/ER docs)
        - Every 5th page through the middle (catch different doc types)
        - Last 3 pages (usually discharge-related)
        """
        pages = set()
        
        # First 5 pages
        for i in range(1, min(6, total_pages + 1)):
            pages.add(i)
        
        # Every 5th page
        for i in range(5, total_pages + 1, 5):
            pages.add(i)
        
        # Last 3 pages
        for i in range(max(1, total_pages - 2), total_pages + 1):
            pages.add(i)
        
        return sorted(pages)

    def _select_pages_for_ocr(self, state: AgentState) -> list[int]:
        """
        Based on classifications, decide which pages to fully OCR.
        Skip blank pages and extract the existing discharge summary into ground_truth.
        """
        pages = []
        for cls in state.page_classifications:
            page_num = cls.get("page_number", 0)
            doc_type = cls.get("doc_type", "other")
            
            # Skip blank pages
            if not cls.get("has_useful_data", True):
                print(f"   ⏭️  Skipping page {page_num} (blank/no useful data)")
                continue

            # Dynamically detect Ground Truth!
            if doc_type == "discharge_summary":
                print(f"   🎯 Detected existing Discharge Summary on page {page_num}! Saving as Ground Truth.")
                img_path = state.page_images[page_num - 1]
                ocr_result = self.pdf_extractor.ocr_page(img_path)
                
                # Append to ground truth in case it spans multiple pages
                state.ground_truth += ocr_result.get("text", "") + "\n\n"
                
                # Skip it for regular agent extraction (we want the agent to build its own)
                continue
            
            pages.append(page_num)
        
        return pages

    def _extract_structured_data(self, state: AgentState):
        """Extract structured clinical data from OCR results using Gemini."""
        
        for result in state.ocr_results:
            doc_type = result.get("doc_type", "other")
            text = result.get("text", "")
            page = result.get("page_number", 0)
            
            if not text.strip():
                continue

            print(f"   Processing page {page} ({doc_type})...")

            try:
                if doc_type in ("admission_form", "er_observation_chart"):
                    # Extract demographics and vitals
                    self._extract_demographics(state, text, page)
                    self._extract_vitals(state, text, page)

                elif doc_type in ("lab_report", "investigation_report"):
                    # Extract lab results
                    self._extract_labs(state, text, page)

                elif doc_type in ("medication_chart", "doctor_orders"):
                    # Extract medications
                    self._extract_medications(state, text, page, is_discharge=False)

                elif doc_type == "discharge_summary":
                    # Extract discharge medications
                    self._extract_medications(state, text, page, is_discharge=True)

                elif doc_type in ("progress_notes", "consultation_sheet", "nursing_assessment"):
                    # Store as clinical notes
                    state.clinical_notes.append({
                        "page_number": page,
                        "doc_type": doc_type,
                        "text": text,
                    })

                elif doc_type == "graphic_tpr_chart":
                    # Store as vital signs context
                    state.clinical_notes.append({
                        "page_number": page,
                        "doc_type": "vital_signs_chart",
                        "text": text,
                    })

                else:
                    # Store everything else as clinical notes too
                    state.clinical_notes.append({
                        "page_number": page,
                        "doc_type": doc_type,
                        "text": text,
                    })

            except Exception as e:
                print(f"   ⚠️  Error processing page {page}: {e}")
                state.clinical_notes.append({
                    "page_number": page,
                    "doc_type": doc_type,
                    "text": text,
                    "processing_error": str(e),
                })

    def _extract_demographics(self, state: AgentState, text: str, page: int):
        """Extract patient demographics from text."""
        prompt = EXTRACT_DEMOGRAPHICS_PROMPT.format(text=text[:2000])
        response = self.llm.generate(prompt, temperature=0.1)
        try:
            start = response.find("{")
            end = response.rfind("}") + 1
            if start != -1 and end > start:
                data = json.loads(response[start:end])
                data["source_page"] = page
                # Merge with existing (don't overwrite non-empty fields)
                for key, value in data.items():
                    if value and (key not in state.patient_demographics or not state.patient_demographics.get(key)):
                        state.patient_demographics[key] = value
                print(f"   ✓ Demographics extracted from page {page}")
        except json.JSONDecodeError:
            print(f"   ⚠️  Could not parse demographics from page {page}")

    def _extract_vitals(self, state: AgentState, text: str, page: int):
        """Extract vital signs from text."""
        prompt = EXTRACT_VITALS_PROMPT.format(text=text[:2000])
        response = self.llm.generate(prompt, temperature=0.1)
        try:
            start = response.find("[")
            end = response.rfind("]") + 1
            if start != -1 and end > start:
                vitals = json.loads(response[start:end])
                for v in vitals:
                    v["source_page"] = page
                state.vital_signs.extend(vitals)
                print(f"   ✓ {len(vitals)} vital readings from page {page}")
        except json.JSONDecodeError:
            print(f"   ⚠️  Could not parse vitals from page {page}")

    def _extract_labs(self, state: AgentState, text: str, page: int):
        """Extract lab results from text."""
        prompt = EXTRACT_LAB_RESULTS_PROMPT.format(text=text[:2000])
        response = self.llm.generate(prompt, temperature=0.1)
        try:
            start = response.find("[")
            end = response.rfind("]") + 1
            if start != -1 and end > start:
                labs = json.loads(response[start:end])
                for lab in labs:
                    lab["source_page"] = page
                state.lab_results.extend(labs)
                print(f"   ✓ {len(labs)} lab results from page {page}")
        except json.JSONDecodeError:
            print(f"   ⚠️  Could not parse labs from page {page}")

    def _extract_medications(self, state: AgentState, text: str, page: int, is_discharge: bool = False):
        """Extract medications from text."""
        prompt = EXTRACT_MEDICATIONS_PROMPT.format(text=text[:2000])
        response = self.llm.generate(prompt, temperature=0.1)
        try:
            start = response.find("[")
            end = response.rfind("]") + 1
            if start != -1 and end > start:
                meds = json.loads(response[start:end])
                for m in meds:
                    m["source_page"] = page
                if is_discharge:
                    state.medications_discharge.extend(meds)
                    print(f"   ✓ {len(meds)} discharge medications from page {page}")
                else:
                    state.medications_admission.extend(meds)
                    print(f"   ✓ {len(meds)} admission medications from page {page}")
        except json.JSONDecodeError:
            print(f"   ⚠️  Could not parse medications from page {page}")

    def _generate_discharge_summary(self, state: AgentState) -> str:
        """Generate the final discharge summary from all accumulated data."""
        
        # Compile all clinical data
        clinical_data = state.get_all_ocr_text()
        
        # Format structured data
        structured = []
        if state.patient_demographics:
            structured.append(f"DEMOGRAPHICS:\n{json.dumps(state.patient_demographics, indent=2)}")
        if state.vital_signs:
            structured.append(f"VITAL SIGNS:\n{json.dumps(state.vital_signs[:10], indent=2)}")
        if state.lab_results:
            structured.append(f"LAB RESULTS:\n{json.dumps(state.lab_results, indent=2)}")
        if state.medications_discharge:
            structured.append(f"DISCHARGE MEDICATIONS:\n{json.dumps(state.medications_discharge, indent=2)}")
        if state.medications_admission:
            structured.append(f"ADMISSION MEDICATIONS:\n{json.dumps(state.medications_admission, indent=2)}")
        
        structured_text = "\n\n".join(structured)
        
        # Combine raw OCR + structured data
        full_clinical_data = f"=== RAW OCR TEXT ===\n{clinical_data}\n\n=== STRUCTURED EXTRACTIONS ===\n{structured_text}"
        
        # Truncate if too long for context
        if len(full_clinical_data) > 25000:
            full_clinical_data = full_clinical_data[:25000] + "\n[TRUNCATED — some pages omitted]"

        # Format supporting data
        med_reconciliation = json.dumps(state.medication_reconciliation, indent=2) if state.medication_reconciliation else "Not available"
        conflicts = json.dumps(state.conflicts, indent=2) if state.conflicts else "No conflicts detected"
        drug_interactions = json.dumps(state.drug_interactions, indent=2) if state.drug_interactions else "No interactions checked"

        # Med reconciliation notes
        med_notes = ""
        if state.medication_reconciliation:
            flags = state.medication_reconciliation.get("flags", [])
            for flag in flags:
                med_notes += f"- [{flag.get('severity', 'info').upper()}] {flag.get('message', '')}\n"
            if not flags:
                med_notes = "No medication concerns identified."

        prompt = GENERATE_SUMMARY_PROMPT.format(
            clinical_data=full_clinical_data,
            med_reconciliation=med_reconciliation,
            conflicts=conflicts,
            drug_interactions=drug_interactions,
            med_notes=med_notes,
        )

        summary = self.llm.generate(
            prompt,
            system_instruction=AGENT_SYSTEM_PROMPT,
            use_cache=False,  # Don't cache the final summary
            temperature=0.2,
        )

        return summary

    def _run_safety_auditor(self, summary: str) -> str:
        """Run the second LLM pass (Safety Auditor) to check for clinical inferences."""
        prompt = f"Please review the following discharge summary:\n\n{summary}"
        
        # We don't cache this so it audits fresh every time
        findings = self.llm.generate(
            prompt,
            system_instruction=SAFETY_AUDITOR_PROMPT,
            use_cache=False,
            temperature=0.1,
        )
        return findings
