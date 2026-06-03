"""
Drug Interaction Checker — Mock tool that simulates checking for drug-drug interactions.

In production, this would connect to a real drug interaction database (e.g., DrugBank, RxNorm).
For the demo, we use a hardcoded set of known interactions relevant to the patient's medications.
"""

# Known drug interactions (simplified for demo)
# Source: common clinical drug interaction references
KNOWN_INTERACTIONS = {
    ("ofloxacin", "antacid"): {
        "severity": "moderate",
        "description": "Antacids reduce ofloxacin absorption. Take ofloxacin 2 hours before or 6 hours after antacids.",
    },
    ("pantoprazole", "clopidogrel"): {
        "severity": "high",
        "description": "PPIs may reduce the antiplatelet effect of clopidogrel.",
    },
    ("metformin", "contrast_dye"): {
        "severity": "high",
        "description": "Metformin should be held before and after contrast dye procedures due to lactic acidosis risk.",
    },
    ("insulin", "metformin"): {
        "severity": "low",
        "description": "Both lower blood sugar. Monitor for hypoglycemia.",
    },
    ("ondansetron", "metoclopramide"): {
        "severity": "moderate",
        "description": "Both affect serotonin pathways. Monitor for serotonin syndrome symptoms.",
    },
    ("loperamide", "ofloxacin"): {
        "severity": "moderate",
        "description": "Loperamide may be contraindicated in infectious diarrhea. Ensure infection is ruled out before use.",
    },
}

# Common drug name normalization
DRUG_ALIASES = {
    "raciper": "pantoprazole",
    "pan": "pantoprazole",
    "emeset": "ondansetron",
    "oflox tz": "ofloxacin",
    "oflox": "ofloxacin",
    "meftal spas": "mefenamic_acid",
    "lopiramide": "loperamide",
    "lopiramid": "loperamide",
    "m strong": "multivitamin",
    "zedott": "ursodeoxycholic_acid",
    "entro": "saccharomyces_boulardii",
    "insulin": "insulin",
    "metformin": "metformin",
}


class DrugInteractionChecker:
    """Checks for known drug-drug interactions from a list of medications."""

    def check_interactions(self, medication_names: list[str]) -> dict:
        """
        Check for drug-drug interactions between a list of medications.
        
        Args:
            medication_names: List of medication names (can be brand or generic)
            
        Returns:
            Dict with found interactions and summary
        """
        # Normalize drug names
        normalized = []
        for name in medication_names:
            name_lower = name.lower().strip().replace("tab.", "").replace("tab ", "").strip()
            generic = DRUG_ALIASES.get(name_lower, name_lower)
            normalized.append((name, generic))

        # Check all pairs
        interactions_found = []
        checked_pairs = set()

        for i, (orig_a, gen_a) in enumerate(normalized):
            for j, (orig_b, gen_b) in enumerate(normalized):
                if i >= j:
                    continue
                pair = tuple(sorted([gen_a, gen_b]))
                if pair in checked_pairs:
                    continue
                checked_pairs.add(pair)

                interaction = KNOWN_INTERACTIONS.get(pair)
                if interaction:
                    interactions_found.append({
                        "drug_a": orig_a,
                        "drug_b": orig_b,
                        "generic_a": gen_a,
                        "generic_b": gen_b,
                        **interaction,
                    })

        return {
            "medications_checked": [name for name, _ in normalized],
            "interactions_found": interactions_found,
            "interaction_count": len(interactions_found),
            "high_severity_count": sum(1 for i in interactions_found if i["severity"] == "high"),
        }
