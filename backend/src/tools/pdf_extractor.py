"""
PDF Extractor — Converts PDF pages to images and performs OCR using Gemini Vision.

This is the core data ingestion tool. It:
1. Extracts individual pages from the scanned PDF as images (using PyMuPDF)
2. Sends each image to Gemini Vision for OCR
3. Caches results to avoid re-processing
4. Returns structured text per page
"""
import fitz  # PyMuPDF
from pathlib import Path
from PIL import Image
import io
from typing import Optional

from src.llm.gemini_client import GeminiClient
from src.utils.config import OCR_IMAGE_MAX_WIDTH


# ─── OCR Prompt ──────────────────────────────────────────────────────────────
OCR_PROMPT = """You are an expert medical document OCR system. Extract ALL text from this scanned medical document image.

RULES:
1. Preserve the document structure (headings, tables, lists, sections).
2. For handwritten text, do your best to transcribe accurately. If a word is illegible, write [ILLEGIBLE].
3. For tables, use markdown table format with | separators.
4. For checkboxes, use [✓] for checked and [ ] for unchecked.
5. Include ALL numbers, dates, times, and medical values exactly as they appear.
6. Preserve abbreviations as-is (e.g., BP, HR, RR, SpO2, GCS).
7. Note any stamps, signatures, or printed headers.
8. If this is a printed lab report, maintain the exact format with test names, values, units, and reference ranges.

OUTPUT FORMAT:
Start with a one-line document type tag: [DOC_TYPE: <type>]
Where <type> is one of: discharge_summary, admission_form, er_observation_chart, progress_notes, 
doctor_orders, nursing_assessment, lab_report, consultation_sheet, medication_chart, 
vital_signs_chart, consent_form, investigation_report, graphic_tpr_chart, other

Then provide the full extracted text.
"""

# Simpler prompt for classifying pages without full OCR
CLASSIFY_PROMPT = """Look at this scanned medical document image and tell me:
1. What type of document is it? (e.g., admission form, lab report, progress note, etc.)
2. Is it mostly printed text, handwritten, or a chart/graph?
3. Is it a blank or nearly empty page?

Reply in this exact JSON format:
{"doc_type": "...", "content_type": "printed|handwritten|chart|blank", "has_useful_data": true/false, "brief_description": "..."}
"""


