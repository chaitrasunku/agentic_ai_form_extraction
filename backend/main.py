from fastapi import FastAPI, File, UploadFile, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel
from typing import List, Dict, Any, Optional
import os
import uuid
import io
from datetime import datetime

# Import our custom modules
from agentic_engine import AgenticFormProcessor, ConfidenceLevel
from database import DatabaseManager
from pdf_processor import PDFProcessor

app = FastAPI(title="Agentic AI Form Verification API")

# Enable CORS for React frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize components
agentic_processor = AgenticFormProcessor()
db_manager = DatabaseManager()
pdf_processor = PDFProcessor()

# Create temp images directory if it doesn't exist
import os
os.makedirs("temp_images", exist_ok=True)

# Create sample data on startup
db_manager.create_sample_data()

# Serve static images
app.mount("/api/images", StaticFiles(directory="temp_images"), name="images")

# Data Models
class ExtractedField(BaseModel):
    name: str
    value: Any
    confidence: str
    source: str
    reasoning: str

class BoundingBox(BaseModel):
    x: int
    y: int
    width: int
    height: int
    section: str
    page: int
    confidence: float

class DocumentUploadResponse(BaseModel):
    document_id: str
    image_urls: List[str]
    extracted_data: Dict[str, ExtractedField]
    bounding_boxes: List[BoundingBox]
    confidence_scores: Dict[str, str]
    processing_summary: Dict[str, Any]

class AgentAction(BaseModel):
    agent_action: str
    section: Optional[str] = None
    message_to_user: str
    updated_fields: List[ExtractedField]
    confidence_map: Dict[str, str]
    impact_analysis: Optional[Dict[str, Any]] = None

class CorrectionRequest(BaseModel):
    document_id: str
    field_name: str
    old_value: Any
    new_value: Any
    folio_number: Optional[str] = None

class ClickCoordinates(BaseModel):
    x: int
    y: int
    page: int

# Helper Functions
def convert_field_to_response(field) -> ExtractedField:
    """Convert internal field to response format"""
    return ExtractedField(
        name=field.name,
        value=field.value,
        confidence=field.confidence.value,
        source=field.source,
        reasoning=field.reasoning
    )

# API Endpoints
@app.get("/")
async def root():
    return {
        "message": "Agentic AI Form Verification API",
        "version": "2.0.0",
        "features": ["Real OCR Processing", "Backend Agentic Logic", "Database Integration"]
    }

