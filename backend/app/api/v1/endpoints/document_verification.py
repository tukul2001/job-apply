"""Document verification API endpoints for PDF validation."""
from pathlib import Path
from typing import Optional, List

from fastapi import APIRouter, UploadFile, File, HTTPException, Query, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.config import settings
from app.services.document_verification import (
    PDFVerificationError,
    VerificationResult,
    verify_pdf,
    verify_layout,
)
from app.services import storage
from app.models.resume import Resume

router = APIRouter(prefix="/document-verification", tags=["document-verification"])


@router.post("/pdf/verify")
async def verify_pdf_endpoint(
    file: UploadFile = File(...),
    expected_pages: Optional[int] = Query(None, description="Expected page count"),
    min_chars: int = Query(1, description="Minimum text characters"),
    check_ascii_dates: bool = Query(False, description="Check for non-ASCII dashes in dates"),
    db: Session = Depends(get_db),
):
    """Verify a PDF file for ATS compliance and text layer extraction.

    This endpoint:
    - Extracts text layer from PDF for ATS verification
    - Verifies page count (if expected_pages provided)
    - Checks for non-ASCII dashes in date ranges
    - Returns extracted text for use in cover letter generation
    """
    # Read file data
    data = await file.read()
    if not data:
        raise HTTPException(status_code=400, detail="Empty file")

    # Save to temp file for verification
    import tempfile
    temp_path = Path(tempfile.mkstemp(suffix=".pdf")[1])

    try:
        # Write the uploaded file
        with open(temp_path, "wb") as f:
            f.write(data)

        # Run verification
        result = verify_pdf(
            pdf_path=temp_path,
            expected_pages=expected_pages,
            min_chars=min_chars,
            check_ascii_dates=check_ascii_dates,
        )

        return {
            "valid": result.is_valid,
            "extractor": result.extractor,
            "page_count": result.page_count,
            "text_length": len(result.text_layer),
            "text_preview": result.text_layer[:5000],  # First 5000 chars
            "errors": result.errors,
            "warnings": result.warnings,
        }
    except PDFVerificationError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Verification failed: {str(e)}")
    finally:
        # Cleanup temp file
        if temp_path.exists():
            temp_path.unlink()


@router.post("/pdf/layout")
async def verify_layout_endpoint(
    file: UploadFile = File(...),
):
    """Verify PDF layout for ATS compliance.

    Checks for:
    - Orphaned entries (job entries split across pages)
    - Internal holes (large blank spaces)
    - Pages ending too early
    - Thin final pages
    - Footer collision

    Requires poppler-utils (pdftotext with -bbox support).
    """
    # Read file data
    data = await file.read()
    if not data:
        raise HTTPException(status_code=400, detail="Empty file")

    # Save to temp file for verification
    import tempfile
    temp_path = Path(tempfile.mkstemp(suffix=".pdf")[1])

    try:
        # Write the uploaded file
        with open(temp_path, "wb") as f:
            f.write(data)

        # Run layout verification
        problems, status = verify_layout(temp_path)

        return {
            "status": status,
            "problems": problems,
            "page_count": "check output for details",
            "requires_poppler": True,
        }
    except Exception as e:
        error_msg = str(e)
        if "pdftotext" in error_msg.lower() or "poppler" in error_msg.lower():
            return {
                "status": "skipped",
                "problems": [],
                "message": "poppler-utils (pdftotext) not installed. Install with: apt install poppler-utils",
                "requires_poppler": True,
            }
        raise HTTPException(status_code=500, detail=error_msg)
    finally:
        # Cleanup temp file
        if temp_path.exists():
            temp_path.unlink()


@router.post("/resume/{resume_id}/verify")
async def verify_resume_pdf(
    resume_id: int,
    file: UploadFile = File(...),
    expected_pages: Optional[int] = Query(None, description="Expected page count"),
    db: Session = Depends(get_db),
):
    """Verify a resume PDF and return extracted text for parsing.

    This is used in the application flow to verify the final PDF before submission.
    """
    # First verify the PDF
    data = await file.read()
    if not data:
        raise HTTPException(status_code=400, detail="Empty file")

    import tempfile
    temp_path = Path(tempfile.mkstemp(suffix=".pdf")[1])

    try:
        with open(temp_path, "wb") as f:
            f.write(data)

        result = verify_pdf(
            pdf_path=temp_path,
            expected_pages=expected_pages,
            min_chars=100,  # Resume should have meaningful content
        )

        return {
            "valid": result.is_valid,
            "extractor": result.extractor,
            "page_count": result.page_count,
            "text_length": len(result.text_layer),
            "text": result.text_layer,  # Full text for parsing
            "errors": result.errors,
        }
    except PDFVerificationError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Verification failed: {str(e)}")
    finally:
        if temp_path.exists():
            temp_path.unlink()


class VerificationService:
    """Service class for document verification operations."""

    def __init__(self, db: Session):
        self.db = db

    def verify_uploaded_pdf(
        self,
        file_data: bytes,
        filename: str,
        expected_pages: Optional[int] = None,
        check_ascii_dates: bool = False,
    ) -> VerificationResult:
        """Verify an uploaded PDF file."""
        import tempfile

        temp_path = Path(tempfile.mkstemp(suffix=".pdf")[1])

        try:
            with open(temp_path, "wb") as f:
                f.write(file_data)

            return verify_pdf(
                pdf_path=temp_path,
                expected_pages=expected_pages,
                check_ascii_dates=check_ascii_dates,
            )
        finally:
            if temp_path.exists():
                temp_path.unlink()