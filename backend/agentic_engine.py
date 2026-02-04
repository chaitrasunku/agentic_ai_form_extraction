import numpy as np
import cv2
import pytesseract
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass
from enum import Enum
import re
import logging
import os

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Set Tesseract path explicitly for Windows
if os.name == 'nt':  # Windows
    tesseract_path = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
    if os.path.exists(tesseract_path):
        pytesseract.pytesseract.tesseract_cmd = tesseract_path
        logger.info(f"Tesseract path set to: {tesseract_path}")
    else:
        logger.warning(f"Tesseract not found at {tesseract_path}")

class ConfidenceLevel(Enum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"

@dataclass
class ExtractedField:
    name: str
    value: Any
    confidence: ConfidenceLevel
    source: str  # "ocr", "database", "inferred"
    bbox: Optional[Tuple[int, int, int, int]] = None
    reasoning: str = ""

@dataclass
class DocumentSection:
    name: str
    bbox: Tuple[int, int, int, int]  # (x, y, width, height)
    fields: List[str]
    confidence_weight: float = 1.0

class AgenticFormProcessor:
    """
    Backend Agentic AI Engine for Form Processing
    Handles real OCR extraction, confidence scoring, and intelligent reasoning
    """
    
    def __init__(self):
        self.confidence_thresholds = {
            'high': 0.8,
            'medium': 0.6,
            'low': 0.3
        }
        
        # Define form sections with their expected fields (including account holders)
        self.form_sections = [
            DocumentSection(
                name="Investor Details",
                bbox=(50, 100, 400, 150),
                fields=["first_account_holder", "second_account_holder", "third_account_holder", "guardian_name", "pan", "kyc_status"]
            ),
            DocumentSection(
                name="Folio & PAN",
                bbox=(50, 300, 400, 100),
                fields=["folio_number", "pan"]
            ),
            DocumentSection(
                name="Redemption Details",
                bbox=(50, 450, 400, 150),
                fields=["units", "amount", "scheme"]
            ),
            DocumentSection(
                name="Bank Details",
                bbox=(50, 650, 400, 100),
                fields=["bank_account", "bank_ifsc"]
            )
        ]
        
        self.section_field_map = {
            "Investor Details": ["first_account_holder", "second_account_holder", "third_account_holder", "guardian_name", "pan", "kyc_status"],
            "Folio & PAN": ["folio_number", "pan"],
            "Redemption Details": ["units", "amount", "scheme"],
            "Bank Details": ["bank_account", "bank_ifsc"]
        }
        
        # Enhanced field patterns including account holders
        self.field_patterns = {
            'pan': r'^[A-Z]{5}[0-9]{4}[A-Z]{1}$',
            'folio_number': r'^[0-9]{8}$',
            'ifsc': r'^[A-Z]{4}0[A-Z0-9]{6}$',
            'amount': r'^\d+(\.\d{1,2})?$',
            'units': r'^\d+(\.\d{3})?$',
            # Account holder patterns
            'first_account_holder': r'^[A-Z\s\.]{3,50}$',
            'second_account_holder': r'^[A-Z\s\.]{3,50}$',
            'third_account_holder': r'^[A-Z\s\.]{3,50}$',
            'guardian_name': r'^[A-Z\s\.]{3,50}$'
        }
        
        self.extraction_history = []
        self.corrections_learned = {}

    def extract_from_image(self, image_path: str, page_boxes: Optional[List[Dict[str, Any]]] = None) -> Dict[str, ExtractedField]:
        """
        Extract text from image using OCR with confidence scoring
        Dynamic field detection based on actual OCR content
        """
        try:
            # Read image
            image = cv2.imread(image_path)
            if image is None:
                raise ValueError(f"Could not read image: {image_path}")
            
            logger.info(f"Starting OCR extraction for image: {image_path}")
            
            # Get bounding boxes from page boxes or use defaults
            bounding_boxes = page_boxes if page_boxes else self._get_default_bounding_boxes(image)
            
            extracted_fields = {}
            
            # Extract text from each specific section
            for box in bounding_boxes:
                section_name = box.get("section", "Unknown")
                x, y, w, h = box.get("x", 0), box.get("y", 0), box.get("width", 0), box.get("height", 0)
                
                logger.info(f"Processing section: {section_name} at ({x}, {y}, {w}, {h})")
                
                # Extract region of interest
                roi = image[y:y+h, x:x+w]
                
                # Apply OCR to this specific region
                section_text = self._extract_text_from_region(roi, section_name)
                
                if section_text:
                    logger.info(f"Section '{section_name}' extracted text: {section_text[:200]}...")
                    
                    # Extract fields based on section type
                    if "Investor" in section_name:
                        section_fields = self._extract_fields_from_investor_section(section_text, section_name)
                    elif "Folio" in section_name or "PAN" in section_name:
                        section_fields = self._extract_fields_from_folio_section(section_text, section_name)
                    elif "Redemption" in section_name:
                        section_fields = self._extract_fields_from_redemption_section(section_text, section_name)
                    elif "Bank" in section_name:
                        section_fields = self._extract_fields_from_bank_section(section_text, section_name)
                    else:
                        section_fields = {}
                    
                    extracted_fields.update(section_fields)
                    logger.info(f"Section '{section_name}' extracted {len(section_fields)} fields")
            
            # Apply cross-field validation and confidence adjustment
            extracted_fields = self._validate_and_adjust_confidence(extracted_fields)
            
            # If no fields extracted due to poor OCR, create fallback fields based on detected sections
            if not extracted_fields and bounding_boxes:
                logger.warning("OCR extraction failed, creating fallback fields based on detected sections")
                extracted_fields = self._create_fallback_fields(bounding_boxes)
            
            logger.info(f"Total extracted {len(extracted_fields)} fields from image")
            return extracted_fields
            
        except Exception as e:
            logger.error(f"Error in OCR extraction: {str(e)}")
            # Return empty dict when OCR fails - no mock data, only real extraction
            return {}

    def _create_fallback_fields(self, bounding_boxes: List[Dict[str, Any]]) -> Dict[str, ExtractedField]:
        """Create fallback fields when OCR quality is too poor"""
        extracted_fields = {}
        
        for box in bounding_boxes:
            section_name = box.get("section", "")
            
            # Create fields based on section type
            if "Investor" in section_name:
                # Create account holder fields with placeholder values
                extracted_fields.update({
                    'first_account_holder': ExtractedField(
                        name='first_account_holder',
                        value='',  # Empty for user to fill
                        confidence=ConfidenceLevel.LOW,
                        source="fallback",
                        reasoning="OCR quality poor - please enter first account holder name"
                    ),
                    'second_account_holder': ExtractedField(
                        name='second_account_holder',
                        value='',
                        confidence=ConfidenceLevel.LOW,
                        source="fallback",
                        reasoning="OCR quality poor - please enter second account holder name"
                    ),
                    'third_account_holder': ExtractedField(
                        name='third_account_holder',
                        value='',
                        confidence=ConfidenceLevel.LOW,
                        source="fallback",
                        reasoning="OCR quality poor - please enter third account holder name"
                    ),
                    'guardian_name': ExtractedField(
                        name='guardian_name',
                        value='',
                        confidence=ConfidenceLevel.LOW,
                        source="fallback",
                        reasoning="OCR quality poor - please enter guardian name if applicable"
                    )
                })
                
            elif "Folio" in section_name or "PAN" in section_name:
                extracted_fields.update({
                    'folio_number': ExtractedField(
                        name='folio_number',
                        value='',
                        confidence=ConfidenceLevel.LOW,
                        source="fallback",
                        reasoning="OCR quality poor - please enter folio number"
                    ),
                    'pan': ExtractedField(
                        name='pan',
                        value='',
                        confidence=ConfidenceLevel.LOW,
                        source="fallback",
                        reasoning="OCR quality poor - please enter PAN number"
                    )
                })
                
            elif "Redemption" in section_name:
                extracted_fields.update({
                    'scheme': ExtractedField(
                        name='scheme',
                        value='',
                        confidence=ConfidenceLevel.LOW,
                        source="fallback",
                        reasoning="OCR quality poor - please enter scheme name"
                    ),
                    'units': ExtractedField(
                        name='units',
                        value=0,
                        confidence=ConfidenceLevel.LOW,
                        source="fallback",
                        reasoning="OCR quality poor - please enter number of units"
                    ),
                    'amount': ExtractedField(
                        name='amount',
                        value=0,
                        confidence=ConfidenceLevel.LOW,
                        source="fallback",
                        reasoning="OCR quality poor - please enter redemption amount"
                    )
                })
                
            elif "Bank" in section_name:
                extracted_fields.update({
                    'bank_account': ExtractedField(
                        name='bank_account',
                        value='',
                        confidence=ConfidenceLevel.LOW,
                        source="fallback",
                        reasoning="OCR quality poor - please enter bank account number"
                    ),
                    'bank_ifsc': ExtractedField(
                        name='bank_ifsc',
                        value='',
                        confidence=ConfidenceLevel.LOW,
                        source="fallback",
                        reasoning="OCR quality poor - please enter IFSC code"
                    )
                })
        
        logger.info(f"Created {len(extracted_fields)} fallback fields")
        return extracted_fields

    def _extract_text_from_region(self, roi: np.ndarray, section_name: str) -> str:
        try:
            # Preprocess the region
            gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
            
            # Multiple preprocessing methods
            methods = []
            
            # Standard threshold
            _, thresh1 = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
            methods.append(thresh1)
            
            # Adaptive threshold
            thresh2 = cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 11, 2)
            methods.append(thresh2)
            
            # Try each method and pick the best result
            best_text = ""
            for i, thresh in enumerate(methods):
                try:
                    text = pytesseract.image_to_string(thresh, config='--psm 6')
                    logger.info(f"Method {i+1} for {section_name}: {len(text)} chars")
                    if len(text) > len(best_text):
                        best_text = text
                except Exception as e:
                    logger.warning(f"OCR method {i+1} failed for {section_name}: {e}")
            
            return best_text.strip()
            
        except Exception as e:
            logger.error(f"Error extracting text from {section_name}: {e}")
            return ""

    def _get_default_bounding_boxes(self, image: np.ndarray) -> List[Dict[str, Any]]:
        """Get default bounding boxes for common form sections"""
        height, width = image.shape[:2]
        
        # Default section locations (scaled to image size)
        return [
            {"section": "Investor Details", "x": int(width*0.1), "y": int(height*0.15), "width": int(width*0.8), "height": int(height*0.15)},
            {"section": "Folio & PAN", "x": int(width*0.1), "y": int(height*0.35), "width": int(width*0.8), "height": int(height*0.1)},
            {"section": "Redemption Details", "x": int(width*0.1), "y": int(height*0.5), "width": int(width*0.8), "height": int(height*0.15)},
            {"section": "Bank Details", "x": int(width*0.1), "y": int(height*0.7), "width": int(width*0.8), "height": int(height*0.1)}
        ]

    def _extract_fields_from_investor_section(self, text: str, section_name: str) -> Dict[str, ExtractedField]:
        """Extract fields dynamically from Investor Details section - NO PREDEFINED FIELDS"""
        extracted_fields = {}
        text_upper = text.upper()
        
        logger.info(f"=== TRULY DYNAMIC INVESTOR SECTION EXTRACTION ===")
        logger.info(f"Text: {text_upper}")
        
        # Discover ALL field patterns dynamically from the text
        discovered_fields = self._discover_fields_dynamically(text_upper)
        
        # Add all discovered fields
        for field_name, field_value in discovered_fields.items():
            extracted_fields[field_name] = ExtractedField(
                name=field_name,
                value=field_value,
                confidence=ConfidenceLevel.MEDIUM,
                source="dynamic_ocr",
                reasoning=f"Discovered dynamically from {section_name} section"
            )
        
        logger.info(f"Dynamically discovered {len(extracted_fields)} fields")
        logger.info(f"Fields: {list(extracted_fields.keys())}")
        logger.info(f"=== END DYNAMIC INVESTOR SECTION ===")
        return extracted_fields

    def _discover_fields_dynamically(self, text: str) -> Dict[str, str]:
        """Discover ALL fields dynamically from OCR text - with smart filtering"""
        discovered_fields = {}
        
        # Split text into lines and analyze each line, filtering out very short lines
        lines = [line.strip() for line in text.split('\n') if line.strip() and len(line.strip()) > 5]
        
        # Common field keywords to look for
        VALID_FIELD_KEYWORDS = [
            'NAME', 'APPLICANT', 'HOLDER', 'FIRST', 'SECOND', 'THIRD', 'GUARDIAN',
            'PAN', 'PERMANENT', 'ACCOUNT', 'NUMBER', 'KYC', 'STATUS', 'SIGNATURE',
            'FOLIO', 'SCHEME', 'UNITS', 'AMOUNT', 'BANK', 'ACCOUNT', 'IFSC', 'BRANCH'
        ]
        
        for i, line in enumerate(lines):
            logger.info(f"Analyzing line {i+1}: '{line}'")
            
            # Look for label-value patterns dynamically
            if ':' in line or '-' in line:
                # Try to extract label and value
                parts = re.split(r'[:\-]', line, 1)
                if len(parts) == 2:
                    label = parts[0].strip()
                    value = parts[1].strip()
                    
                    # VALIDATE: Check if label contains valid field keywords
                    if self._is_valid_field_label(label, VALID_FIELD_KEYWORDS):
                        # Clean up the field name
                        field_name = self._clean_field_name(label)
                        
                        if field_name and value and len(value) > 1:
                            discovered_fields[field_name] = value
                            logger.info(f"✓ Found VALID field: {field_name} = '{value}'")
                        else:
                            logger.info(f"✗ Invalid value for field {field_name}: '{value}'")
                    else:
                        logger.info(f"✗ Invalid field label (noise): '{label}'")
            
            # Look for PAN patterns (always valid)
            pan_match = re.search(r'[A-Z]{5}[0-9]{4}[A-Z]{1}', line)
            if pan_match:
                pan_value = pan_match.group()
                # Try to find associated name
                associated_name = self._find_associated_name(lines, i, "PAN")
                if associated_name:
                    field_name = f"{associated_name}_pan"
                    discovered_fields[field_name] = pan_value
                    logger.info(f"✓ Found PAN field: {field_name} = '{pan_value}'")
                else:
                    discovered_fields['pan_number'] = pan_value
                    logger.info(f"✓ Found PAN field: pan_number = '{pan_value}'")
            
            # Look for name patterns (only if following a valid label)
            name_match = re.match(r'^[A-Z\s\.]{3,50}$', line)
            if name_match and len(line.split()) >= 2:
                # Check if this line follows a valid label
                if i > 0:
                    prev_line = lines[i-1].upper()
                    if self._is_valid_field_label(prev_line, VALID_FIELD_KEYWORDS):
                        field_name = self._extract_field_name_from_label(prev_line)
                        discovered_fields[field_name] = line.title()
                        logger.info(f"✓ Found name field: {field_name} = '{line.title()}'")
        
        return discovered_fields

    def _is_valid_field_label(self, label: str, valid_keywords: List[str]) -> bool:
        """Check if a label contains valid field keywords"""
        label_upper = label.upper()
        
        # Check if label contains any valid keywords
        for keyword in valid_keywords:
            if keyword in label_upper:
                return True
        
        # Additional checks for common patterns
        if re.match(r'^[A-Z\s_]{3,30}$', label_upper):  # Reasonable length and characters
            # But reject obviously garbled text
            garbled_patterns = [
                r'[AEIOU]{3,}',  # Too many vowels in a row
                r'[BCDFGHJKLMNPQRSTVWXYZ]{4,}',  # Too many consonants
                r'.{1,2}[^AEIOU\s]{1,2}.{1,2}[^AEIOU\s]{1,2}',  # Alternating pattern
            ]
            
            for pattern in garbled_patterns:
                if re.search(pattern, label_upper):
                    return False
            
            return len(label_upper.split()) <= 5  # Not too many words
        
        return False

    def _clean_field_name(self, label: str) -> str:
        """Convert label to clean field name"""
        # Remove special characters and convert to lowercase with underscores
        clean = re.sub(r'[^\w\s]', '', label)
        clean = re.sub(r'\s+', '_', clean.lower())
        return clean

    def _extract_field_name_from_label(self, label: str) -> str:
        """Extract field name from label text"""
        label_upper = label.upper()
        
        # Map common labels to field names
        if 'FIRST' in label_upper and ('APPLICANT' in label_upper or 'HOLDER' in label_upper):
            return 'first_applicant_name'
        elif 'SECOND' in label_upper and ('APPLICANT' in label_upper or 'HOLDER' in label_upper):
            return 'second_applicant_name'
        elif 'THIRD' in label_upper and ('APPLICANT' in label_upper or 'HOLDER' in label_upper):
            return 'third_applicant_name'
        elif 'GUARDIAN' in label_upper and 'NAME' in label_upper:
            return 'guardian_name'
        elif 'PAN' in label_upper:
            return 'pan_number'
        elif 'KYC' in label_upper:
            return 'kyc_status'
        else:
            return self._clean_field_name(label)

    def _find_associated_name(self, lines: List[str], pan_index: int, keyword: str) -> Optional[str]:
        """Find the name associated with a PAN or other field"""
        # Look backwards from PAN to find the nearest name
        for i in range(pan_index - 1, max(-1, pan_index - 5), -1):
            if i >= 0:
                line = lines[i].strip()
                if len(line.split()) >= 2 and re.match(r'^[A-Z\s\.]+$', line.upper()):
                    # Try to determine which applicant this belongs to
                    for j in range(i - 1, max(-1, i - 3), -1):
                        if j >= 0:
                            prev_line = lines[j].upper()
                            if 'FIRST' in prev_line:
                                return 'first_applicant'
                            elif 'SECOND' in prev_line:
                                return 'second_applicant'
                            elif 'THIRD' in prev_line:
                                return 'third_applicant'
                            elif 'GUARDIAN' in prev_line:
                                return 'guardian'
        return None

    def _extract_fields_from_folio_section(self, text: str, section_name: str) -> Dict[str, ExtractedField]:
        """Extract fields from Folio & PAN section"""
        extracted_fields = {}
        text_upper = text.upper()
        
        # Folio number
        folio_patterns = [
            r'\b\d{8}\b',
            r'FOLIO\s*NO\.?\s*[:\s\-]*([A-Z0-9]+)',
            r'FOLIO\s*NUMBER[:\s\-]*([A-Z0-9]+)'
        ]
        
        for pattern in folio_patterns:
            match = re.search(pattern, text_upper)
            if match:
                folio_value = match.group(1) if match.groups() else match.group()
                extracted_fields['folio_number'] = ExtractedField(
                    name='folio_number',
                    value=folio_value,
                    confidence=ConfidenceLevel.HIGH,
                    source="ocr_section",
                    reasoning=f"Extracted from {section_name}"
                )
                break
        
        # PAN
        pan_match = re.search(r'[A-Z]{5}[0-9]{4}[A-Z]{1}', text_upper)
        if pan_match:
            extracted_fields['pan'] = ExtractedField(
                name='pan',
                value=pan_match.group(),
                confidence=ConfidenceLevel.HIGH,
                source="ocr_section",
                reasoning=f"Extracted from {section_name}"
            )
        
        return extracted_fields

    def _extract_fields_from_redemption_section(self, text: str, section_name: str) -> Dict[str, ExtractedField]:
        """Extract fields from Redemption Details section"""
        extracted_fields = {}
        text_upper = text.upper()
        
        # Amount
        amount_patterns = [
            r'RS\.?\s*([\d,]+\.?\d*)',
            r'₹\s*([\d,]+\.?\d*)',
            r'AMOUNT[:\s\-]*([\d,]+\.?\d*)'
        ]
        
        for pattern in amount_patterns:
            match = re.search(pattern, text_upper)
            if match:
                try:
                    amount = float(match.group(1).replace(',', ''))
                    extracted_fields['amount'] = ExtractedField(
                        name='amount',
                        value=amount,
                        confidence=ConfidenceLevel.MEDIUM,
                        source="ocr_section",
                        reasoning=f"Extracted from {section_name}"
                    )
                    break
                except ValueError:
                    continue
        
        # Units
        units_patterns = [
            r'UNITS[:\s\-]*([\d,]+\.?\d*)',
            r'NO\.?\s*OF\s*UNITS[:\s\-]*([\d,]+\.?\d*)'
        ]
        
        for pattern in units_patterns:
            match = re.search(pattern, text_upper)
            if match:
                try:
                    units = float(match.group(1).replace(',', ''))
                    extracted_fields['units'] = ExtractedField(
                        name='units',
                        value=units,
                        confidence=ConfidenceLevel.MEDIUM,
                        source="ocr_section",
                        reasoning=f"Extracted from {section_name}"
                    )
                    break
                except ValueError:
                    continue
        
        # Scheme
        scheme_patterns = [
            r'(.*FUND.*)',
            r'(.*SCHEME.*)',
            r'(.*PLAN.*)'
        ]
        
        for pattern in scheme_patterns:
            match = re.search(pattern, text_upper)
            if match:
                scheme = match.group(1).strip()
                if len(scheme) > 5:
                    extracted_fields['scheme'] = ExtractedField(
                        name='scheme',
                        value=scheme.title(),
                        confidence=ConfidenceLevel.MEDIUM,
                        source="ocr_section",
                        reasoning=f"Extracted from {section_name}"
                    )
                    break
        
        return extracted_fields

    def _extract_fields_from_bank_section(self, text: str, section_name: str) -> Dict[str, ExtractedField]:
        """Extract fields from Bank Details section"""
        extracted_fields = {}
        text_upper = text.upper()
        
        # Bank account
        account_patterns = [
            r'ACCOUNT[:\s\-]*([*]*\d+)',
            r'A/C[:\s\-]*([*]*\d+)',
            r'(\d{10,16})'
        ]
        
        for pattern in account_patterns:
            match = re.search(pattern, text_upper)
            if match:
                account = match.group(1)
                if len(account) >= 10:
                    extracted_fields['bank_account'] = ExtractedField(
                        name='bank_account',
                        value=account,
                        confidence=ConfidenceLevel.MEDIUM,
                        source="ocr_section",
                        reasoning=f"Extracted from {section_name}"
                    )
                    break
        
        # IFSC
        ifsc_match = re.search(r'[A-Z]{4}0[A-Z0-9]{6}', text_upper)
        if ifsc_match:
            extracted_fields['bank_ifsc'] = ExtractedField(
                name='bank_ifsc',
                value=ifsc_match.group(),
                confidence=ConfidenceLevel.HIGH,
                source="ocr_section",
                reasoning=f"Extracted from {section_name}"
            )
        
        return extracted_fields

    def _build_sections_from_page_boxes(self, page_boxes: Optional[List[Dict[str, Any]]]) -> List[DocumentSection]:
        """
        Build DocumentSection list from detected page bounding boxes.
        """
        if not page_boxes:
            return []
        
        sections = []
        for box in page_boxes:
            section_name = box.get("section")
            fields = self.section_field_map.get(section_name)
            if not fields:
                continue
            
            x = box.get("x")
            y = box.get("y")
            w = box.get("width")
            h = box.get("height")
            if None in (x, y, w, h):
                bbox = box.get("bbox")
                if bbox and len(bbox) == 4:
                    x, y, w, h = bbox
            
            if None in (x, y, w, h):
                continue
            
            sections.append(DocumentSection(
                name=section_name,
                bbox=(int(x), int(y), int(w), int(h)),
                fields=fields
            ))
        
        return sections

    def _get_default_sections_for_image(self, image: np.ndarray) -> List[DocumentSection]:
        """
        Build default sections scaled to the actual image size.
        """
        height, width = image.shape[:2]
        base_width = 600
        base_height = 800
        scale_x = width / base_width
        scale_y = height / base_height

        def scale_bbox(x, y, w, h):
            return (
                int(x * scale_x),
                int(y * scale_y),
                int(w * scale_x),
                int(h * scale_y)
            )

        return [
            DocumentSection(
                name="Investor Details",
                bbox=scale_bbox(50, 100, 400, 150),
                fields=self.section_field_map["Investor Details"]
            ),
            DocumentSection(
                name="Folio & PAN",
                bbox=scale_bbox(50, 300, 400, 100),
                fields=self.section_field_map["Folio & PAN"]
            ),
            DocumentSection(
                name="Redemption Details",
                bbox=scale_bbox(50, 450, 400, 150),
                fields=self.section_field_map["Redemption Details"]
            ),
            DocumentSection(
                name="Bank Details",
                bbox=scale_bbox(50, 650, 400, 100),
                fields=self.section_field_map["Bank Details"]
            )
        ]
    
    def _extract_account_holders(self, full_text: str, ocr_data: Dict) -> Dict[str, ExtractedField]:
        """
        Dynamically extract account holder information from OCR text
        """
        extracted_fields = {}
        text = full_text.upper().strip()
        
        logger.info(f"=== ACCOUNT HOLDER EXTRACTION ===")
        logger.info(f"Input text: {text[:300]}...")
        
        # More flexible patterns for account holders
        account_holder_patterns = [
            (r'FIRST\s*ACCOUNT\s*HOLDER\s*[:\-]?\s*([A-Z\s\.]+?)(?:SECOND|THIRD|PAN|FOLIO|GUARDIAN|$)', 'first_account_holder'),
            (r'SECOND\s*ACCOUNT\s*HOLDER\s*[:\-]?\s*([A-Z\s\.]+?)(?:THIRD|FIRST|PAN|FOLIO|GUARDIAN|$)', 'second_account_holder'),
            (r'THIRD\s*ACCOUNT\s*HOLDER\s*[:\-]?\s*([A-Z\s\.]+?)(?:FIRST|SECOND|PAN|FOLIO|GUARDIAN|$)', 'third_account_holder'),
            (r'GUARDIAN\s*NAME\s*[:\-]?\s*([A-Z\s\.]+?)(?:PAN|FOLIO|FIRST|SECOND|THIRD|$)', 'guardian_name'),
            (r'JOINT\s*HOLDER\s*1\s*[:\-]?\s*([A-Z\s\.]+?)(?:JOINT\s*HOLDER\s*2|PAN|FOLIO|$)', 'first_account_holder'),
            (r'JOINT\s*HOLDER\s*2\s*[:\-]?\s*([A-Z\s\.]+?)(?:JOINT\s*HOLDER\s*1|PAN|FOLIO|$)', 'second_account_holder'),
            # Alternative patterns
            (r'1ST\s*ACCOUNT\s*HOLDER\s*[:\-]?\s*([A-Z\s\.]+?)(?:2ND|3RD|PAN|FOLIO|$)', 'first_account_holder'),
            (r'2ND\s*ACCOUNT\s*HOLDER\s*[:\-]?\s*([A-Z\s\.]+?)(?:1ST|3RD|PAN|FOLIO|$)', 'second_account_holder'),
            (r'3RD\s*ACCOUNT\s*HOLDER\s*[:\-]?\s*([A-Z\s\.]+?)(?:1ST|2ND|PAN|FOLIO|$)', 'third_account_holder'),
        ]
        
        logger.info(f"Trying {len(account_holder_patterns)} patterns...")
        
        for i, (pattern, field_name) in enumerate(account_holder_patterns):
            match = re.search(pattern, text)
            logger.info(f"Pattern {i+1} for {field_name}: {'MATCH' if match else 'NO MATCH'}")
            if match:
                name = match.group(1).strip()
                # Clean up the name - remove extra spaces and common OCR errors
                name = re.sub(r'\s+', ' ', name)
                name = re.sub(r'[^\w\s\.]', '', name)
                
                logger.info(f"Raw extracted name: '{name}'")
                
                if len(name) > 2 and len(name.split()) >= 2:
                    logger.info(f"✓ Found {field_name}: {name}")
                    extracted_fields[field_name] = ExtractedField(
                        name=field_name,
                        value=name.title(),
                        confidence=ConfidenceLevel.MEDIUM,
                        source="ocr",
                        reasoning=f"Extracted from document using pattern: {pattern}"
                    )
                else:
                    logger.info(f"✗ Name too short or invalid: '{name}'")
        
        # If no account holders found, try position-based extraction
        if not extracted_fields:
            logger.info("No account holders found with patterns, trying position-based extraction")
            extracted_fields.update(self._extract_account_holders_positional(ocr_data))
        else:
            logger.info(f"Successfully extracted {len(extracted_fields)} account holders")
        
        logger.info(f"=== END ACCOUNT HOLDER EXTRACTION ===")
        return extracted_fields

    def _extract_account_holders_positional(self, ocr_data: Dict) -> Dict[str, ExtractedField]:
        """
        Extract account holders based on position relative to labels
        """
        extracted_fields = {}
        
        # Find coordinates of account holder labels
        label_positions = {}
        for i in range(len(ocr_data['text'])):
            text = ocr_data['text'][i].strip().upper()
            if 'FIRST ACCOUNT HOLDER' in text:
                label_positions['first_account_holder'] = (ocr_data['left'][i], ocr_data['top'][i], ocr_data['height'][i])
            elif 'SECOND ACCOUNT HOLDER' in text:
                label_positions['second_account_holder'] = (ocr_data['left'][i], ocr_data['top'][i], ocr_data['height'][i])
            elif 'THIRD ACCOUNT HOLDER' in text:
                label_positions['third_account_holder'] = (ocr_data['left'][i], ocr_data['top'][i], ocr_data['height'][i])
            elif 'GUARDIAN NAME' in text:
                label_positions['guardian_name'] = (ocr_data['left'][i], ocr_data['top'][i], ocr_data['height'][i])
        
        # Look for text near these labels
        for field_name, (label_x, label_y, label_h) in label_positions.items():
            # Search for text within a reasonable distance below the label
            search_y_start = label_y + label_h + 5
            search_y_end = label_y + label_h + 50
            
            for i in range(len(ocr_data['text'])):
                text = ocr_data['text'][i].strip()
                if (len(text) > 2 and 
                    search_y_start <= ocr_data['top'][i] <= search_y_end and
                    abs(ocr_data['left'][i] - label_x) < 200):  # Within reasonable horizontal distance
                    
                    # Check if it looks like a name (contains letters and spaces)
                    if re.match(r'^[A-Z\s\.]+$', text.upper()) and len(text.split()) >= 2:
                        logger.info(f"Positional extraction found {field_name}: {text}")
                        extracted_fields[field_name] = ExtractedField(
                            name=field_name,
                            value=text.title(),
                            confidence=ConfidenceLevel.MEDIUM,
                            source="ocr_positional",
                            reasoning=f"Extracted positionally near label"
                        )
                        break
        
        return extracted_fields

    def _extract_other_fields(self, full_text: str, ocr_data: Dict) -> Dict[str, ExtractedField]:
        """
        Dynamically extract other fields from OCR text
        """
        extracted_fields = {}
        text = full_text.upper().strip()
        
        # PAN extraction
        pan_match = re.search(r'[A-Z]{5}[0-9]{4}[A-Z]{1}', text)
        if pan_match:
            extracted_fields['pan'] = ExtractedField(
                name='pan',
                value=pan_match.group(),
                confidence=ConfidenceLevel.HIGH,
                source="ocr",
                reasoning="PAN pattern matched"
            )
        
        # Folio number extraction
        folio_patterns = [
            r'\b\d{8}\b',  # 8 digit folio
            r'FOLIO\s*NO\.?\s*[:\s]*([A-Z0-9]+)',
            r'FOLIO\s*NUMBER[:\s]*([A-Z0-9]+)'
        ]
        
        for pattern in folio_patterns:
            match = re.search(pattern, text)
            if match:
                folio_value = match.group(1) if match.groups() else match.group()
                extracted_fields['folio_number'] = ExtractedField(
                    name='folio_number',
                    value=folio_value,
                    confidence=ConfidenceLevel.HIGH,
                    source="ocr",
                    reasoning="Folio number pattern matched"
                )
                break
        
        # Amount extraction
        amount_patterns = [
            r'Rs\.?\s*([\d,]+\.?\d*)',
            r'₹\s*([\d,]+\.?\d*)',
            r'AMOUNT[:\s]*([\d,]+\.?\d*)',
            r'([\d,]+\.?\d*)\s*RS'
        ]
        
        for pattern in amount_patterns:
            match = re.search(pattern, text)
            if match:
                amount_value = match.group(1).replace(',', '')
                try:
                    float_amount = float(amount_value)
                    extracted_fields['amount'] = ExtractedField(
                        name='amount',
                        value=float_amount,
                        confidence=ConfidenceLevel.MEDIUM,
                        source="ocr",
                        reasoning="Amount pattern matched"
                    )
                    break
                except ValueError:
                    continue
        
        # Units extraction
        units_patterns = [
            r'UNITS[:\s]*([\d,]+\.?\d*)',
            r'NO\.?\s*OF\s*UNITS[:\s]*([\d,]+\.?\d*)',
            r'([\d,]+\.?\d*)\s*UNITS'
        ]
        
        for pattern in units_patterns:
            match = re.search(pattern, text)
            if match:
                units_value = match.group(1).replace(',', '')
                try:
                    float_units = float(units_value)
                    extracted_fields['units'] = ExtractedField(
                        name='units',
                        value=float_units,
                        confidence=ConfidenceLevel.MEDIUM,
                        source="ocr",
                        reasoning="Units pattern matched"
                    )
                    break
                except ValueError:
                    continue
        
        # Scheme extraction
        scheme_patterns = [
            r'(.*FUND.*)',
            r'(.*SCHEME.*)',
            r'(.*PLAN.*)'
        ]
        
        for pattern in scheme_patterns:
            match = re.search(pattern, text)
            if match:
                scheme = match.group(1).strip()
                if len(scheme) > 5:
                    extracted_fields['scheme'] = ExtractedField(
                        name='scheme',
                        value=scheme.title(),
                        confidence=ConfidenceLevel.MEDIUM,
                        source="ocr",
                        reasoning="Scheme name pattern matched"
                    )
                    break
        
        # Bank details extraction
        bank_account_patterns = [
            r'ACCOUNT[:\s]*([*]*\d+)',
            r'A/C[:\s]*([*]*\d+)',
            r'(\d{10,16})'
        ]
        
        for pattern in bank_account_patterns:
            match = re.search(pattern, text)
            if match:
                account_value = match.group(1)
                if len(account_value) >= 10:
                    extracted_fields['bank_account'] = ExtractedField(
                        name='bank_account',
                        value=account_value,
                        confidence=ConfidenceLevel.MEDIUM,
                        source="ocr",
                        reasoning="Bank account pattern matched"
                    )
                    break
        
        # IFSC extraction
        ifsc_match = re.search(r'[A-Z]{4}0[A-Z0-9]{6}', text)
        if ifsc_match:
            extracted_fields['bank_ifsc'] = ExtractedField(
                name='bank_ifsc',
                value=ifsc_match.group(),
                confidence=ConfidenceLevel.HIGH,
                source="ocr",
                reasoning="IFSC pattern matched"
            )
        
        return extracted_fields

    def _extract_section_fields(self, image: np.ndarray, ocr_data: Dict, section: DocumentSection) -> Dict[str, ExtractedField]:
        """
        Extract fields from a specific section of the form
        """
        section_fields = {}
        x, y, w, h = section.bbox
        
        # Extract text within section bounding box
        section_text = ""
        confidences = []
        
        for i in range(len(ocr_data['text'])):
            text_x = ocr_data['left'][i]
            text_y = ocr_data['top'][i]
            text_w = ocr_data['width'][i]
            text_h = ocr_data['height'][i]
            text = ocr_data['text'][i].strip()
            conf = int(ocr_data['conf'][i])
            
            # Check if text is within section bounds
            if (text_x >= x and text_x + text_w <= x + w and
                text_y >= y and text_y + text_h <= y + h and text):
                section_text += text + " "
                confidences.append(conf)
        
        # Parse section text for specific fields
        for field_name in section.fields:
            field_value = self._parse_field_from_text(field_name, section_text)
            
            if field_value:
                # Calculate confidence based on OCR confidence and pattern matching
                avg_ocr_conf = np.mean(confidences) if confidences else 50
                pattern_conf = self._calculate_pattern_confidence(field_name, field_value)
                
                # Combined confidence score
                combined_confidence = (avg_ocr_conf * 0.6 + pattern_conf * 0.4)
                
                # Determine confidence level
                if combined_confidence >= self.confidence_thresholds['high'] * 100:
                    confidence_level = ConfidenceLevel.HIGH
                elif combined_confidence >= self.confidence_thresholds['medium'] * 100:
                    confidence_level = ConfidenceLevel.MEDIUM
                else:
                    confidence_level = ConfidenceLevel.LOW
                
                section_fields[field_name] = ExtractedField(
                    name=field_name,
                    value=field_value,
                    confidence=confidence_level,
                    source="ocr",
                    bbox=section.bbox,
                    reasoning=f"Extracted from {section.name} section with {combined_confidence:.1f}% confidence"
                )
        
        return section_fields

    def _parse_field_from_text(self, field_name: str, text: str) -> Optional[str]:
        """
        Parse specific field value from extracted text using patterns and keywords
        """
        text = text.upper().strip()
        
        if field_name == "investor_name" or field_name in ["first_account_holder", "second_account_holder", "third_account_holder", "guardian_name"]:
            # Look for name patterns (usually after "Name", "Investor", etc.)
            name_patterns = [
                r'FIRST\s*ACCOUNT\s*HOLDER[:\s]*([A-Z\s\.]+?)(?:SECOND|THIRD|PAN|FOLIO|$)',
                r'SECOND\s*ACCOUNT\s*HOLDER[:\s]*([A-Z\s\.]+?)(?:THIRD|FIRST|PAN|FOLIO|$)',
                r'THIRD\s*ACCOUNT\s*HOLDER[:\s]*([A-Z\s\.]+?)(?:FIRST|SECOND|PAN|FOLIO|$)',
                r'GUARDIAN\s*NAME[:\s]*([A-Z\s\.]+?)(?:PAN|FOLIO|$)',
                r'NAME[:\s]*([A-Z\s\.]+?)(?:PAN|FOLIO|$)',
                r'INVESTOR[:\s]*([A-Z\s\.]+?)(?:PAN|FOLIO|$)',
                r'([A-Z]+\s+[A-Z]+(?:\s+[A-Z]+)?)'  # Simple name pattern
            ]
            
            for pattern in name_patterns:
                match = re.search(pattern, text)
                if match:
                    name = match.group(1).strip()
                    if len(name) > 2 and len(name.split()) >= 2:
                        return name.title()
        
        elif field_name == "pan":
            # Look for PAN pattern
            pan_match = re.search(r'[A-Z]{5}[0-9]{4}[A-Z]{1}', text)
            if pan_match:
                return pan_match.group()
        
        elif field_name == "folio_number":
            # Look for 8-digit folio numbers
            folio_match = re.search(r'\b\d{8}\b', text)
            if folio_match:
                return folio_match.group()
        
        elif field_name == "units":
            # Look for units with keywords
            units_patterns = [
                r'UNITS[:\s]*([\d,]+\.?\d*)',
                r'NO\.?\s*OF\s*UNITS[:\s]*([\d,]+\.?\d*)',
                r'([\d,]+\.?\d*)\s*UNITS'
            ]
            
            for pattern in units_patterns:
                match = re.search(pattern, text)
                if match:
                    return match.group(1).replace(',', '')
        
        elif field_name == "amount":
            # Look for amount with currency symbols
            amount_patterns = [
                r'Rs\.?\s*([\d,]+\.?\d*)',
                r'₹\s*([\d,]+\.?\d*)',
                r'AMOUNT[:\s]*([\d,]+\.?\d*)',
                r'([\d,]+\.?\d*)\s*RS'
            ]
            
            for pattern in amount_patterns:
                match = re.search(pattern, text)
                if match:
                    return match.group(1).replace(',', '')
        
        elif field_name == "scheme":
            # Look for scheme names (usually contains "Fund", "Scheme", etc.)
            scheme_patterns = [
                r'(.*FUND.*)',
                r'(.*SCHEME.*)',
                r'(.*PLAN.*)'
            ]
            
            for pattern in scheme_patterns:
                match = re.search(pattern, text)
                if match:
                    scheme = match.group(1).strip()
                    if len(scheme) > 5:
                        return scheme.title()
        
        elif field_name == "bank_account":
            # Look for account numbers
            account_patterns = [
                r'ACCOUNT[:\s]*([*]*\d+)',
                r'A/C[:\s]*([*]*\d+)',
                r'(\d{10,16})'
            ]
            
            for pattern in account_patterns:
                match = re.search(pattern, text)
                if match:
                    return match.group(1)
        
        elif field_name == "bank_ifsc":
            # Look for IFSC codes
            ifsc_match = re.search(r'[A-Z]{4}0[A-Z0-9]{6}', text)
            if ifsc_match:
                return ifsc_match.group()
        
        return None

    def _calculate_pattern_confidence(self, field_name: str, value: str) -> float:
        """
        Calculate confidence based on pattern matching
        """
        if field_name in self.field_patterns:
            pattern = self.field_patterns[field_name]
            if re.match(pattern, value):
                return 90.0  # High confidence for pattern match
            else:
                return 30.0  # Low confidence for pattern mismatch
        return 60.0  # Medium confidence for fields without patterns

    def _validate_and_adjust_confidence(self, fields: Dict[str, ExtractedField]) -> Dict[str, ExtractedField]:
        """
        Cross-validate fields and adjust confidence scores
        """
        # PAN-Folio validation
        if 'pan' in fields and 'folio_number' in fields:
            pan_conf = fields['pan'].confidence
            folio_conf = fields['folio_number'].confidence
            
            # If both have high confidence, boost each other
            if pan_conf == ConfidenceLevel.HIGH and folio_conf == ConfidenceLevel.HIGH:
                fields['pan'].reasoning += " | Cross-validated with folio"
                fields['folio_number'].reasoning += " | Cross-validated with PAN"
        
        # Amount-Units validation
        if 'amount' in fields and 'units' in fields:
            # If we have both, they should be consistent
            try:
                amount = float(fields['amount'].value)
                units = float(fields['units'].value)
                
                # Simple validation: amount should be reasonable for units
                if amount > 0 and units > 0:
                    avg_price_per_unit = amount / units
                    if 10 <= avg_price_per_unit <= 10000:  # Reasonable NAV range
                        fields['amount'].confidence = ConfidenceLevel.HIGH
                        fields['units'].confidence = ConfidenceLevel.HIGH
                        fields['amount'].reasoning += " | Consistent with units"
                        fields['units'].reasoning += " | Consistent with amount"
            except (ValueError, TypeError):
                pass
        
        return fields

    def learn_from_correction(self, field_name: str, old_value: Any, new_value: Any) -> Dict[str, Any]:
        """
        Learn from user corrections and update extraction patterns
        """
        correction_key = f"{field_name}_{old_value}"
        
        # Store the correction for learning
        self.corrections_learned[correction_key] = {
            'correct_value': new_value,
            'timestamp': np.datetime64('now'),
            'field_type': field_name
        }
        
        # Update extraction patterns based on correction
        learning_result = {
            'field': field_name,
            'old_value': old_value,
            'new_value': new_value,
            'confidence': ConfidenceLevel.HIGH,
            'reasoning': 'User corrected - high confidence',
            'impact_analysis': self._analyze_correction_impact(field_name, new_value)
        }
        
        logger.info(f"Learned correction for {field_name}: {old_value} -> {new_value}")
        return learning_result

    def _analyze_correction_impact(self, field_name: str, new_value: Any) -> Dict[str, List[str]]:
        """
        Analyze which other fields might be affected by this correction
        """
        impact = {
            'affected_fields': [],
            'recommended_actions': []
        }
        
        if field_name == 'folio_number':
            impact['affected_fields'] = ['investor_name', 'pan', 'scheme', 'units']
            impact['recommended_actions'] = [
                'Re-fetch investor details from database',
                'Validate available units',
                'Update scheme information'
            ]
        
        elif field_name == 'pan':
            impact['affected_fields'] = ['investor_name', 'kyc_status']
            impact['recommended_actions'] = [
                'Verify investor identity',
                'Check KYC status'
            ]
        
        elif field_name == 'units':
            impact['affected_fields'] = ['amount']
            impact['recommended_actions'] = [
                'Recalculate redemption amount',
                'Validate against available balance'
            ]
        
        return impact

    def get_section_bounding_boxes(self) -> List[Dict[str, Any]]:
        """
        Return bounding box information for all sections
        """
        return [
            {
                'section': section.name,
                'bbox': section.bbox,
                'fields': section.fields,
                'confidence_weight': section.confidence_weight
            }
            for section in self.form_sections
        ]

    def process_click_coordinates(self, x: int, y: int) -> Optional[str]:
        """
        Determine which section was clicked based on coordinates
        """
        for section in self.form_sections:
            sx, sy, sw, sh = section.bbox
            if sx <= x <= sx + sw and sy <= y <= sy + sh:
                return section.name
        return None
