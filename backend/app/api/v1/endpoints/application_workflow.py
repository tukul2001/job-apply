"""API endpoints for application workflow orchestration (drafter-reviewer workflow)."""
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Body
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.models import User
from app.services.auth.service import get_current_user
from app.services.application_workflow.service import (
    ApplicationWorkflowService,
    WorkflowStatus,
)

router = APIRouter(prefix="/workflow", tags=["workflow"])


def get_workflow_service(db: Session = Depends(get_db)):
    """Get the application workflow service instance."""
    return ApplicationWorkflowService(db)


@router.post("/start", status_code=201)
def start_workflow(
    search_result_id: int = Body(..., description="ID of the search result"),
    posting_text: str = Body(..., description="Job posting text"),
    source_url: Optional[str] = Body(None, description="Source URL of the job posting"),
    user: User = Depends(get_current_user),
    service: ApplicationWorkflowService = Depends(get_workflow_service),
):
    """Start a new application workflow for a job posting.

    This initiates the drafter-reviewer workflow with the job posting content.
    The workflow then progresses through 6 steps: Fetch -> Evaluate -> Draft -> Review -> Revise -> Compile/Verify -> Record.
    """
    try:
        workflow = service.create_workflow(
            user_id=user.id,
            search_result_id=search_result_id,
            posting_text=posting_text,
            source_url=source_url,
        )
        return {
            "workflow_id": workflow.workflow_id,
            "status": workflow.status,
            "steps": len(workflow.steps),
            "started_at": workflow.created_at.isoformat(),
        }
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to start workflow: {str(e)}")


@router.get("/{workflow_id}")
def get_workflow(
    workflow_id: str,
    user: User = Depends(get_current_user),
    service: ApplicationWorkflowService = Depends(get_workflow_service),
):
    """Get a workflow by ID."""
    from app.services.application_workflow.service import get_workflow as get_wf

    workflow = get_wf(service.db, user.id, workflow_id)
    if not workflow:
        raise HTTPException(status_code=404, detail="Workflow not found")

    return {
        "workflow_id": workflow.workflow_id,
        "status": workflow.status,
        "current_step": workflow.current_step,
        "total_steps": len(workflow.steps),
        "steps": workflow.steps,
        "created_at": workflow.created_at.isoformat(),
        "updated_at": workflow.updated_at.isoformat() if workflow.updated_at else None,
    }


@router.get("/")
def list_workflows(
    status: str | None = Query(None, description="Filter by workflow status"),
    limit: int = Query(50, ge=1, le=100),
    user: User = Depends(get_current_user),
    service: ApplicationWorkflowService = Depends(get_workflow_service),
):
    """List workflows for the current user."""
    from app.services.application_workflow.service import list_workflows as list_wf

    workflows = list_wf(service.db, user.id, status=status, limit=limit)
    return [
        {
            "workflow_id": w.workflow_id,
            "status": w.status,
            "current_step": w.current_step,
            "total_steps": len(w.steps),
            "created_at": w.created_at.isoformat(),
        }
        for w in workflows
    ]


@router.post("/{workflow_id}/execute")
def execute_step(
    workflow_id: str,
    step_data: Optional[dict] = Body(None, description="Step-specific input data"),
    user: User = Depends(get_current_user),
    service: ApplicationWorkflowService = Depends(get_workflow_service),
):
    """Execute the next step in a workflow.

    This advances the workflow one step and returns the result.
    """
    try:
        result = service.execute_step(
            workflow_id=workflow_id,
            user_id=user.id,
            step_data=step_data or {},
        )
        return result
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except PermissionError:
        raise HTTPException(status_code=403, detail="Not authorized to execute this workflow")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to execute step: {str(e)}")


@router.post("/{workflow_id}/approve")
def approve_workflow(
    workflow_id: str,
    user: User = Depends(get_current_user),
    service: ApplicationWorkflowService = Depends(get_workflow_service),
):
    """Approve a workflow for manual submission."""
    try:
        service.approve_workflow(workflow_id, user.id)
        # Return the updated workflow status
        workflow = service.get_workflow(workflow_id)
        return {
            "status": workflow.status,
            "workflow_id": workflow_id,
        }
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to approve workflow: {str(e)}")


@router.delete("/{workflow_id}")
def cancel_workflow(
    workflow_id: str,
    user: User = Depends(get_current_user),
    service: ApplicationWorkflowService = Depends(get_workflow_service),
):
    """Cancel a workflow."""
    try:
        service.cancel_workflow(workflow_id)
        return {"status": "cancelled", "workflow_id": workflow_id}
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to cancel workflow: {str(e)}")


@router.post("/{workflow_id}/steps/{step_name}/confirm")
def confirm_posting(
    workflow_id: str,
    step_name: str,
    user: User = Depends(get_current_user),
    service: ApplicationWorkflowService = Depends(get_workflow_service),
):
    """Confirm a posting that requires user confirmation (for hidden content)."""
    workflow = service.get_workflow(workflow_id)
    if not workflow:
        raise HTTPException(status_code=404, detail="Workflow not found")

    if workflow.user_id != user.id:
        raise HTTPException(status_code=403, detail="Not authorized")

    # Mark posting as confirmed and proceed
    for step in workflow.steps:
        if step["step"] == "fetch":
            step["input"]["confirmed"] = True
            break

    service.db.commit()

    # Execute the fetch step now
    result = service.execute_step(workflow_id, user.id, {"confirmed": True})
    return result