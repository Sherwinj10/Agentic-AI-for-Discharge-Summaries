"""
Trace Logger — Step-by-step observability for the agent's reasoning process.

Records every Thought → Action → Observation cycle so we can:
1. Debug agent behavior
2. Show the reasoning chain in the video demo
3. Verify no-fabrication guardrails
"""
import json
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Optional


class TraceLogger:
    """Records and persists the full agent execution trace."""

    def __init__(self, output_dir: Path, patient_id: str):
        self.output_dir = output_dir
        self.patient_id = patient_id
        self.steps: list[dict] = []
        self.start_time = time.time()
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def log_step(
        self,
        step_number: int,
        thought: str,
        action: str,
        action_input: Any,
        observation: str,
        duration_ms: Optional[float] = None,
    ):
        """Log a single Thought → Action → Observation cycle."""
        entry = {
            "step": step_number,
            "timestamp": datetime.now().isoformat(),
            "thought": thought,
            "action": action,
            "action_input": _serialize(action_input),
            "observation": observation[:2000],  # Truncate long observations
            "duration_ms": duration_ms,
        }
        self.steps.append(entry)
        
        # Print to console for live observability
        print(f"\n{'='*60}")
        print(f"📍 Step {step_number}")
        print(f"{'='*60}")
        print(f"💭 Thought: {thought[:200]}")
        print(f"🔧 Action:  {action}")
        if isinstance(action_input, dict):
            for k, v in action_input.items():
                print(f"   {k}: {str(v)[:100]}")
        print(f"👁️  Result:  {observation[:200]}...")
        if duration_ms:
            print(f"⏱️  Time:    {duration_ms:.0f}ms")
        print(f"{'='*60}\n")

    def log_error(self, step_number: int, action: str, error: str):
        """Log a failed action."""
        entry = {
            "step": step_number,
            "timestamp": datetime.now().isoformat(),
            "error": True,
            "action": action,
            "error_message": error,
        }
        self.steps.append(entry)
        print(f"\n❌ Step {step_number} ERROR in {action}: {error}\n")

    def log_final_summary(self, summary: str, metadata: dict):
        """Log the final generated discharge summary."""
        entry = {
            "type": "final_output",
            "timestamp": datetime.now().isoformat(),
            "total_steps": len(self.steps),
            "total_duration_seconds": time.time() - self.start_time,
            "summary_length": len(summary),
            "metadata": metadata,
        }
        self.steps.append(entry)

    def save(self) -> Path:
        """Save the trace to a JSON file."""
        output_path = self.output_dir / "step_trace.json"
        with open(output_path, "w") as f:
            json.dump(
                {
                    "patient_id": self.patient_id,
                    "run_timestamp": datetime.now().isoformat(),
                    "total_steps": len(self.steps),
                    "total_duration_seconds": time.time() - self.start_time,
                    "steps": self.steps,
                },
                f,
                indent=2,
            )
        print(f"📄 Trace saved to {output_path}")
        return output_path

    def get_summary(self) -> str:
        """Get a human-readable summary of the trace."""
        lines = [f"Agent Trace for Patient: {self.patient_id}"]
        lines.append(f"Total Steps: {len(self.steps)}")
        lines.append(f"Duration: {time.time() - self.start_time:.1f}s")
        lines.append("")
        for step in self.steps:
            if step.get("error"):
                lines.append(f"  ❌ Step {step['step']}: ERROR in {step['action']}")
            elif step.get("type") == "final_output":
                lines.append(f"  ✅ Final Output Generated")
            else:
                lines.append(f"  Step {step['step']}: {step['action']}")
        return "\n".join(lines)


def _serialize(obj: Any) -> Any:
    """Make an object JSON-serializable."""
    if isinstance(obj, (str, int, float, bool, type(None))):
        return obj
    if isinstance(obj, dict):
        return {k: _serialize(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_serialize(item) for item in obj]
    if isinstance(obj, Path):
        return str(obj)
    return str(obj)
