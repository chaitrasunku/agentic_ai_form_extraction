from sqlalchemy import create_engine, Column, Integer, String, Float, DateTime, Text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session
from datetime import datetime
import os

Base = declarative_base()

class Investor(Base):
    __tablename__ = "investors"
    
    id = Column(Integer, primary_key=True, index=True)
    folio_number = Column(String(20), unique=True, index=True)
    investor_name = Column(String(100))
    first_account_holder = Column(String(100))
    second_account_holder = Column(String(100))
    third_account_holder = Column(String(100))
    guardian_name = Column(String(100))
    pan = Column(String(10), unique=True, index=True)
    kyc_status = Column(String(20))
    email = Column(String(100))
    phone = Column(String(20))
    created_at = Column(DateTime, default=datetime.utcnow)

class Folio(Base):
    __tablename__ = "folios"
    
    id = Column(Integer, primary_key=True, index=True)
    folio_number = Column(String(20), unique=True, index=True)
    scheme = Column(String(200))
    available_units = Column(Float)
    current_nav = Column(Float)
    bank_account = Column(String(50))
    bank_ifsc = Column(String(20))
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class ExtractionHistory(Base):
    __tablename__ = "extraction_history"
    
    id = Column(Integer, primary_key=True, index=True)
    document_id = Column(String(50))
    field_name = Column(String(50))
    extracted_value = Column(Text)
    corrected_value = Column(Text)
    confidence_level = Column(String(10))
    extraction_method = Column(String(20))
    created_at = Column(DateTime, default=datetime.utcnow)

class DatabaseManager:
    def __init__(self, database_url: str = "sqlite:///./agentic_forms.db"):
        self.engine = create_engine(database_url)
        self.SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=self.engine)
        Base.metadata.create_all(bind=self.engine)
    
    def get_session(self) -> Session:
        return self.SessionLocal()
    
    def create_sample_data(self):
        """Create sample data for testing"""
        session = self.get_session()
        try:
            # Check if data already exists
            if session.query(Investor).first():
                return
            
            # Sample investors
            investors = [
                Investor(
                    folio_number="12345678",
                    investor_name="Rajesh Kumar Sharma",
                    first_account_holder="Rajesh Kumar Sharma",
                    second_account_holder="Priya Sharma",
                    third_account_holder="Junior Sharma",
                    guardian_name="Guardian Name",
                    pan="ABCPK1234D",
                    kyc_status="Verified",
                    email="rajesh.sharma@email.com",
                    phone="+91-9876543210"
                ),
                Investor(
                    folio_number="87654321",
                    investor_name="Priya Nair",
                    first_account_holder="Priya Nair",
                    second_account_holder="Ravi Nair",
                    third_account_holder="Child Nair",
                    guardian_name="Guardian Nair",
                    pan="XYZMN5678E",
                    kyc_status="Verified",
                    email="priya.nair@email.com",
                    phone="+91-9876543211"
                ),
                Investor(
                    folio_number="11223344",
                    investor_name="Amit Patel",
                    first_account_holder="Amit Patel",
                    second_account_holder="Sunita Patel",
                    third_account_holder="Young Patel",
                    guardian_name="Guardian Patel",
                    pan="LMNOP9012F",
                    kyc_status="Pending",
                    email="amit.patel@email.com",
                    phone="+91-9876543212"
                )
            ]
            
            # Sample folios
            folios = [
                Folio(
                    folio_number="12345678",
                    scheme="HDFC Equity Fund - Growth",
                    available_units=1500.50,
                    current_nav=245.67,
                    bank_account="HDFC Bank ****1234",
                    bank_ifsc="HDFC0001234"
                ),
                Folio(
                    folio_number="87654321",
                    scheme="ICICI Prudential Bluechip Fund",
                    available_units=800.25,
                    current_nav=156.89,
                    bank_account="ICICI Bank ****5678",
                    bank_ifsc="ICIC0005678"
                ),
                Folio(
                    folio_number="11223344",
                    scheme="SBI Small Cap Fund",
                    available_units=1200.75,
                    current_nav=89.45,
                    bank_account="SBI Bank ****9012",
                    bank_ifsc="SBIN0009012"
                )
            ]
            
            session.add_all(investors)
            session.add_all(folios)
            session.commit()
            
            print("Sample data created successfully")
            
        except Exception as e:
            session.rollback()
            print(f"Error creating sample data: {e}")
        finally:
            session.close()
    
    def get_investor_by_folio(self, folio_number: str) -> dict:
        """Get investor details by folio number"""
        session = self.get_session()
        try:
            investor = session.query(Investor).filter(Investor.folio_number == folio_number).first()
            if investor:
                return {
                    "investor_name": investor.investor_name,
                    "pan": investor.pan,
                    "kyc_status": investor.kyc_status,
                    "email": investor.email,
                    "phone": investor.phone
                }
            return None
        finally:
            session.close()
    
    def get_folio_details(self, folio_number: str) -> dict:
        """Get folio details"""
        session = self.get_session()
        try:
            folio = session.query(Folio).filter(Folio.folio_number == folio_number).first()
            if folio:
                return {
                    "scheme": folio.scheme,
                    "available_units": folio.available_units,
                    "current_nav": folio.current_nav,
                    "bank_account": folio.bank_account,
                    "bank_ifsc": folio.bank_ifsc
                }
            return None
        finally:
            session.close()
    
    def validate_units(self, folio_number: str, requested_units: float) -> dict:
        """Validate if requested units are available"""
        session = self.get_session()
        try:
            folio = session.query(Folio).filter(Folio.folio_number == folio_number).first()
            if folio:
                available_units = folio.available_units
                return {
                    "valid": requested_units <= available_units,
                    "available_units": available_units,
                    "current_nav": folio.current_nav
                }
            return {"valid": False, "error": "Folio not found"}
        finally:
            session.close()
    
    def save_extraction_history(self, document_id: str, field_name: str, 
                               extracted_value: str, corrected_value: str = None,
                               confidence_level: str = "medium", extraction_method: str = "ocr"):
        """Save extraction history for learning"""
        session = self.get_session()
        try:
            history = ExtractionHistory(
                document_id=document_id,
                field_name=field_name,
                extracted_value=extracted_value,
                corrected_value=corrected_value,
                confidence_level=confidence_level,
                extraction_method=extraction_method
            )
            session.add(history)
            session.commit()
        except Exception as e:
            session.rollback()
            print(f"Error saving extraction history: {e}")
        finally:
            session.close()
    
    def get_extraction_patterns(self, field_name: str) -> list:
        """Get historical extraction patterns for learning"""
        session = self.get_session()
        try:
            histories = session.query(ExtractionHistory).filter(
                ExtractionHistory.field_name == field_name,
                ExtractionHistory.corrected_value.isnot(None)
            ).all()
            
            patterns = []
            for history in histories:
                patterns.append({
                    "extracted": history.extracted_value,
                    "corrected": history.corrected_value,
                    "confidence": history.confidence_level
                })
            
            return patterns
        finally:
            session.close()

# Global database instance
db_manager = DatabaseManager()
