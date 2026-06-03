from fastapi import FastAPI, HTTPException, UploadFile, File, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from pathlib import Path
import json
import os
import uuid

# Import the orchestrator and client
from src.utils.config import DATA_DIR, OUTPUT_DIR
from src.llm.gemini_client import GeminiClient
from src.agent.orchestrator import Orchestrator

app = FastAPI(title="DScribe API")

# Allow CORS for frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

PROJECT_ROOT = Path(__file__).resolve().parent

@app.post("/api/upload")
async def upload_patient_record(file: UploadFile = File(...)):
    """Upload a PDF and synchronously run the extraction agent."""
    if not file.filename.endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are supported.")
        
    # Generate a unique patient ID (or clean the filename)
    patient_id = file.filename.replace(".pdf", "").replace(" ", "_").lower()
    
    # Create patient data directory
    patient_dir = DATA_DIR / patient_id
    patient_dir.mkdir(parents=True, exist_ok=True)
    
    pdf_path = patient_dir / file.filename
    
    # Save the file
    content = await file.read()
    with open(pdf_path, "wb") as f:
        f.write(content)
        
    output_dir = OUTPUT_DIR / patient_id
    
    # Run the pipeline synchronously so the frontend can show a loading spinner
    # and wait for the response (since we have multiple API keys, it will finish)
    try:
        print(f"🚀 Starting extraction for {patient_id}...")
        llm = GeminiClient()
        agent = Orchestrator(llm)
        result = agent.run(pdf_path, patient_id, output_dir)
        
        if not result["success"]:
            raise HTTPException(status_code=500, detail=result["error"])
            
        return {"patient_id": patient_id, "status": "success"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/patients")
def get_patients():
    """List all processed patients in the output directory."""
    if not OUTPUT_DIR.exists():
        return {"patients": []}
    
    patients = []
    for d in OUTPUT_DIR.iterdir():
        if d.is_dir() and (d / "discharge_summary.md").exists():
            patients.append({
                "id": d.name,
                "name": d.name.replace("_", " ").title()
            })
    return {"patients": patients}

@app.get("/api/summary/{patient_id}")
def get_summary(patient_id: str):
    """Get the markdown summary and any trace data for a specific patient."""
    patient_dir = OUTPUT_DIR / patient_id
    summary_file = patient_dir / "discharge_summary.md"
    
    if not summary_file.exists():
        raise HTTPException(status_code=404, detail="Summary not found")
        
    with open(summary_file, "r") as f:
        summary_md = f.read()
        
    return {
        "patient_id": patient_id,
        "summary": summary_md
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app:app", host="0.0.0.0", port=8000, reload=True)
