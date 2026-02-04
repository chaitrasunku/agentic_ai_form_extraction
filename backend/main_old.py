from fastapi import FastAPI, File, UploadFile, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Dict, Any, Optional
import uuid
import json
from datetime import datetime

app = FastAPI(title="Agentic AI Form Verification API")

# Enable CORS for React frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mock Database
MOCK_INVESTORS = {
    "12345678": {
        "investor_name": "Rajesh Kumar Sharma",
        "pan": "ABCPK1234D",
        "kyc_status": "Verified",
        "email": "rajesh.sharma@email.com",
        "phone": "+91-9876543210"
    },
    "87654321": {
        "investor_name": "Priya Nair",
        "pan": "XYZMN5678E", 
        "kyc_status": "Verified",
        "email": "priya.nair@email.com",
        "phone": "+91-9876543211"
    }
}

MOCK_FOLIOS = {
    "12345678": {
        "scheme": "HDFC Equity Fund - Growth",
        "available_units": 1500.50,
        "current_nav": 245.67,
        "bank_account": "HDFC Bank ****1234",
        "bank_ifsc": "HDFC0001234"
    },
    "87654321": {
        "scheme": "ICICI Prudential Bluechip Fund",
        "available_units": 800.25,
        "current_nav": 156.89,
        "bank_account": "ICICI Bank ****5678", 
        "bank_ifsc": "ICIC0005678"
    }
}

# Data Models
class FieldConfidence(BaseModel):
    field: str
    value: Any
    confidence: str  # high, medium, low
    reason: str

class ExtractedData(BaseModel):
    investor_name: Optional[str] = None
    folio_number: Optional[str] = None
    pan: Optional[str] = None
    scheme: Optional[str] = None
    units: Optional[float] = None
    amount: Optional[float] = None
    bank_account: Optional[str] = None
    bank_ifsc: Optional[str] = None

class BoundingBox(BaseModel):
    x: int
    y: int
    width: int
    height: int
    section: str
    page: int

class DocumentUploadResponse(BaseModel):
    document_id: str
    image_urls: List[str]
    extracted_data: ExtractedData
    bounding_boxes: List[BoundingBox]
    confidence_scores: Dict[str, str]

class AgentAction(BaseModel):
    agent_action: str
    section: Optional[str] = None
    message_to_user: str
    updated_fields: List[FieldConfidence]
    confidence_map: Dict[str, str]

# Helper Functions
def calculate_confidence(field: str, value: Any, source: str = "ocr") -> str:
    """Calculate confidence score based on data source and quality"""
    if source == "database":
        return "high"
    elif source == "ocr" and value and len(str(value)) > 2:
        return "medium"
    else:
        return "low"

def mock_ocr_extraction() -> ExtractedData:
    """Simulate OCR extraction with some errors"""
    return ExtractedData(
        investor_name="Rajesh K Sharma",  # Slightly incorrect
        folio_number="12345678",
        pan="ABCPK1234D",
        scheme="HDFC Equity Fund",
        units=500.0,  # Wrong amount
        amount=None,
        bank_account="HDFC Bank 1234",
        bank_ifsc="HDFC0001234"
    )

def mock_bounding_boxes() -> List[BoundingBox]:
    """Define bounding boxes for form sections"""
    return [
        BoundingBox(x=50, y=100, width=400, height=150, section="Investor Details", page=1),
        BoundingBox(x=50, y=300, width=400, height=100, section="Folio & PAN", page=1),
        BoundingBox(x=50, y=450, width=400, height=150, section="Redemption Details", page=1),
        BoundingBox(x=50, y=650, width=400, height=100, section="Bank Details", page=1)
    ]

def mock_pdf_to_images() -> List[str]:
    """Mock PDF to image conversion"""
    # In real implementation, use pdf2image or similar
    return [
        f"https://picsum.photos/seed/form-page-1/600/800.jpg",
        f"https://picsum.photos/seed/form-page-2/600/800.jpg"
    ]

# API Endpoints
@app.get("/")
async def root():
    return {"message": "Agentic AI Form Verification API"}

@app.post("/uploadDocument", response_model=DocumentUploadResponse)
async def upload_document(file: UploadFile = File(...)):
    """Upload and process PDF document"""
    if not file.filename.endswith('.pdf'):
        raise HTTPException(status_code=400, detail="Only PDF files are allowed")
    
    # Mock processing
    document_id = str(uuid.uuid4())
    image_urls = mock_pdf_to_images()
    extracted_data = mock_ocr_extraction()
    bounding_boxes = mock_bounding_boxes()
    
    # Calculate initial confidence scores
    confidence_scores = {
        "investor_name": calculate_confidence("investor_name", extracted_data.investor_name),
        "folio_number": calculate_confidence("folio_number", extracted_data.folio_number),
        "pan": calculate_confidence("pan", extracted_data.pan),
        "scheme": calculate_confidence("scheme", extracted_data.scheme),
        "units": calculate_confidence("units", extracted_data.units),
        "amount": calculate_confidence("amount", extracted_data.amount),
        "bank_account": calculate_confidence("bank_account", extracted_data.bank_account),
        "bank_ifsc": calculate_confidence("bank_ifsc", extracted_data.bank_ifsc)
    }
    
    return DocumentUploadResponse(
        document_id=document_id,
        image_urls=image_urls,
        extracted_data=extracted_data,
        bounding_boxes=bounding_boxes,
        confidence_scores=confidence_scores
    )

