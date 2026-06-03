"""
Main Entry Point — Run the agentic discharge summary system on a patient record.

Usage:
    python main.py                           # Process default patient_2
    python main.py --patient patient_2       # Specify patient
    python main.py --pdf path/to/file.pdf    # Specify PDF directly
"""
import argparse
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).resolve().parent))

from src.utils.config import validate_config, DATA_DIR, OUTPUT_DIR
from src.llm.gemini_client import GeminiClient
from src.agent.orchestrator import Orchestrator


def main():
    parser = argparse.ArgumentParser(
        description="Agentic Discharge Summary Generator — DScribe by Unriddle Technologies"
    )
    parser.add_argument(
        "--patient", 
        default="patient_2",
        help="Patient ID (must have a folder in data/)"
    )
    parser.add_argument(
        "--pdf",
        default=None,
        help="Direct path to PDF (overrides --patient)"
    )
    parser.add_argument(
        "--output",
        default=None,
        help="Output directory (defaults to output/<patient_id>)"
    )
    args = parser.parse_args()

    # Validate configuration
    if not validate_config():
        print("\n❌ Fix configuration issues above and try again.")
        print("   Hint: Copy .env.example to .env and add your GEMINI_API_KEY")
        sys.exit(1)

    # Determine PDF path
    if args.pdf:
        pdf_path = Path(args.pdf)
    else:
        patient_dir = DATA_DIR / args.patient
        pdfs = list(patient_dir.glob("*.pdf"))
        if not pdfs:
            print(f"❌ No PDF found in {patient_dir}")
            sys.exit(1)
        pdf_path = pdfs[0]

    # Determine output directory
    output_dir = Path(args.output) if args.output else OUTPUT_DIR / args.patient

    print(f"\n🏥 DScribe Agentic Discharge Summary System")
    print(f"   Patient: {args.patient}")
    print(f"   PDF:     {pdf_path}")
    print(f"   Output:  {output_dir}\n")

    # Initialize and run
    llm = GeminiClient()
    agent = Orchestrator(llm)
    result = agent.run(pdf_path, args.patient, output_dir)

    if result["success"]:
        print(f"\n🎉 Success! Check the output at:")
        print(f"   📄 Summary:  {result['summary_path']}")
        print(f"   📊 Data:     {result['data_path']}")
        print(f"   🔍 Trace:    {result['trace_path']}")
        print(f"   📡 API calls: {result['api_calls']}")
    else:
        print(f"\n❌ Failed: {result['error']}")
        sys.exit(1)


if __name__ == "__main__":
    main()
