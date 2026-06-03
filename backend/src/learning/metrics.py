"""
Metrics — Measures improvement between iterations of the learning loop.

Tracks:
1. Edit distance (Levenshtein) between AI output and doctor-edited version
2. Section-level accuracy
3. Overall quality scores
4. Improvement curves over iterations
"""
import json
from typing import Optional


def levenshtein_distance(s1: str, s2: str) -> int:
    """Compute the Levenshtein (edit) distance between two strings."""
    try:
        import Levenshtein
        return Levenshtein.distance(s1, s2)
    except ImportError:
        # Fallback: simple implementation
        if len(s1) < len(s2):
            return levenshtein_distance(s2, s1)
        if len(s2) == 0:
            return len(s1)
        previous_row = range(len(s2) + 1)
        for i, c1 in enumerate(s1):
            current_row = [i + 1]
            for j, c2 in enumerate(s2):
                insertions = previous_row[j + 1] + 1
                deletions = current_row[j] + 1
                substitutions = previous_row[j] + (c1 != c2)
                current_row.append(min(insertions, deletions, substitutions))
            previous_row = current_row
        return previous_row[-1]


def normalized_edit_distance(original: str, edited: str) -> float:
    """
    Compute normalized edit distance (0.0 = identical, 1.0 = completely different).
    
    Lower is better — means fewer edits were needed.
    """
    if not original and not edited:
        return 0.0
    max_len = max(len(original), len(edited))
    if max_len == 0:
        return 0.0
    return levenshtein_distance(original, edited) / max_len


def compute_iteration_metrics(
    ai_summary: str,
    doctor_edited: str,
    edit_count: int,
    quality_score: float,
    iteration: int,
) -> dict:
    """
    Compute all metrics for a single iteration of the learning loop.
    
    Args:
        ai_summary: The AI-generated summary
        doctor_edited: The doctor's edited version
        edit_count: Number of edits the doctor made
        quality_score: Doctor's quality score (1-10)
        iteration: Iteration number
        
    Returns:
        Dict with all metrics
    """
    ned = normalized_edit_distance(ai_summary, doctor_edited)
    
    return {
        "iteration": iteration,
        "edit_distance_raw": levenshtein_distance(ai_summary, doctor_edited),
        "edit_distance_normalized": round(ned, 4),
        "edit_count": edit_count,
        "quality_score": quality_score,
        "ai_summary_length": len(ai_summary),
        "edited_summary_length": len(doctor_edited),
        "similarity_percentage": round((1 - ned) * 100, 2),
    }


def generate_improvement_report(all_metrics: list[dict]) -> str:
    """
    Generate a human-readable report showing improvement across iterations.
    
    Args:
        all_metrics: List of metrics dicts from each iteration
        
    Returns:
        Formatted report string
    """
    if not all_metrics:
        return "No metrics available."

    lines = [
        "=" * 60,
        "  LEARNING LOOP — IMPROVEMENT REPORT",
        "=" * 60,
        "",
        f"  Total Iterations: {len(all_metrics)}",
        "",
        "  Iter | Edit Dist (norm) | Edits | Quality | Similarity",
        "  " + "-" * 55,
    ]

    for m in all_metrics:
        lines.append(
            f"  {m['iteration']:4d} | "
            f"{m['edit_distance_normalized']:16.4f} | "
            f"{m['edit_count']:5d} | "
            f"{m['quality_score']:7.1f} | "
            f"{m['similarity_percentage']:7.2f}%"
        )

    # Compute improvement
    if len(all_metrics) >= 2:
        first = all_metrics[0]
        last = all_metrics[-1]
        
        ed_improvement = first["edit_distance_normalized"] - last["edit_distance_normalized"]
        quality_improvement = last["quality_score"] - first["quality_score"]
        similarity_improvement = last["similarity_percentage"] - first["similarity_percentage"]
        
        lines.extend([
            "",
            "  " + "-" * 55,
            f"  Improvement (first → last):",
            f"    Edit Distance:  {ed_improvement:+.4f} ({'↓ improved' if ed_improvement > 0 else '↑ worsened'})",
            f"    Quality Score:  {quality_improvement:+.1f} ({'↑ improved' if quality_improvement > 0 else '↓ worsened'})",
            f"    Similarity:     {similarity_improvement:+.2f}% ({'↑ improved' if similarity_improvement > 0 else '↓ worsened'})",
        ])

    lines.append("\n" + "=" * 60)
    return "\n".join(lines)
