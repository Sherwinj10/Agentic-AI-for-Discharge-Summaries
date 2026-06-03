"""
No-Fabrication Guardrail — Ensures every claim in the discharge summary is traceable to a source.

This is critical for clinical safety:
- Every fact must cite which page/document it came from
- Missing data must be explicitly marked as [MISSING]
- The system must NEVER invent clinical information
"""
from src.llm.gemini_client import GeminiClient


VERIFY_PROMPT = """You are a clinical documentation auditor. Your job is to verify that EVERY claim in the draft discharge summary is supported by the source documents.

DRAFT DISCHARGE SUMMARY:
{summary}

SOURCE DOCUMENTS (OCR text from patient record):
{sources}

For EACH claim/fact in the summary, check:
1. Is it directly supported by a source document? If yes, cite the page.
2. Is it a reasonable clinical inference? (e.g., "hemodynamically stable" when vitals are normal)
3. Is it fabricated with no source support?

Respond in JSON:
{{
    "verified_claims": [
        {{"claim": "...", "source_page": <page_number>, "status": "verified"}}
    ],
    "inferred_claims": [
        {{"claim": "...", "basis": "...", "status": "inferred", "acceptable": true/false}}
    ],
    "unsupported_claims": [
        {{"claim": "...", "status": "unsupported", "action": "remove|flag_for_review"}}
    ],
    "missing_required_data": [
        {{"field": "...", "importance": "critical|important|optional"}}
    ],
    "fabrication_risk_score": <0.0 to 1.0>,
    "summary": "Overall assessment of documentation quality"
}}
"""


class NoFabricationGuard:
    """Verifies that discharge summary content is grounded in source documents."""

    def __init__(self, llm_client: GeminiClient):
        self.llm = llm_client

    def verify(self, summary_text: str, source_texts: list[dict]) -> dict:
        """
        Verify a discharge summary against source documents.
        
        Args:
            summary_text: The generated discharge summary
            source_texts: List of dicts with 'page_number' and 'text' keys
            
        Returns:
            Verification report
        """
        import json

        # Build source reference
        sources_str = ""
        for src in source_texts:
            sources_str += f"\n--- Page {src['page_number']} ---\n"
            sources_str += src["text"][:1000] + "\n"

        # Limit total context size
        if len(sources_str) > 8000:
            sources_str = sources_str[:8000] + "\n[TRUNCATED]"

        prompt = VERIFY_PROMPT.format(
            summary=summary_text,
            sources=sources_str,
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
            "error": "Verification failed",
            "raw_response": response[:500],
            "fabrication_risk_score": 1.0,
        }
