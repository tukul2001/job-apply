"""Reporting API endpoints for HTML dashboard generation."""
import os
import tempfile
from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.services.auth.service import get_current_user
from app.models.models import User
from app.services.reporting import generate_html_report

router = APIRouter(prefix="/reports", tags=["reports"])


@router.post("/dashboard")
async def generate_dashboard(
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Generate HTML dashboard report for the current user.

    Returns a downloadable HTML file with the application dashboard.
    """
    # Create temp directory for reports
    reports_dir = os.path.join(tempfile.gettempdir(), "ai-career-agent-reports")
    os.makedirs(reports_dir, exist_ok=True)

    output_path = os.path.join(reports_dir, f"dashboard-user-{current_user.id}.html")

    try:
        result = generate_html_report(current_user.id, output_path)

        # Schedule cleanup of the file after response
        background_tasks.add_task(cleanup_file, output_path)

        return FileResponse(
            path=output_path,
            filename=f"job-search-dashboard-{current_user.id}.html",
            media_type="text/html",
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to generate report: {str(e)}")


@router.get("/dashboard")
async def get_dashboard(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get dashboard data as JSON (for API consumers)."""
    from app.services.reporting.html_generator import load_application_data

    try:
        data = load_application_data(db, current_user.id)

        # Return summary stats
        return {
            "user_id": current_user.id,
            "summary": {
                "sent": len(data["sent"]),
                "drafted": data["counts"].get("Drafted", 0),
                "active": data["counts"].get("Active", 0),
                "interview": data["counts"].get("Interview", 0),
                "offer": data["counts"].get("Offer", 0),
                "hired": data["counts"].get("Hired", 0),
                "closed": data["counts"].get("Rejected/Closed", 0),
                "progress_rate": data["progress_rate"],
                "rejection_rate": data["rejection_rate"],
            },
            "funnel": data["funnel"],
            "timeline": {
                "unit": data["timeline"][0],
                "data": [{"period": p.isoformat() if hasattr(p, 'isoformat') else str(p), "count": c} for p, c in data["timeline"][1]]
            },
            "by_sector": dict(data["sector"].most_common(10)),
            "by_channel": dict(data["channel"].most_common(10)),
            "unknown_statuses": list(data["unknown"]),
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to load dashboard data: {str(e)}")


def cleanup_file(filepath: str):
    """Clean up temporary file."""
    try:
        if os.path.exists(filepath):
            os.unlink(filepath)
    except Exception:
        pass