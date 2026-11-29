"""Document verification services for PDF validation and job posting integrity."""
from app.services.document_verification.pdf_verifier import (
    PDFVerificationError,
    VerificationResult,
    verify_pdf,
    normalize_text,
    find_non_ascii_date_ranges,
)
from app.services.document_verification.pdf_layout_verifier import (
    verify_layout,
    find_orphans,
    Page,
    Line,
    GAP_LIMIT_PT,
    BOTTOM_LIMIT_FRACTION,
    LAST_PAGE_THIN_FRACTION,
    FOOTER_BAND_PT,
)
from app.services.document_verification.posting_guard import (
    PostingGuard,
    PostingGuardResult,
    verify_posting,
)

__all__ = [
    "PDFVerificationError",
    "VerificationResult",
    "verify_pdf",
    "normalize_text",
    "find_non_ascii_date_ranges",
    "verify_layout",
    "find_orphans",
    "Page",
    "Line",
    "GAP_LIMIT_PT",
    "BOTTOM_LIMIT_FRACTION",
    "LAST_PAGE_THIN_FRACTION",
    "FOOTER_BAND_PT",
    "PostingGuard",
    "PostingGuardResult",
    "verify_posting",
]