@app.get("/getInvestorDetails/{folio_number}")
async def get_investor_details(folio_number: str):
    """Get investor details from database"""
    if folio_number not in MOCK_INVESTORS:
        raise HTTPException(status_code=404, detail="Folio number not found")
    
    investor = MOCK_INVESTORS[folio_number]
    folio = MOCK_FOLIOS[folio_number]
    
    return {
        "investor_details": investor,
        "folio_details": folio,
        "confidence": "high"
    }

@app.post("/validateUnits")
async def validate_units(folio_number: str, requested_units: float):
    """Validate if requested units are available"""
    if folio_number not in MOCK_FOLIOS:
        raise HTTPException(status_code=404, detail="Folio number not found")
    
    available_units = MOCK_FOLIOS[folio_number]["available_units"]
    
    if requested_units > available_units:
        return {
            "valid": False,
            "message": f"Requested units exceed available balance. Available units: {available_units}",
            "available_units": available_units
        }
    
    return {
        "valid": True,
        "message": "Units validation successful",
        "available_units": available_units
    }

@app.post("/learnCorrection")
async def learn_correction(
    field_name: str,
    old_value: Any,
    new_value: Any,
    folio_number: Optional[str] = None
):
    """Learn from user correction and trigger re-validation"""
    
    updated_fields = []
    confidence_map = {}
    
    # Update the corrected field with high confidence
    updated_fields.append(FieldConfidence(
        field=field_name,
        value=new_value,
        confidence="high",
        reason="User corrected - high confidence"
    ))
    confidence_map[field_name] = "high"
    
    # If folio number changed, re-fetch all related data
    if field_name == "folio_number" and folio_number:
        try:
            investor_data = await get_investor_details(new_value)
            
            # Update dependent fields
            updated_fields.extend([
                FieldConfidence(
                    field="investor_name",
                    value=investor_data["investor_details"]["investor_name"],
                    confidence="high",
                    reason="Database match after correction"
                ),
                FieldConfidence(
                    field="pan",
                    value=investor_data["investor_details"]["pan"],
                    confidence="high", 
                    reason="Database match after correction"
                ),
                FieldConfidence(
                    field="scheme",
                    value=investor_data["folio_details"]["scheme"],
                    confidence="high",
                    reason="Database match after correction"
                )
            ])
            
            confidence_map.update({
                "investor_name": "high",
                "pan": "high",
                "scheme": "high"
            })
            
            return AgentAction(
                agent_action="revalidate_form",
                section="All Sections",
                message_to_user="Updated all fields after folio number correction",
                updated_fields=updated_fields,
                confidence_map=confidence_map
            )
            
        except HTTPException:
            return AgentAction(
                agent_action="validation_error",
                section="Folio Details",
                message_to_user="New folio number not found in database",
                updated_fields=updated_fields,
                confidence_map=confidence_map
            )
    
    # If units changed, validate against available balance
    elif field_name == "units" and folio_number:
        validation = await validate_units(folio_number, float(new_value))
        
        if not validation["valid"]:
            updated_fields.append(FieldConfidence(
                field="units",
                value=old_value,
                confidence="low",
                reason=validation["message"]
            ))
            confidence_map["units"] = "low"
            
            return AgentAction(
                agent_action="validation_error",
                section="Redemption Details",
                message_to_user=validation["message"],
                updated_fields=updated_fields,
                confidence_map=confidence_map
            )
    
    return AgentAction(
        agent_action="field_updated",
        section=field_name.replace("_", " ").title(),
        message_to_user=f"Updated {field_name.replace('_', ' ')} after learning from correction",
        updated_fields=updated_fields,
        confidence_map=confidence_map
    )

@app.get("/getBoundingBoxInfo/{section}")
async def get_bounding_box_info(section: str):
    """Get information about a specific bounding box section"""
    boxes = mock_bounding_boxes()
    section_box = next((box for box in boxes if box.section.lower() == section.lower()), None)
    
    if not section_box:
        raise HTTPException(status_code=404, detail="Section not found")
    
    # Define field mappings for each section
    section_fields = {
        "Investor Details": ["investor_name", "pan", "kyc_status"],
        "Folio & PAN": ["folio_number", "pan"],
        "Redemption Details": ["units", "amount", "scheme"],
        "Bank Details": ["bank_account", "bank_ifsc"]
    }
    
    return {
        "section": section_box.section,
        "bounding_box": section_box.dict(),
        "related_fields": section_fields.get(section_box.section, []),
        "action": "populate_section"
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
