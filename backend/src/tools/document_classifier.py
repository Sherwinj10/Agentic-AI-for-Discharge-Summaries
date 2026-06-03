"""
Document Classifier — Identifies and categorizes medical document types from OCR text.

Uses Gemini to classify OCR'd text into specific medical document categories
and extracts structured data from each type.
"""
from src.llm.gemini_client import GeminiClient


CLASSIFY_TEXT_PROMPT = """You are a medical document classifier. Given the OCR-extracted text from a hospital document, classify it and extract key information.

OCR TEXT:
{text}

Respond in this exact JSON format:
{{
    "doc_type": "<one of: discharge_summary, admission_form, er_observation_chart, progress_notes, doctor_orders, nursing_assessment, lab_report, consultation_sheet, medication_chart, vital_signs_chart, consent_form, investigation_report, graphic_tpr_chart, other>",
    "confidence": <0.0 to 1.0>,
    "date": "<date found on document, if any, in YYYY-MM-DD format>",
    "key_findings": ["<list of important clinical findings/values from this document>"],
    "structured_data": {{
        // Include relevant structured fields based on document type
        // For lab reports: test names, values, units, reference ranges
        // For vitals: BP, HR, Temp, SpO2, etc.
        // For medications: drug name, dose, route, frequency
        // For admission: patient name, age, diagnosis
    }}
}}
"""


class DocumentClassifier:
    """Classifies OCR text into medical document categories and extracts structure."""

    def __init__(self, llm_client: GeminiClient):
        self.llm = llm_client

    def classify(self, text: str, page_number: int = 0) -> dict:
        """Classify OCR text and extract structured data."""
        import json

        prompt = CLASSIFY_TEXT_PROMPT.format(text=text[:3000])  # Limit text length

        response = self.llm.generate(
            prompt,
            use_cache=True,
            temperature=0.1,
        )

        try:
            start = response.find("{")
            end = response.rfind("}") + 1
            if start != -1 and end > start:
                result = json.loads(response[start:end])
                result["page_number"] = page_number
                return result
        except json.JSONDecodeError:
            pass

        return {
            "doc_type": "other",
            "confidence": 0.0,
            "page_number": page_number,
            "key_findings": [],
            "structured_data": {},
            "raw_response": response[:500],
        }

    def classify_batch(self, ocr_results: list[dict]) -> list[dict]:
        """Classify multiple OCR results."""
        classified = []
        for result in ocr_results:
            cls = self.classify(result["text"], result["page_number"])
            cls["original_ocr"] = result
            classified.append(cls)
        return classified
