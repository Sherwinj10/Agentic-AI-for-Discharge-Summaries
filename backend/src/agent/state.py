"""
Agent State — Manages the agent's working memory during a discharge summary generation run.

The state accumulates information as the agent processes each page:
- OCR results per page
- Classified document types
- Extracted clinical data
- Generated sections
- Conflicts and flags
"""
from dataclasses import dataclass, field
from typing import Any, Optional
from pathlib import Path


@dataclass
class AgentState:
    """Holds all information the agent has gathered during processing."""

    # ─── Input ────────────────────────────────────────────────────────────
    patient_id: str = ""
    pdf_path: str = ""
    output_dir: str = ""
    ground_truth: str = ""  # Used for learning metrics if present in the data

    # ─── Page Processing ──────────────────────────────────────────────────
    total_pages: int = 0
    page_images: list[str] = field(default_factory=list)        # Paths to extracted images
    page_classifications: list[dict] = field(default_factory=list)  # Doc type per page
    ocr_results: list[dict] = field(default_factory=list)       # Full OCR text per page

    # ─── Organized Clinical Data ──────────────────────────────────────────
    # These get populated as the agent processes different document types
    patient_demographics: dict = field(default_factory=dict)
    admission_details: dict = field(default_factory=dict)
    diagnoses: list[str] = field(default_factory=list)
    vital_signs: list[dict] = field(default_factory=list)
    lab_results: list[dict] = field(default_factory=list)
    medications_admission: list[dict] = field(default_factory=list)
    medications_discharge: list[dict] = field(default_factory=list)
    procedures: list[str] = field(default_factory=list)
    clinical_notes: list[dict] = field(default_factory=list)    # Progress notes, consultations
    investigations: list[dict] = field(default_factory=list)    # Imaging, special tests

    # ─── Generated Sections ───────────────────────────────────────────────
    generated_sections: dict[str, str] = field(default_factory=dict)  # section_name → text

    # ─── Quality Checks ──────────────────────────────────────────────────
    conflicts: dict = field(default_factory=dict)
    medication_reconciliation: dict = field(default_factory=dict)
    drug_interactions: dict = field(default_factory=dict)
    fabrication_check: dict = field(default_factory=dict)
    flags_for_review: list[dict] = field(default_factory=list)

    # ─── Agent Control ────────────────────────────────────────────────────
    current_step: int = 0
    is_complete: bool = False
    error: Optional[str] = None

    def get_all_ocr_text(self) -> str:
        """Get all OCR text concatenated (for summary generation)."""
        texts = []
        for result in self.ocr_results:
            texts.append(f"--- Page {result['page_number']} [{result.get('doc_type', 'unknown')}] ---")
            texts.append(result["text"])
        return "\n\n".join(texts)

    def get_text_by_type(self, doc_type: str) -> list[dict]:
        """Get OCR results filtered by document type."""
        return [r for r in self.ocr_results if r.get("doc_type") == doc_type]

    def get_processing_summary(self) -> str:
        """Get a human-readable summary of what's been processed so far."""
        lines = [
            f"Patient: {self.patient_id}",
            f"Pages: {len(self.ocr_results)}/{self.total_pages} processed",
            f"Document types found: {set(r.get('doc_type', '?') for r in self.ocr_results)}",
            f"Sections generated: {list(self.generated_sections.keys())}",
            f"Conflicts found: {self.conflicts.get('conflict_count', 0) if isinstance(self.conflicts, dict) else len(self.conflicts)}",
            f"Flags for review: {len(self.flags_for_review)}",
        ]
        return "\n".join(lines)

    def to_dict(self) -> dict:
        """Serialize state to dict for logging."""
        return {
            "patient_id": self.patient_id,
            "total_pages": self.total_pages,
            "pages_processed": len(self.ocr_results),
            "doc_types": list(set(r.get("doc_type", "?") for r in self.ocr_results)),
            "sections_generated": list(self.generated_sections.keys()),
            "conflicts": self.conflicts.get("conflict_count", 0) if isinstance(self.conflicts, dict) else len(self.conflicts),
            "flags": len(self.flags_for_review),
            "is_complete": self.is_complete,
            "ground_truth": self.ground_truth,
        }
