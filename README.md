# Backend AI Form Verification System

An **enterprise-grade** form verification system with **real OCR processing** and **backend agentic AI logic**. The system processes actual PDF files, extracts data using computer vision, and learns from user corrections.

## 🚀 Key Features

### 🤖 Backend Agentic AI (FastAPI)
- **Real OCR Extraction**: Uses Tesseract + OpenCV for actual text extraction
- **Intelligent Learning**: Learns from user corrections and improves extraction
- **Database Integration**: SQLite database with investor/folio data
- **Confidence Scoring**: High/Medium/Low confidence with reasoning
- **Cross-Validation**: Validates related fields (PAN-Folio, Amount-Units)

### 📄 Real Document Processing
- **PDF to Image Conversion**: High-quality conversion using pdf2image
- **Form Structure Detection**: Computer vision to identify form sections
- **Bounding Box Intelligence**: Interactive section detection
- **Multi-page Support**: Process documents with multiple pages

### 🎯 Smart Features
- **Click Intelligence**: Backend processes click coordinates to identify sections
- **Impact Analysis**: Analyzes which fields are affected by corrections
- **Pattern Learning**: Stores extraction history to improve future accuracy
- **Real Validation**: Validates units against database balances

## 🏗️ Architecture

```
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   Frontend      │    │   Backend API   │    │   Database      │
│   (React)       │◄──►│   (FastAPI)     │◄──►│   (SQLite)      │
│                 │    │                 │    │                 │
│ • Document UI   │    │ • OCR Engine    │    │ • Investors     │
│ • Form Display  │    │ • Agentic Logic │    │ • Folios        │
│ • User Actions  │    │ • Learning      │    │ • History       │
└─────────────────┘    └─────────────────┘    └─────────────────┘
```

## 🛠️ Tech Stack

### Backend
- **FastAPI**: Modern Python web framework
- **OpenCV**: Computer vision for image processing
- **Tesseract**: OCR text extraction
- **PyMuPDF**: PDF processing
- **SQLAlchemy**: Database ORM
- **NumPy**: Numerical operations

### Frontend
- **React 18**: Modern React with hooks
- **Tailwind CSS**: Utility-first CSS framework
- **Axios**: HTTP client for API calls

## 🚀 Quick Start

### Prerequisites
- Python 3.8+
- Node.js 16+
- Tesseract OCR
- Poppler (for PDF processing)

### Install System Dependencies

**Windows:**
```bash
# Install Tesseract OCR
# Download from: https://github.com/UB-Mannheim/tesseract/wiki
# Add to PATH: C:\Program Files\Tesseract-OCR

# Install Poppler
# Download from: http://blog.alivate.com.au/poppler-windows/
# Add to PATH
```

**macOS:**
```bash
brew install tesseract poppler
```

**Linux:**
```bash
sudo apt-get install tesseract-ocr poppler-utils
```

### Backend Setup

1. Navigate to backend directory:
```bash
cd backend
```

2. Create virtual environment:
```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

3. Install Python dependencies:
```bash
pip install -r requirements.txt
```

4. Start the FastAPI server:
```bash
python main.py
```

The backend will be available at `http://localhost:8000`

### Frontend Setup

1. Navigate to frontend directory:
```bash
cd frontend
```

2. Install Node.js dependencies:
```bash
npm install
```

3. Start the React development server:
```bash
npm start
```

The frontend will be available at `http://localhost:3000`

## 📋 API Endpoints

### Document Processing
- `POST /uploadDocument` - Upload and process PDF with real OCR
- `POST /processClick` - Process click coordinates with backend intelligence
- `GET /getBoundingBoxInfo/{section}` - Get section information

### Data Operations
- `GET /getInvestorDetails/{folio_number}` - Real database lookup
- `POST /validateUnits` - Validate against actual available units
- `GET /getExtractionHistory/{field_name}` - Get learning patterns

### Agentic Learning
- `POST /learnCorrection` - Backend learns from user corrections
- `GET /health` - System health check

## 🧠 Backend Agentic Logic

### 1. OCR Processing Pipeline
```python
# Real extraction with confidence scoring
extracted_fields = agentic_processor.extract_from_image(image_path)

# Each field includes:
# - Extracted value
# - Confidence level (high/medium/low)
# - Source (ocr/database/inferred)
# - Reasoning explanation
```

### 2. Cross-Field Validation
```python
# PAN-Folio validation
if pan_confidence == HIGH and folio_confidence == HIGH:
    boost_mutual_confidence()

# Amount-Units consistency
if amount and units:
    validate_reasonable_nav_range()
```

### 3. Learning from Corrections
```python
# When user corrects a field:
learning_result = agentic_processor.learn_from_correction(
    field_name="folio_number",
    old_value="12345678", 
    new_value="87654321"
)

# System:
# - Updates confidence to HIGH
# - Re-fetches related data from database
# - Stores pattern for future learning
# - Analyzes impact on other fields
```

### 4. Click Intelligence
```python
# Process user clicks on document
clicked_section = agentic_processor.process_click_coordinates(x, y, page)

# Returns:
# - Identified section
# - Related fields to highlight
# - Confidence update recommendations
```

## 📊 Database Schema