@app.post("/uploadDocument", response_model=DocumentUploadResponse)
async def upload_document(file: UploadFile = File(...)):
    """
    Upload and process PDF document with real OCR extraction
    """
    if not file.filename.endswith('.pdf'):
        raise HTTPException(status_code=400, detail="Only PDF files are allowed")
    
    try:
        # Process PDF with real extraction
        pdf_result = pdf_processor.process_pdf(file)
        
        # Extract data using agentic engine
        all_extracted_fields = {}
        all_bounding_boxes = []
        
        for page_index, image_path in enumerate(pdf_result["image_paths"]):
            page_num = page_index + 1
            page_boxes = [
                box for box in pdf_result["bounding_boxes"]
                if box.get("page") == page_num
            ]
            # Extract fields from each page
            extracted_fields = agentic_processor.extract_from_image(image_path, page_boxes)
            all_extracted_fields.update(extracted_fields)
        
        # Get bounding boxes from PDF processing
        all_bounding_boxes = pdf_result["bounding_boxes"]
        
        # Convert to response format
        extracted_data_response = {
            name: convert_field_to_response(field) 
            for name, field in all_extracted_fields.items()
        }
        
        # Calculate confidence scores
        confidence_scores = {
            name: field.confidence.value 
            for name, field in all_extracted_fields.items()
        }
        
        # Generate processing summary
        processing_summary = {
            "total_fields_extracted": len(all_extracted_fields),
            "high_confidence_fields": len([f for f in all_extracted_fields.values() if f.confidence == ConfidenceLevel.HIGH]),
            "medium_confidence_fields": len([f for f in all_extracted_fields.values() if f.confidence == ConfidenceLevel.MEDIUM]),
            "low_confidence_fields": len([f for f in all_extracted_fields.values() if f.confidence == ConfidenceLevel.LOW]),
            "pages_processed": pdf_result["page_count"],
            "processing_method": "real_ocr_extraction"
        }
        
        # Save extraction history
        for field_name, field in all_extracted_fields.items():
            db_manager.save_extraction_history(
                document_id=pdf_result["document_id"],
                field_name=field_name,
                extracted_value=str(field.value),
                confidence_level=field.confidence.value,
                extraction_method=field.source
            )
        
        return DocumentUploadResponse(
            document_id=pdf_result["document_id"],
            image_urls=pdf_result["image_urls"],
            extracted_data=extracted_data_response,
            bounding_boxes=[BoundingBox(**box) for box in all_bounding_boxes],
            confidence_scores=confidence_scores,
            processing_summary=processing_summary
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error processing document: {str(e)}")

@app.get("/getInvestorDetails/{folio_number}")
async def get_investor_details(folio_number: str):
    """
    Get investor details from database with real data
    """
    try:
        investor_data = db_manager.get_investor_by_folio(folio_number)
        folio_data = db_manager.get_folio_details(folio_number)
        
        if not investor_data:
            raise HTTPException(status_code=404, detail="Folio number not found")
        
        return {
            "investor_details": investor_data,
            "folio_details": folio_data,
            "confidence": "high",
            "source": "database"
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching investor details: {str(e)}")

@app.post("/validateUnits")
async def validate_units(folio_number: str, requested_units: float):
    """
    Validate if requested units are available using real database
    """
    try:
        validation_result = db_manager.validate_units(folio_number, requested_units)
        
        if "error" in validation_result:
            raise HTTPException(status_code=404, detail=validation_result["error"])
        
        if not validation_result["valid"]:
            return {
                "valid": False,
                "message": f"Requested units exceed available balance. Available units: {validation_result['available_units']}",
                "available_units": validation_result["available_units"],
                "current_nav": validation_result.get("current_nav", 0)
            }
        
        return {
            "valid": True,
            "message": "Units validation successful",
            "available_units": validation_result["available_units"],
            "current_nav": validation_result.get("current_nav", 0)
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error validating units: {str(e)}")

@app.post("/learnCorrection", response_model=AgentAction)
async def learn_correction(request: CorrectionRequest):
    """
    Backend agentic learning from user corrections
    """
    print("Learning from correction:", request)
    try:
        # Use agentic engine to learn from correction
        learning_result = agentic_processor.learn_from_correction(
            request.field_name,
            request.old_value,
            request.new_value
        )
        print("Learning result:", learning_result)
        
        # Save to database for persistent learning
        db_manager.save_extraction_history(
            document_id=request.document_id,
            field_name=request.field_name,
            extracted_value=str(request.old_value),
            corrected_value=str(request.new_value),
            confidence_level="high",
            extraction_method="user_correction"
        )
        print("Database save result:", learning_result)
        
        # Determine if we need to re-fetch related data
        updated_fields = []
        confidence_map = {}
        
        # Add the corrected field with high confidence
        updated_fields.append(ExtractedField(
            name=request.field_name,
            value=request.new_value,
            confidence="high",
            source="user_correction",
            reasoning="User corrected - high confidence"
        ))
        confidence_map[request.field_name] = "high"
        
        # Handle dependent field updates based on correction impact
        if request.field_name == "folio_number" and request.new_value:
            print("Fetching investor details for new folio:", request.new_value)
            try:
                # Re-fetch all related data for new folio
                investor_data = await get_investor_details(str(request.new_value))
                
                # Update dependent fields with database data
                dependent_updates = [
                    ("investor_name", investor_data["investor_details"]["investor_name"]),
                    ("first_account_holder", investor_data["investor_details"]["first_account_holder"]),
                    ("second_account_holder", investor_data["investor_details"]["second_account_holder"]),
                    ("third_account_holder", investor_data["investor_details"]["third_account_holder"]),
                    ("guardian_name", investor_data["investor_details"]["guardian_name"]),
                    ("pan", investor_data["investor_details"]["pan"]),
                    ("scheme", investor_data["folio_details"]["scheme"]),
                    ("bank_account", investor_data["folio_details"]["bank_account"]),
                    ("bank_ifsc", investor_data["folio_details"]["bank_ifsc"])
                ]
                print("Dependent updates:", dependent_updates)
                for field_name, field_value in dependent_updates:
                    updated_fields.append(ExtractedField(
                        name=field_name,
                        value=field_value,
                        confidence="high",
                        source="database",
                        reasoning=f"Updated after folio correction - database match"
                    ))
                    confidence_map[field_name] = "high"
                print("Updated fields:", updated_fields)
                return AgentAction(
                    agent_action="revalidate_form",
                    section="All Sections",
                    message_to_user="Updated all fields after folio number correction from database",
                    updated_fields=updated_fields,
                    confidence_map=confidence_map,
                    impact_analysis=learning_result["impact_analysis"]
                )
                
            except HTTPException:
                return AgentAction(
                    agent_action="validation_error",
                    section="Folio Details",
                    message_to_user=f"New folio number {request.new_value} not found in database",
                    updated_fields=updated_fields,
                    confidence_map=confidence_map,
                    impact_analysis=learning_result["impact_analysis"]
                )
        
        # Handle units correction with validation
        elif request.field_name == "units" and request.folio_number:
            validation = await validate_units(request.folio_number, float(request.new_value))
            
            if not validation["valid"]:
                # Revert to old value and show error
                updated_fields[0].value = request.old_value
                updated_fields[0].confidence = "low"
                updated_fields[0].reasoning = validation["message"]
                confidence_map["units"] = "low"
                
                return AgentAction(
                    agent_action="validation_error",
                    section="Redemption Details",
                    message_to_user=validation["message"],
                    updated_fields=updated_fields,
                    confidence_map=confidence_map,
                    impact_analysis=learning_result["impact_analysis"]
                )
        
        # Default case - simple field update
        return AgentAction(
            agent_action="field_updated",
            section=request.field_name.replace("_", " ").title(),
            message_to_user=f"Updated {request.field_name.replace('_', ' ')} after learning from correction",
            updated_fields=updated_fields,
            confidence_map=confidence_map,
            impact_analysis=learning_result["impact_analysis"]
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error learning from correction: {str(e)}")

@app.get("/getBoundingBoxInfo/{section}")
async def get_bounding_box_info(section: str):
    """
    Get information about a specific bounding box section
    """
    print("Getting bounding box info for section:", section)
    try:
        bounding_boxes = pdf_processor.get_section_bounding_boxes()
        section_info = next((box for box in bounding_boxes if box["section"].lower() == section.lower()), None)
        print("Found section info:", section_info)
        if not section_info:
            raise HTTPException(status_code=404, detail="Section not found")
        
        return {
            "section": section_info["section"],
            "bounding_box": {
                "x": section_info["x"],
                "y": section_info["y"],
                "width": section_info["width"],
                "height": section_info["height"]
            },
            "related_fields": agentic_processor.section_field_map.get(section_info["section"], []),
            "confidence_weight": section_info.get("confidence", 0.8),
            "action": "populate_section"
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error getting bounding box info: {str(e)}")

@app.post("/processClick")
async def process_click_coordinates(coords: ClickCoordinates):
    """
    Process click coordinates on document and return section information
    """
    print("Processing click coordinates:", coords)
    try:
        # Get bounding boxes from PDF processor (these are the actual detected boxes)
        bounding_boxes = pdf_processor.get_section_bounding_boxes()
        
        # Check which section was clicked
        clicked_section = None
        print(f"Processing click coordinates: x={coords.x} y={coords.y} page={coords.page}")
        print(f"Available bounding boxes: {len(bounding_boxes)}")
        
        for box in bounding_boxes:
            if box.get("page") != coords.page:
                continue

            sx = box.get("x")
            sy = box.get("y")
            sw = box.get("width")
            sh = box.get("height")

            if None in (sx, sy, sw, sh):
                bbox = box.get("bbox")
                if bbox and len(bbox) == 4:
                    sx, sy, sw, sh = bbox

            if None in (sx, sy, sw, sh):
                continue

            print(f"Checking section: {box['section']} - bbox: {sx, sy, sw, sh}")
            if sx <= coords.x <= sx + sw and sy <= coords.y <= sy + sh:
                clicked_section = box["section"]
                print(f"Clicked section found: {clicked_section}")
                break
        
        print("Clicked section:", clicked_section)
        if not clicked_section:
            return {
                "clicked_section": None,
                "action": "no_section_detected",
                "message": "No form section detected at clicked location"
            }
        
        # Get section info
        section_info = await get_bounding_box_info(clicked_section)
        
        return {
            "clicked_section": clicked_section,
            "action": "populate_section",
            "fields_updated": section_info["related_fields"],
            "confidence_update": True,
            "section_info": section_info
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error processing click: {str(e)}")

@app.get("/getExtractionHistory/{field_name}")
async def get_extraction_history(field_name: str):
    """
    Get extraction history for a specific field (for learning patterns)
    """
    print("Getting extraction history for field:", field_name)
    try:
        patterns = db_manager.get_extraction_patterns(field_name)
        return {
            "field_name": field_name,
            "patterns": patterns,
            "total_corrections": len(patterns)
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error getting extraction history: {str(e)}")

@app.get("/health")
async def health_check():
    """
    Health check endpoint
    """
    print("Health check")
    return {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
        "components": {
            "agentic_engine": "operational",
            "database": "operational",
            "pdf_processor": "operational"
        }
    }

if __name__ == "__main__":
    import uvicorn
    
    uvicorn.run(app, host="0.0.0.0", port=8001)
