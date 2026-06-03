"""
Conflict Detector — Identifies contradictions across different source notes.

In hospital records, different documents may record conflicting information:
- Different diagnosis names across notes
- Conflicting vital signs
- Medication discrepancies between orders and administration records
"""
from src.llm.gemini_client import GeminiClient


CONFLICT_PROMPT = """You are a clinical documentation analyst. Review these excerpts from different documents in the SAME patient's record and identify any conflicts or contradictions.

DOCUMENTS:
{documents}

Look for:
1. Conflicting diagnoses or clinical impressions
2. Vital sign values that don't match between documents recorded at the same time
3. Medication discrepancies (different doses/frequencies in different documents)
4. Conflicting dates (admission date, procedure dates, etc.)
5. Contradictory clinical findings
6. Discharge Against Medical Advice (DAMA): Flag if the patient was discharged DAMA but there is no documented clinical rationale in the notes.
7. Pending Results: Flag any lab or investigation results that were ordered/pending in the ER or admission but have no documented result or follow-up elsewhere in the file.

Respond in JSON:
{{
    "conflicts": [
        {{
            "type": "diagnosis|vitals|medication|date|clinical_finding",
            "description": "What the conflict is",
            "source_a": {{"page": <int>, "says": "..."}},
            "source_b": {{"page": <int>, "says": "..."}},
            "severity": "high|medium|low",
            "recommendation": "How to resolve (e.g., use most recent, flag for review)"
        }}
    ],
    "conflict_count": <int>,
    "overall_consistency": "consistent|minor_inconsistencies|significant_conflicts"
}}
"""


class ConflictDetector:
    """Detects contradictions across different source documents."""

    def __init__(self, llm_client: GeminiClient):
        self.llm = llm_client

    def detect(self, documents: list[dict]) -> dict:
        """
        Check for conflicts across documents.
        
        Args:
            documents: List of dicts with 'page_number', 'doc_type', and 'text' keys
            
        Returns:
            Conflict report
        """
        import json

        docs_str = ""
        for doc in documents:
            docs_str += f"\n--- Page {doc['page_number']} ({doc.get('doc_type', 'unknown')}) ---\n"
            docs_str += doc["text"][:800] + "\n"

        if len(docs_str) > 8000:
            docs_str = docs_str[:8000] + "\n[TRUNCATED]"

        prompt = CONFLICT_PROMPT.format(documents=docs_str)

        response = self.llm.generate(prompt, temperature=0.1)

        try:
            start = response.find("{")
            end = response.rfind("}") + 1
            if start != -1 and end > start:
                return json.loads(response[start:end])
        except json.JSONDecodeError:
            pass

        return {
            "error": "Conflict detection failed",
            "raw_response": response[:500],
            "conflicts": [],
            "conflict_count": 0,
        }
