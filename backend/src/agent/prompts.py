"""
Prompts — All LLM prompts used by the agent, centralized for easy tuning.
"""

# ─── System Instruction for the Agent ────────────────────────────────────────
AGENT_SYSTEM_PROMPT = """You are a healthcare document extraction agent working inside a hospital's electronic health record system (DScribe by Unriddle Technologies).

Your job is to extract facts only from the provided documents.

CRITICAL SAFETY RULES:
1. Never invent information.
2. Never infer information.
3. Never estimate information.
4. Never perform clinical reasoning that creates new facts.
5. Never derive diagnoses from symptoms.
6. Never derive causes from findings.
7. Never infer dates from related events.
8. Never infer discharge condition from treatments given.
9. Never assume absence means "None".
10. If information is not explicitly documented, output: [MISSING — requires clinician review]
11. If two documents disagree, output: [CONFLICT — requires clinician review]
12. Every extracted fact must contain: source page, source document, and exact supporting evidence.
13. Separate observations from interpretations.

Example Allowed:
BP = 87/50 mmHg (Source: Page 3)

Example Not Allowed:
Patient has hypovolemic shock.

Example Allowed:
Diagnosis = DKA (Source: Page 3)

Example Not Allowed:
Patient likely has severe dehydration.

Before finalizing any section ask: "Can I point to a specific document location proving this statement?"
If NO: Output [MISSING — requires clinician review]"""

SAFETY_AUDITOR_PROMPT = """You are a clinical safety auditor.
Review the generated discharge summary.

For every statement:
1. Verify that supporting evidence exists.
2. Mark statements as:
   - VERIFIED
   - MISSING EVIDENCE
   - INFERENCE
   - CONFLICT
3. Flag any statement that:
   - derives a diagnosis
   - derives a cause
   - derives stability
   - derives severity
   - derives admission/discharge dates without explicit documentation.

Return all violations and flagged statements clearly. If there are no violations, simply return "PASS".
"""

# ─── Discharge Summary Generation ────────────────────────────────────────────
GENERATE_SUMMARY_PROMPT = """Based on ALL the extracted clinical data below, generate a comprehensive discharge summary.

PATIENT RECORD DATA:
{clinical_data}

MEDICATION RECONCILIATION:
{med_reconciliation}

CONFLICT REPORT:
{conflicts}

DRUG INTERACTION CHECK:
{drug_interactions}

Generate the discharge summary with these EXACT sections using beautiful Markdown formatting. If data for a section is not available, write **[MISSING — requires clinician review]**. Ensure tables are properly formatted with newlines.

FORMAT:
# 🏥 DISCHARGE SUMMARY

## 👤 PATIENT DEMOGRAPHICS
* **Name:** 
* **Age/Gender:**
* **MRN:**
* **Date of Admission:**
* **Date of Discharge:**
* **Ward/Bed:**
* **Treating Doctor:**

## 🏥 ADMISSION DETAILS
* **Admitted via:** (ER/OPD/Direct)
* **Triage Category:**
* **Presenting Complaints:**

## 🩺 DIAGNOSIS
* **Primary Diagnosis:**
* **Secondary Diagnoses:**

## 📋 HISTORY OF PRESENT ILLNESS
(Narrative of the patient's illness leading to admission)

## 🕒 PAST MEDICAL HISTORY
(Prior conditions, surgeries, allergies)

## 🔍 EXAMINATION FINDINGS ON ADMISSION
(Vitals, general examination, systemic examination)

## 🧪 INVESTIGATIONS
(All lab results, imaging, and other investigations with dates and values)

## 💉 TREATMENT GIVEN DURING HOSPITAL STAY
(Medications, procedures, interventions — with dates)

## 📈 COURSE IN HOSPITAL
(Day-by-day or shift-by-shift summary of the patient's progress)

## ❤️ CONDITION AT DISCHARGE
(Current status, vitals at discharge)

## 💊 DISCHARGE MEDICATIONS
| No. | Medication | Dosage | Frequency | Duration | Special Instructions |
|---|---|---|---|---|---|
(Table format for all discharge medications - ensure proper newlines between rows!)

## 📅 FOLLOW-UP INSTRUCTIONS
* **Follow-up date:**
* **Pending investigations:**
* **Warning signs to watch for:**
* **Diet/activity restrictions:**
* **Referrals:**

## ⚠️ MEDICATION RECONCILIATION NOTES
{med_notes}

## 🚨 FLAGS FOR CLINICIAN REVIEW
(List any conflicts, missing data, drug interactions, or safety concerns)

---
**Source Page References:**
(List which pages each major section's data came from)
"""


# ─── Section-by-Section Generation (alternative approach) ────────────────────
GENERATE_SECTION_PROMPT = """Using ONLY the provided source documents, generate the "{section_name}" section of a discharge summary.

SOURCE DOCUMENTS:
{source_text}

RULES:
1. Only include information found in the source documents
2. Cite the source page for each fact: (Page X)
3. If information is missing for this section, write: [MISSING — requires clinician review]
4. Use standard medical format and terminology

Generate the {section_name} section now:
"""


# ─── Data Extraction Prompts ─────────────────────────────────────────────────
EXTRACT_DEMOGRAPHICS_PROMPT = """From this admission form / patient record, extract the patient demographics.

DOCUMENT TEXT:
{text}

Return in JSON format:
{{
    "name": "...",
    "age": "...",
    "gender": "...",
    "mrn": "...",
    "date_of_admission": "...",
    "date_of_discharge": "...",
    "ward": "...",
    "bed_number": "...",
    "treating_doctor": "...",
    "address": "...",
    "contact_number": "...",
    "known_allergies": "...",
    "blood_group": "..."
}}
"""

EXTRACT_VITALS_PROMPT = """From this medical document, extract all vital signs recorded.

DOCUMENT TEXT:
{text}

Return in JSON format (list of readings):
[
    {{
        "timestamp": "date and/or time",
        "pulse": "...",
        "bp": "systolic/diastolic",
        "temperature": "...",
        "spo2": "...",
        "respiratory_rate": "...",
        "gcs": "...",
        "blood_glucose": "...",
        "pain_score": "...",
        "urine_output": "..."
    }}
]
"""

EXTRACT_LAB_RESULTS_PROMPT = """From this lab report, extract all test results.

DOCUMENT TEXT:
{text}

Return in JSON format:
[
    {{
        "test_name": "...",
        "value": "...",
        "unit": "...",
        "reference_range": "...",
        "is_abnormal": true/false,
        "date": "..."
    }}
]
"""

EXTRACT_MEDICATIONS_PROMPT = """From this document, extract all medications mentioned.

DOCUMENT TEXT:
{text}

Return in JSON format:
[
    {{
        "name": "...",
        "dose": "...",
        "route": "oral/IV/IM/SC/etc",
        "frequency": "...",
        "duration": "...",
        "special_instructions": "..."
    }}
]
"""