class PDFExtractor:
    """Extracts and OCRs pages from scanned medical PDFs."""

    def __init__(self, llm_client: GeminiClient):
        self.llm = llm_client

    def get_page_count(self, pdf_path: str | Path) -> int:
        """Get total number of pages in the PDF."""
        doc = fitz.open(str(pdf_path))
        count = len(doc)
        doc.close()
        return count

    def extract_page_image(
        self, pdf_path: str | Path, page_number: int, output_dir: Optional[Path] = None,
        dpi: int = 200
    ) -> Path:
        """
        Extract a single page from the PDF as a PNG image.
        
        Args:
            pdf_path: Path to the PDF file
            page_number: 1-indexed page number
            output_dir: Where to save the image (defaults to same dir as PDF)
            dpi: Resolution for the extracted image
            
        Returns:
            Path to the saved PNG image
        """
        pdf_path = Path(pdf_path)
        if output_dir is None:
            output_dir = pdf_path.parent / "pages"
        output_dir.mkdir(parents=True, exist_ok=True)

        doc = fitz.open(str(pdf_path))
        page = doc[page_number - 1]  # fitz is 0-indexed

        # Render page to image
        zoom = dpi / 72  # 72 is default DPI
        mat = fitz.Matrix(zoom, zoom)
        pix = page.get_pixmap(matrix=mat)

        # Save as PNG
        img_path = output_dir / f"page_{page_number:03d}.png"
        pix.save(str(img_path))
        doc.close()

        return img_path

    def extract_all_pages(self, pdf_path: str | Path, output_dir: Optional[Path] = None, dpi: int = 200) -> list[Path]:
        """Extract ALL pages from the PDF as images."""
        page_count = self.get_page_count(pdf_path)
        images = []
        for i in range(1, page_count + 1):
            img_path = self.extract_page_image(pdf_path, i, output_dir, dpi)
            images.append(img_path)
            print(f"  📸 Extracted page {i}/{page_count}")
        return images

    def classify_page(self, image_path: str | Path) -> dict:
        """
        Quickly classify a page without doing full OCR.
        Returns doc_type, content_type, has_useful_data, brief_description.
        """
        import json
        response = self.llm.generate_with_image(
            CLASSIFY_PROMPT,
            str(image_path),
            use_cache=True,
            temperature=0.1,
        )
        # Parse JSON response
        try:
            # Find JSON in the response
            start = response.find("{")
            end = response.rfind("}") + 1
            if start != -1 and end > start:
                return json.loads(response[start:end])
        except json.JSONDecodeError:
            pass
        
        # Fallback if JSON parsing fails
        return {
            "doc_type": "other",
            "content_type": "unknown",
            "has_useful_data": True,
            "brief_description": response[:200],
        }

    def ocr_page(self, image_path: str | Path) -> dict:
        """
        Perform full OCR on a single page image using Gemini Vision.
        
        Returns:
            dict with keys: page_number, doc_type, text, image_path
        """
        image_path = Path(image_path)
        
        # Extract page number from filename
        page_num = int(image_path.stem.split("_")[-1])

        response = self.llm.generate_with_image(
            OCR_PROMPT,
            str(image_path),
            use_cache=True,
            temperature=0.1,
        )

        # Parse doc_type from the response
        doc_type = "other"
        text = response
        if response.startswith("[DOC_TYPE:"):
            first_line_end = response.find("\n")
            if first_line_end != -1:
                type_tag = response[:first_line_end].strip()
                doc_type = type_tag.replace("[DOC_TYPE:", "").replace("]", "").strip()
                text = response[first_line_end + 1:].strip()

        return {
            "page_number": page_num,
            "doc_type": doc_type,
            "text": text,
            "image_path": str(image_path),
        }

    def ocr_pages(self, image_paths: list[Path]) -> list[dict]:
        """OCR multiple pages. Returns list of page results."""
        results = []
        total = len(image_paths)
        for i, img_path in enumerate(image_paths, 1):
            print(f"  🔍 OCR page {i}/{total}: {img_path.name}")
            result = self.ocr_page(img_path)
            results.append(result)
        return results

    def smart_extract(self, pdf_path: str | Path, output_dir: Optional[Path] = None) -> dict:
        """
        Smart extraction pipeline:
        1. Extract all page images
        2. Classify each page (cheap — just identifies doc type)
        3. Only do full OCR on pages with useful data
        4. Return organized results grouped by document type
        
        This saves API calls by skipping blank/duplicate pages.
        """
        pdf_path = Path(pdf_path)
        if output_dir is None:
            output_dir = pdf_path.parent / "pages"

        # Step 1: Extract all page images
        print("📸 Extracting page images...")
        images = self.extract_all_pages(pdf_path, output_dir)
        print(f"   Extracted {len(images)} pages.\n")

        # Step 2: Classify each page
        print("🏷️  Classifying pages...")
        classifications = []
        for i, img_path in enumerate(images, 1):
            print(f"  Classifying page {i}/{len(images)}: ", end="")
            cls = self.classify_page(img_path)
            cls["page_number"] = i
            cls["image_path"] = str(img_path)
            classifications.append(cls)
            print(f"{cls['doc_type']} ({'✓ useful' if cls['has_useful_data'] else '✗ skip'})")
        
        # Step 3: OCR only useful pages
        useful_pages = [c for c in classifications if c["has_useful_data"]]
        print(f"\n📝 Running full OCR on {len(useful_pages)}/{len(images)} pages...")
        
        ocr_results = []
        for c in useful_pages:
            img_path = Path(c["image_path"])
            result = self.ocr_page(img_path)
            result["classification"] = c
            ocr_results.append(result)

        # Step 4: Organize by document type
        organized = {}
        for result in ocr_results:
            doc_type = result["doc_type"]
            if doc_type not in organized:
                organized[doc_type] = []
            organized[doc_type].append(result)

        return {
            "total_pages": len(images),
            "useful_pages": len(useful_pages),
            "skipped_pages": len(images) - len(useful_pages),
            "classifications": classifications,
            "ocr_results": ocr_results,
            "organized_by_type": organized,
        }
