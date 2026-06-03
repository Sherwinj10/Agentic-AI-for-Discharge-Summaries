"""
Simulated Reviewer — Acts as a doctor editing the generated discharge summary.

This simulates a doctor reviewing and correcting the AI-generated summary.
It has a hidden "editing policy" that makes specific types of corrections:
1. Adds missing clinical details the AI missed
2. Corrects medical terminology
3. Restructures sections for better clinical flow
4. Removes any fabricated information
5. Adds discharge instructions the AI didn't include
"""
from src.llm.gemini_client import GeminiClient


REVIEWER_PROMPT = """You are an experienced physician reviewing an AI-generated discharge summary. 
You have access to the original source documents.

Your job: Edit the summary to make it clinically accurate and complete.

EDITING POLICY (apply these corrections):
1. ADD any missing clinical details from the source documents
2. CORRECT medical terminology errors or imprecise language
3. RESTRUCTURE sections that are poorly organized
4. REMOVE any information not supported by source documents
5. ENSURE medication list matches the source exactly (name, dose, frequency, duration)
6. ADD proper follow-up instructions if missing
7. ENSURE diagnosis is stated precisely with ICD-compatible language
8. ADD relevant investigation results that were missed
9. CORRECT vital signs if transcription errors are found
10. ENSURE the "Condition at Discharge" section is present and accurate

AI-GENERATED SUMMARY:
{summary}

SOURCE DOCUMENTS:
{source_docs}

Provide your EDITED version of the discharge summary. Make it clinically complete and accurate.
Also provide a JSON block at the end listing your changes:

```json
{{
    "edits": [
        {{
            "type": "addition|correction|removal|restructure",
            "section": "which section",
            "original": "what was there (or 'missing')",
            "edited": "what you changed it to",
            "reason": "clinical reason for the edit"
        }}
    ],
    "edit_count": <number>,
    "overall_quality_score": <1-10>,
    "feedback": "Brief overall feedback to the AI"
}}
```
"""


class SimulatedReviewer:
    """Simulates a doctor reviewing and editing the discharge summary."""

    def __init__(self, llm_client: GeminiClient):
        self.llm = llm_client

    def review(self, summary: str, source_docs: str) -> dict:
        """
        Review and edit a discharge summary.
        
        Args:
            summary: The AI-generated discharge summary
            source_docs: OCR text from source documents
            
        Returns:
            Dict with edited_summary, edits list, and feedback
        """
        import json

        prompt = REVIEWER_PROMPT.format(
            summary=summary,
            source_docs=source_docs[:10000],
        )

        response = self.llm.generate(
            prompt,
            temperature=0.3,
            use_cache=False,
        )

        # Split response into edited summary and JSON edits
        json_start = response.rfind("```json")
        json_end = response.rfind("```", json_start + 7)

        edited_summary = response
        edits_data = {}

        if json_start != -1 and json_end != -1:
            edited_summary = response[:json_start].strip()
            json_str = response[json_start + 7:json_end].strip()
            try:
                edits_data = json.loads(json_str)
            except json.JSONDecodeError:
                edits_data = {"error": "Could not parse edits JSON"}

        return {
            "edited_summary": edited_summary,
            "edits": edits_data.get("edits", []),
            "edit_count": edits_data.get("edit_count", 0),
            "quality_score": edits_data.get("overall_quality_score", 0),
            "feedback": edits_data.get("feedback", ""),
        }
