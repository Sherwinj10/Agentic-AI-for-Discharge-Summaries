"""
Correction Memory — Stores and retrieves past edits to improve future generations.

This is the "learning" component. It:
1. Records what corrections the doctor made
2. Builds correction patterns (e.g., "always include GCS in neuro patients")
3. Injects these patterns into future generation prompts
"""
import json
from pathlib import Path
from typing import Optional


class CorrectionMemory:
    """Stores correction patterns from doctor edits to improve future summaries."""

    def __init__(self, memory_path: Optional[Path] = None):
        self.memory_path = memory_path or Path("output/correction_memory.json")
        self.corrections: list[dict] = []
        self.patterns: list[str] = []
        self._load()

    def _load(self):
        """Load existing corrections from disk."""
        if self.memory_path.exists():
            with open(self.memory_path, "r") as f:
                data = json.load(f)
                self.corrections = data.get("corrections", [])
                self.patterns = data.get("patterns", [])

    def save(self):
        """Save corrections to disk."""
        self.memory_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.memory_path, "w") as f:
            json.dump({
                "corrections": self.corrections,
                "patterns": self.patterns,
                "total_edits": len(self.corrections),
            }, f, indent=2)

    def add_corrections(self, edits: list[dict], iteration: int):
        """
        Record corrections from a review cycle.
        
        Args:
            edits: List of edit dicts from SimulatedReviewer
            iteration: Which iteration of the learning loop
        """
        for edit in edits:
            self.corrections.append({
                "iteration": iteration,
                **edit,
            })
        
        # Extract patterns from corrections
        self._update_patterns()
        self.save()

    def _update_patterns(self):
        """Analyze corrections to identify recurring patterns."""
        # Count correction types
        type_counts = {}
        section_issues = {}
        
        for corr in self.corrections:
            edit_type = corr.get("type", "unknown")
            section = corr.get("section", "unknown")
            
            type_counts[edit_type] = type_counts.get(edit_type, 0) + 1
            
            if section not in section_issues:
                section_issues[section] = []
            section_issues[section].append(corr.get("reason", ""))

        # Generate pattern rules
        self.patterns = []
        
        for edit_type, count in type_counts.items():
            if count >= 2:  # Pattern if it happened 2+ times
                self.patterns.append(
                    f"RECURRING ISSUE ({edit_type}): This type of error has occurred {count} times. "
                    f"Pay extra attention to avoid {edit_type} errors."
                )
        
        for section, reasons in section_issues.items():
            if len(reasons) >= 2:
                self.patterns.append(
                    f"SECTION ISSUE ({section}): This section has had {len(reasons)} corrections. "
                    f"Common reasons: {'; '.join(set(r for r in reasons if r))}"
                )

    def get_correction_prompt_insert(self) -> str:
        """
        Get a prompt insert that injects learned patterns into the generation prompt.
        This is how the system "learns" from past corrections.
        """
        if not self.patterns:
            return ""
        
        lines = [
            "\n\n=== LEARNED CORRECTIONS (from prior doctor reviews) ===",
            "The following patterns were identified from previous corrections.",
            "Apply these lessons to improve this summary:\n",
        ]
        for i, pattern in enumerate(self.patterns, 1):
            lines.append(f"{i}. {pattern}")
        
        # Also include the most recent specific corrections as examples
        recent = self.corrections[-5:]  # Last 5 corrections
        if recent:
            lines.append("\nRecent specific corrections to learn from:")
            for corr in recent:
                lines.append(
                    f"  - In '{corr.get('section', '?')}': "
                    f"Changed '{corr.get('original', '?')[:80]}' → '{corr.get('edited', '?')[:80]}' "
                    f"(Reason: {corr.get('reason', '?')})"
                )
        
        lines.append("=== END LEARNED CORRECTIONS ===\n")
        return "\n".join(lines)

    def get_stats(self) -> dict:
        """Get statistics about stored corrections."""
        type_counts = {}
        for corr in self.corrections:
            t = corr.get("type", "unknown")
            type_counts[t] = type_counts.get(t, 0) + 1
        
        return {
            "total_corrections": len(self.corrections),
            "patterns_identified": len(self.patterns),
            "correction_types": type_counts,
        }
