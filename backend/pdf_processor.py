import os
import uuid
import io
from typing import List, Dict, Any
from pdf2image import convert_from_path
import fitz  # PyMuPDF
import cv2
import numpy as np
from PIL import Image
import tempfile
import shutil

class PDFProcessor:
    """
    Real PDF processing with OCR capabilities
    Converts PDF pages to images and extracts bounding boxes
    """
    
    def __init__(self):
        self.temp_dir = tempfile.mkdtemp()
        self.supported_formats = ['.pdf']
        self.current_bounding_boxes = []  # Store current document's bounding boxes
    
    def process_pdf(self, pdf_file) -> Dict[str, Any]:
        """
        Process uploaded PDF file and extract images with metadata
        """
        try:
            # Save uploaded file temporarily
            pdf_path = os.path.join(self.temp_dir, f"{uuid.uuid4()}.pdf")
            
            with open(pdf_path, "wb") as buffer:
                shutil.copyfileobj(pdf_file.file, buffer)
            
            # Convert PDF to images
            images, image_paths = self._convert_pdf_to_images(pdf_path)
            
            # If no images were created, return error
            if not images:
                raise Exception("No images could be created from PDF. Please ensure the PDF is valid and readable.")
            
            # Detect form structure and bounding boxes
            bounding_boxes = self._detect_form_structure(images)
            self.current_bounding_boxes = bounding_boxes  # Store for click processing
            
            # Ensure temp_images directory exists
            temp_images_dir = "temp_images"
            if not os.path.exists(temp_images_dir):
                os.makedirs(temp_images_dir)
            print(f"Temp images directory: {os.path.abspath(temp_images_dir)}")

            # Copy images to temp_images directory for static serving
            static_image_paths = []
            image_urls = []
            for i, image_path in enumerate(image_paths):
                static_path = os.path.join(temp_images_dir, f"page_{i+1}.jpg")
                shutil.copy2(image_path, static_path)
                static_image_paths.append(static_path)
                image_urls.append(f"/api/images/page_{i+1}.jpg")
                print(f"Copied image from {image_path} to {static_path}")
            
            print(f"Generated image URLs: {image_urls}")
            
            return {
                "document_id": str(uuid.uuid4()),
                "image_paths": image_paths,
                "image_urls": image_urls,
                "bounding_boxes": bounding_boxes,
                "page_count": len(images),
                "pdf_path": pdf_path
            }
            
        except Exception as e:
            raise Exception(f"Error processing PDF: {str(e)}")
    
    def _convert_pdf_to_images(self, pdf_path: str) -> tuple:
        """
        Convert PDF pages to high-quality images
        """
        try:
            # Method 1: Using pdf2image (better quality)
            images = convert_from_path(
                pdf_path,
                dpi=300,  # High DPI for better OCR
                output_folder=self.temp_dir,
                fmt='jpg',
                thread_count=4
            )
            
            # Save images and get paths
            image_paths = []
            for i, image in enumerate(images):
                image_path = os.path.join(self.temp_dir, f"page_{i+1}.jpg")
                image.save(image_path, 'JPEG', quality=95)
                image_paths.append(image_path)
            
            return images, image_paths
            
        except Exception as e:
            # Fallback to PyMuPDF
            return self._convert_with_pymupdf(pdf_path)
    
    def _convert_with_pymupdf(self, pdf_path: str) -> tuple:
        """
        Fallback method using PyMuPDF
        """
        doc = fitz.open(pdf_path)
        images = []
        image_paths = []
        
        for page_num in range(len(doc)):
            page = doc.load_page(page_num)
            
            # Get page as image
            mat = fitz.Matrix(3.0, 3.0)  # 3x zoom for better quality
            pix = page.get_pixmap(matrix=mat)
            
            # Convert to PIL Image
            img_data = pix.tobytes("ppm")
            image = Image.open(io.BytesIO(img_data))
            
            # Save image
            image_path = os.path.join(self.temp_dir, f"page_{page_num+1}.jpg")
            image.save(image_path, 'JPEG', quality=95)
            
            images.append(image)
            image_paths.append(image_path)
        
        doc.close()
        return images, image_paths
    
    def _detect_form_structure(self, images: List) -> List[Dict[str, Any]]:
        """
        Detect form structure and identify bounding boxes for different sections
        Uses computer vision techniques to identify form regions
        """
        bounding_boxes = []
        
        for page_idx, image in enumerate(images):
            # Convert PIL to OpenCV format (grayscale for processing)
            cv_image = cv2.cvtColor(np.array(image), cv2.COLOR_RGB2GRAY)
            
            # Detect text regions and form structure
            page_boxes = self._analyze_page_structure(cv_image, page_idx + 1)
            bounding_boxes.extend(page_boxes)
        
        return bounding_boxes
    
    def _analyze_page_structure(self, image: np.ndarray, page_num: int) -> List[Dict[str, Any]]:
        """
        Analyze a single page to identify form sections
        """
        # Preprocessing
        blurred = cv2.GaussianBlur(image, (5, 5), 0)
        thresh = cv2.threshold(blurred, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[1]
        
        # Find contours to identify potential form sections
        contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        # Filter and analyze contours
        page_height, page_width = image.shape
        min_area = (page_width * page_height) * 0.02  # Minimum 2% of page area
        
        sections = []
        
        for contour in contours:
            area = cv2.contourArea(contour)
            if area > min_area:
                x, y, w, h = cv2.boundingRect(contour)
                
                # Classify section based on position and size
                section_info = self._classify_section(x, y, w, h, page_width, page_height)
                if section_info:
                    sections.append({
                        "x": x,
                        "y": y,
                        "width": w,
                        "height": h,
                        "bbox": (x, y, w, h),
                        "section": section_info["name"],
                        "page": page_num,
                        "confidence": section_info["confidence"]
                    })
        
        # If no sections detected, use default form layout
        if not sections:
            sections = self._get_default_form_layout(page_num, page_width, page_height)
        
        return sections
    
    def _classify_section(self, x: int, y: int, w: int, h: int, 
                         page_width: int, page_height: int) -> Dict[str, Any]:
        """
        Classify a detected region as a specific form section
        """
        # Normalize positions
        x_norm = x / page_width
        y_norm = y / page_height
        w_norm = w / page_width
        h_norm = h / page_height
        
        # Define typical form section positions
        sections = {
            "Investor Details": {
                "x_range": (0.0, 0.7),
                "y_range": (0.1, 0.3),
                "size_range": (0.1, 0.3)
            },
            "Folio & PAN": {
                "x_range": (0.0, 0.7),
                "y_range": (0.3, 0.45),
                "size_range": (0.05, 0.2)
            },
            "Redemption Details": {
                "x_range": (0.0, 0.7),
                "y_range": (0.45, 0.7),
                "size_range": (0.1, 0.3)
            },
            "Bank Details": {
                "x_range": (0.0, 0.7),
                "y_range": (0.7, 0.9),
                "size_range": (0.05, 0.2)
            }
        }
        
        # Find best matching section
        best_match = None
        best_score = 0
        
        for section_name, criteria in sections.items():
            score = 0
            
            # Check position match
            if criteria["x_range"][0] <= x_norm <= criteria["x_range"][1]:
                score += 0.4
            if criteria["y_range"][0] <= y_norm <= criteria["y_range"][1]:
                score += 0.4
            
            # Check size match
            size = w_norm * h_norm
            if criteria["size_range"][0] <= size <= criteria["size_range"][1]:
                score += 0.2
            
            if score > best_score:
                best_score = score
                best_match = {
                    "name": section_name,
                    "confidence": score
                }
        
        return best_match if best_score > 0.5 else None
    
    def _get_default_form_layout(self, page_num: int, page_width: int, page_height: int) -> List[Dict[str, Any]]:
        """
        Return default form layout when no structure is detected
        """
        base_width = 600
        base_height = 800
        scale_x = page_width / base_width
        scale_y = page_height / base_height

        def scale_bbox(x, y, w, h):
            return (
                int(x * scale_x),
                int(y * scale_y),
                int(w * scale_x),
                int(h * scale_y)
            )

        x1, y1, w1, h1 = scale_bbox(50, 100, 400, 150)
        x2, y2, w2, h2 = scale_bbox(50, 300, 400, 100)
        x3, y3, w3, h3 = scale_bbox(50, 450, 400, 150)
        x4, y4, w4, h4 = scale_bbox(50, 650, 400, 100)

        return [
            {
                "x": x1,
                "y": y1,
                "width": w1,
                "height": h1,
                "bbox": (x1, y1, w1, h1),
                "section": "Investor Details",
                "page": page_num,
                "confidence": 0.8
            },
            {
                "x": x2,
                "y": y2,
                "width": w2,
                "height": h2,
                "bbox": (x2, y2, w2, h2),
                "section": "Folio & PAN",
                "page": page_num,
                "confidence": 0.8
            },
            {
                "x": x3,
                "y": y3,
                "width": w3,
                "height": h3,
                "bbox": (x3, y3, w3, h3),
                "section": "Redemption Details",
                "page": page_num,
                "confidence": 0.8
            },
            {
                "x": x4,
                "y": y4,
                "width": w4,
                "height": h4,
                "bbox": (x4, y4, w4, h4),
                "section": "Bank Details",
                "page": page_num,
                "confidence": 0.8
            }
        ]
    
    def get_image_for_ocr(self, image_path: str) -> np.ndarray:
        """
        Prepare image for OCR processing
        """
        image = cv2.imread(image_path)
        if image is None:
            raise ValueError(f"Could not read image: {image_path}")
        
        # Preprocessing for better OCR
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        
        # Noise reduction
        denoised = cv2.fastNlMeansDenoising(gray)
        
        # Contrast enhancement
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8,8))
        enhanced = clahe.apply(denoised)
        
        # Thresholding
        _, thresh = cv2.threshold(enhanced, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        
        return thresh
    
    def get_section_bounding_boxes(self) -> List[Dict[str, Any]]:
        """
        Return bounding box information for current document
        """
        return self.current_bounding_boxes
    
    def cleanup(self):
        """Clean up temporary files"""
        try:
            shutil.rmtree(self.temp_dir)
        except Exception as e:
            print(f"Error cleaning up temp files: {e}")
