"""
Medication Reconciliation — Compare admission medications vs discharge medications.

Flags:
- New medications added during hospital stay
- Medications stopped/discontinued
- Dosage changes
- Changes without documented clinical reason
"""
from src.llm.gemini_client import GeminiClient


RECONCILIATION_PROMPT = """You are a clinical pharmacist performing medication reconciliation.

Compare the ADMISSION medications with the DISCHARGE medications and produce a reconciliation report.

ADMISSION MEDICATIONS:
{admission_meds}

DISCHARGE MEDICATIONS:
{discharge_meds}

ALL CLINICAL NOTES (for context on why changes were made):
{clinical_context}

Produce a reconciliation report in this exact JSON format:
{{
    "continued_medications": [
        {{"name": "...", "admission_dose": "...", "discharge_dose": "...", "notes": "..."}}
    ],
    "new_medications": [
        {{"name": "...", "dose": "...", "frequency": "...", "likely_reason": "...", "source_page": "..."}}
    ],
    "stopped_medications": [
        {{"name": "...", "was_dose": "...", "likely_reason": "...", "needs_review": true/false}}
    ],
    "dose_changes": [
        {{"name": "...", "old_dose": "...", "new_dose": "...", "reason": "...", "needs_review": true/false}}
    ],
    "flags": [
        // Any concerns requiring clinician review
        {{"severity": "high|medium|low", "message": "...", "medication": "..."}}
    ],
    "summary": "Brief plain-language summary of medication changes"
}}
"""


class MedicationReconciliation:
    """Compares admission vs discharge medications and flags discrepancies."""

    def __init__(self, llm_client: GeminiClient):
        self.llm = llm_client

    def reconcile(
        self,
        admission_meds: str,
        discharge_meds: str,
        clinical_context: str = "",
    ) -> dict:
        """
        Perform medication reconciliation.
        
        Args:
            admission_meds: Text describing admission medications
            discharge_meds: Text describing discharge medications  
            clinical_context: Additional clinical notes for context
            
        Returns:
            Reconciliation report as a dict
        """
        import json

        prompt = RECONCILIATION_PROMPT.format(
            admission_meds=admission_meds or "[No admission medications documented]",
            discharge_meds=discharge_meds or "[No discharge medications documented]",
            clinical_context=clinical_context[:2000] or "[No additional context]",
        )

        response = self.llm.generate(prompt, temperature=0.1)

        try:
            start = response.find("{")
            end = response.rfind("}") + 1
            if start != -1 and end > start:
                return json.loads(response[start:end])
        except json.JSONDecodeError:
            pass

        return {
            "error": "Failed to parse reconciliation",
            "raw_response": response[:500],
            "flags": [{"severity": "high", "message": "Medication reconciliation failed — requires manual review"}],
        }