### Investors Table
```sql
CREATE TABLE investors (
    id INTEGER PRIMARY KEY,
    folio_number VARCHAR(20) UNIQUE,
    investor_name VARCHAR(100),
    pan VARCHAR(10) UNIQUE,
    kyc_status VARCHAR(20),
    email VARCHAR(100),
    phone VARCHAR(20)
);
```

### Folios Table
```sql
CREATE TABLE folios (
    id INTEGER PRIMARY KEY,
    folio_number VARCHAR(20) UNIQUE,
    scheme VARCHAR(200),
    available_units FLOAT,
    current_nav FLOAT,
    bank_account VARCHAR(50),
    bank_ifsc VARCHAR(20)
);
```

### Extraction History Table
```sql
CREATE TABLE extraction_history (
    id INTEGER PRIMARY KEY,
    document_id VARCHAR(50),
    field_name VARCHAR(50),
    extracted_value TEXT,
    corrected_value TEXT,
    confidence_level VARCHAR(10),
    extraction_method VARCHAR(20)
);
```

## 🎯 Usage Examples

### 1. Upload Real PDF
```bash
curl -X POST "http://localhost:8000/uploadDocument" \
  -H "accept: application/json" \
  -H "Content-Type: multipart/form-data" \
  -F "file=@mutual_fund_form.pdf"
```

### 2. Process User Correction
```bash
curl -X POST "http://localhost:8000/learnCorrection" \
  -H "accept: application/json" \
  -H "Content-Type: application/json" \
  -d '{
    "document_id": "doc-123",
    "field_name": "folio_number",
    "old_value": "12345678",
    "new_value": "87654321"
  }'
```

### 3. Process Click Coordinates
```bash
curl -X POST "http://localhost:8000/processClick" \
  -H "accept: application/json" \
  -H "Content-Type: application/json" \
  -d '{
    "x": 150,
    "y": 200,
    "page": 1
  }'
```

## 🔧 Configuration

### Tesseract Configuration
```python
# In agentic_engine.py
pytesseract.pytesseract.tesseract_cmd = r'C:\Program Files\Tesseract-OCR\tesseract.exe'
```

### Database Configuration
```python
# In database.py
DATABASE_URL = "sqlite:///./agentic_forms.db"
```

## 📈 Performance Features

### OCR Optimization
- High DPI (300) conversion for better text recognition
- Noise reduction and contrast enhancement
- Multi-threaded processing for faster conversion

### Learning System
- Persistent storage of correction patterns
- Confidence score improvement over time
- Impact analysis to minimize re-processing

### Validation Logic
- Real-time database validation
- Cross-field consistency checks
- Business rule enforcement

## 🚀 Production Deployment

### Docker Setup
```dockerfile
FROM python:3.9

# Install system dependencies
RUN apt-get update && apt-get install -y \
    tesseract-ocr \
    poppler-utils \
    libopencv-dev

# Install Python dependencies
COPY requirements.txt .
RUN pip install -r requirements.txt

# Copy application
COPY . .

# Start server
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
```

### Environment Variables
```bash
DATABASE_URL=postgresql://user:pass@localhost/db
TESSERACT_PATH=/usr/bin/tesseract
UPLOAD_DIR=/app/uploads
```

## 🔍 Testing

### Run Backend Tests
```bash
cd backend
python -m pytest tests/
```

### Test OCR Processing
```python
# Test extraction
from agentic_engine import AgenticFormProcessor
processor = AgenticFormProcessor()
fields = processor.extract_from_image("test_form.jpg")
print(f"Extracted {len(fields)} fields")
```

## 📝 File Structure

```
AgenticAI/
├── backend/
│   ├── main.py                 # FastAPI application
│   ├── agentic_engine.py       # Core AI logic
│   ├── database.py            # Database management
│   ├── pdf_processor.py       # PDF processing
│   ├── requirements.txt       # Python dependencies
│   └── agentic_forms.db       # SQLite database
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   │   ├── DocumentViewer.js
│   │   │   ├── FormPanel.js
│   │   │   └── AgentMessage.js
│   │   ├── App.js             # Main React component
│   │   └── index.css          # Global styles
│   └── package.json           # Node.js dependencies
└── README_NEW.md              # This file
```

## 🎯 Key Differences from Mock Version

| Feature | Mock Version | Backend AI Version |
|---------|-------------|-------------------|
| Data Extraction | Static mock data | Real OCR with Tesseract |
| PDF Processing | Simulated | Actual PDF to image conversion |
| Learning Logic | Frontend simulation | Backend agentic engine |
| Database | Mock dictionaries | Real SQLite database |
| Confidence Scoring | Simple assignment | Pattern-based calculation |
| Click Processing | Frontend only | Backend coordinate processing |
| Validation | Basic rules | Real database validation |
| History | None | Persistent extraction history |

## 🚀 Next Steps

1. **Deploy to Production**: Use Docker for containerized deployment
2. **Add More OCR Languages**: Support multiple languages in Tesseract
3. **Machine Learning**: Implement ML models for pattern recognition
4. **Cloud Storage**: Integrate AWS S3/Google Cloud for file storage
5. **API Rate Limiting**: Add authentication and rate limiting
6. **Microservices**: Split into separate OCR, Database, and API services

## 📞 Support

This system demonstrates real backend agentic AI capabilities for form processing. The OCR engine, learning system, and database integration provide a foundation for enterprise document automation.
