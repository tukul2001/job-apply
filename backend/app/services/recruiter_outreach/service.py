"""Recruiter Outreach service layer - CRUD operations and business logic."""

from __future__ import annotations

from datetime import datetime, timezone, timedelta
from typing import Optional, List, Dict, Any, Tuple
from sqlalchemy.orm import Session
from sqlalchemy import func, and_, or_, desc, asc
from fastapi import HTTPException

from app.models.recruiter_outreach import (
    OutreachChannel,
    OutreachDirection,
    OutreachStatus,
    OutreachType,
    RecruiterInteraction,
    OutreachSequence,
    OutreachSequenceStep,
    OutreachTemplate,
    OutreachAnalytics,
    ContactRelationship,
)
from app.models.company_intelligence import CompanyContact
from app.schemas.recruiter_outreach import (
    RecruiterInteractionCreate,
    RecruiterInteractionUpdate,
    OutreachSequenceCreate,
    OutreachSequenceUpdate,
    OutreachSequenceStepCreate,
    OutreachSequenceStepUpdate,
    OutreachTemplateCreate,
    OutreachTemplateUpdate,
    ContactRelationshipCreate,
    ContactRelationshipUpdate,
)


class RecruiterOutreachService:
    """Main service for Recruiter Outreach operations."""

    def __init__(self, db: Session):
        self.db = db

    # =============================================================================
    # RecruiterInteraction Operations
    # =============================================================================

    def create_interaction(
        self,
        user_id: int,
        payload: RecruiterInteractionCreate,
    ) -> RecruiterInteraction:
        """Create a new recruiter interaction."""
        # Verify contact belongs to user (or is accessible)
        contact = self.db.get(CompanyContact, payload.company_contact_id)
        if not contact:
            raise HTTPException(status_code=404, detail="Contact not found")

        interaction = RecruiterInteraction(
            user_id=user_id,
            company_contact_id=payload.company_contact_id,
            job_id=payload.job_id,
            channel=payload.channel,
            direction=payload.direction,
            outreach_type=payload.outreach_type,
            subject=payload.subject,
            body=payload.body,
            attachments=payload.attachments,
            status=OutreachStatus.DRAFT,
        )
        self.db.add(interaction)
        self.db.commit()
        self.db.refresh(interaction)

        # Update contact relationship metrics
        self._update_relationship_metrics(user_id, payload.company_contact_id, interaction)

        return interaction

    def get_interaction(
        self,
        user_id: int,
        interaction_id: int,
    ) -> RecruiterInteraction:
        """Get a single interaction by ID."""
        interaction = self.db.query(RecruiterInteraction).filter(
            RecruiterInteraction.id == interaction_id,
            RecruiterInteraction.user_id == user_id,
        ).first()
        if not interaction:
            raise HTTPException(status_code=404, detail="Interaction not found")
        return interaction

    def list_interactions(
        self,
        user_id: int,
        contact_id: Optional[int] = None,
        job_id: Optional[int] = None,
        status: Optional[OutreachStatus] = None,
        channel: Optional[OutreachChannel] = None,
        direction: Optional[OutreachDirection] = None,
        outreach_type: Optional[OutreachType] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> List[RecruiterInteraction]:
        """List interactions with optional filters."""
        q = self.db.query(RecruiterInteraction).filter(RecruiterInteraction.user_id == user_id)

        if contact_id:
            q = q.filter(RecruiterInteraction.company_contact_id == contact_id)
        if job_id:
            q = q.filter(RecruiterInteraction.job_id == job_id)
        if status:
            q = q.filter(RecruiterInteraction.status == status)
        if channel:
            q = q.filter(RecruiterInteraction.channel == channel)
        if direction:
            q = q.filter(RecruiterInteraction.direction == direction)
        if outreach_type:
            q = q.filter(RecruiterInteraction.outreach_type == outreach_type)

        return q.order_by(desc(RecruiterInteraction.created_at)).limit(limit).offset(offset).all()

    def update_interaction(
        self,
        user_id: int,
        interaction_id: int,
        payload: RecruiterInteractionUpdate,
    ) -> RecruiterInteraction:
        """Update an interaction."""
        interaction = self.get_interaction(user_id, interaction_id)

        update_data = payload.model_dump(exclude_unset=True)
        for key, value in update_data.items():
            if hasattr(interaction, key):
                setattr(interaction, key, value)

        # Auto-update timestamps based on status changes
        if payload.status == OutreachStatus.SENT and not interaction.sent_at:
            interaction.sent_at = datetime.now(timezone.utc)
        elif payload.status == OutreachStatus.DELIVERED and not interaction.delivered_at:
            interaction.delivered_at = datetime.now(timezone.utc)
        elif payload.status == OutreachStatus.OPENED and not interaction.opened_at:
            interaction.opened_at = datetime.now(timezone.utc)
        elif payload.status == OutreachStatus.REPLIED and not interaction.replied_at:
            interaction.replied_at = datetime.now(timezone.utc)

        self.db.commit()
        self.db.refresh(interaction)

        # Track which fields changed that might affect relationship metrics
        affected_fields = set(update_data.keys())

        # Update relationship metrics if status changed OR if timing fields were updated on inbound interactions
        if "status" in update_data:
            self._update_relationship_strength_on_status_change(user_id, interaction.company_contact_id, interaction)
        elif interaction.direction == OutreachDirection.INBOUND and (affected_fields & {"sent_at", "replied_at", "delivered_at"}):
            # Update responsiveness for INBOUND interactions when timing info is set
            self._update_relationship_metrics(user_id, interaction.company_contact_id, interaction)

        return interaction

    def _update_relationship_strength_on_status_change(
        self,
        user_id: int,
        contact_id: int,
        interaction: RecruiterInteraction,
    ) -> None:
        """Update relationship strength based on new interaction status (called on status change)."""
        relationship = self.get_or_create_relationship(user_id, contact_id)

        # Update strength based on interaction status
        if interaction.status == OutreachStatus.REPLIED:
            relationship.relationship_strength = min(100, relationship.relationship_strength + 3)
        elif interaction.status == OutreachStatus.OPENED:
            relationship.relationship_strength = min(100, relationship.relationship_strength + 1)
        elif interaction.status == OutreachStatus.BOUNCED:
            relationship.relationship_strength = max(0, relationship.relationship_strength - 10)

        # Update responsiveness for INBOUND replies with timing info
        if interaction.direction == OutreachDirection.INBOUND and interaction.replied_at and interaction.sent_at:
            response_time = (interaction.replied_at - interaction.sent_at).total_seconds() / 3600
            if response_time < 24:
                relationship.responsiveness = "fast"
            elif response_time < 72:
                relationship.responsiveness = "medium"
            else:
                relationship.responsiveness = "slow"

        # Update trust level based on strength
        if relationship.relationship_strength >= 70:
            relationship.trust_level = "high"
        elif relationship.relationship_strength >= 30:
            relationship.trust_level = "medium"
        else:
            relationship.trust_level = "low"

        self.db.commit()

    def delete_interaction(self, user_id: int, interaction_id: int) -> None:
        """Delete an interaction."""
        interaction = self.get_interaction(user_id, interaction_id)
        contact_id = interaction.company_contact_id
        self.db.delete(interaction)
        self.db.commit()

        # Recalculate relationship metrics
        self._recalculate_relationship_metrics(user_id, contact_id)

    def mark_interaction_sent(
        self,
        user_id: int,
        interaction_id: int,
        external_id: Optional[str] = None,
        message_id: Optional[str] = None,
        tracking_pixel_id: Optional[str] = None,
    ) -> RecruiterInteraction:
        """Mark an interaction as sent with tracking info."""
        interaction = self.get_interaction(user_id, interaction_id)
        interaction.status = OutreachStatus.SENT
        interaction.sent_at = datetime.now(timezone.utc)
        if external_id:
            interaction.external_id = external_id
        if message_id:
            interaction.message_id = message_id
        if tracking_pixel_id:
            interaction.tracking_pixel_id = tracking_pixel_id
        self.db.commit()
        self.db.refresh(interaction)
        return interaction

    def mark_interaction_opened(
        self,
        user_id: int,
        interaction_id: int,
    ) -> RecruiterInteraction:
        """Mark an interaction as opened (tracking pixel hit)."""
        interaction = self.get_interaction(user_id, interaction_id)
        if interaction.status in [OutreachStatus.SENT, OutreachStatus.DELIVERED]:
            interaction.status = OutreachStatus.OPENED
            interaction.opened_at = datetime.now(timezone.utc)
            self.db.commit()
            self.db.refresh(interaction)
        return interaction

    def mark_interaction_replied(
        self,
        user_id: int,
        interaction_id: int,
        reply_body: str,
        reply_subject: Optional[str] = None,
    ) -> RecruiterInteraction:
        """Mark an interaction as replied and create the inbound interaction record."""
        original = self.get_interaction(user_id, interaction_id)
        original.status = OutreachStatus.REPLIED
        original.replied_at = datetime.now(timezone.utc)
        self.db.commit()

        # Create inbound interaction record
        reply = RecruiterInteraction(
            user_id=user_id,
            company_contact_id=original.company_contact_id,
            job_id=original.job_id,
            channel=original.channel,
            direction=OutreachDirection.INBOUND,
            outreach_type=OutreachType.FOLLOW_UP,
            subject=reply_subject or f"Re: {original.subject}",
            body=reply_body,
            status=OutreachStatus.REPLIED,
            in_reply_to_id=original.id,
            thread_id=original.thread_id,
            replied_at=datetime.now(timezone.utc),
        )
        self.db.add(reply)
        self.db.commit()
        self.db.refresh(reply)

        # Update relationship metrics
        self._update_relationship_metrics(user_id, original.company_contact_id, reply)

        return original

    def get_thread(
        self,
        user_id: int,
        thread_id: str,
    ) -> List[RecruiterInteraction]:
        """Get all interactions in a thread."""
        return self.db.query(RecruiterInteraction).filter(
            RecruiterInteraction.user_id == user_id,
            RecruiterInteraction.thread_id == thread_id,
        ).order_by(asc(RecruiterInteraction.created_at)).all()

    # =============================================================================
    # OutreachSequence Operations
    # =============================================================================

    def create_sequence(
        self,
        user_id: int,
        payload: OutreachSequenceCreate,
    ) -> OutreachSequence:
        """Create a new outreach sequence."""
        sequence = OutreachSequence(
            user_id=user_id,
            name=payload.name,
            description=payload.description,
            target_contact_ids=payload.target_contact_ids,
            target_job_id=payload.target_job_id,
            steps=payload.steps,
            max_steps=payload.max_steps,
            stop_on_reply=payload.stop_on_reply,
            stop_on_bounce=payload.stop_on_bounce,
            timezone=payload.timezone,
            send_window_start=payload.send_window_start,
            send_window_end=payload.send_window_end,
            exclude_weekends=payload.exclude_weekends,
        )
        self.db.add(sequence)
        self.db.commit()
        self.db.refresh(sequence)

        # Create sequence steps for each contact
        if payload.target_contact_ids:
            self._create_sequence_steps(sequence)

        return sequence

    def _create_sequence_steps(self, sequence: OutreachSequence) -> List[OutreachSequenceStep]:
        """Create sequence steps for all target contacts."""
        steps = []
        for contact_id in sequence.target_contact_ids or []:
            for i, step_config in enumerate(sequence.steps):
                step_number = step_config.get("step_number", i + 1)
                if step_number > sequence.max_steps:
                    continue

                step = OutreachSequenceStep(
                    sequence_id=sequence.id,
                    company_contact_id=contact_id,
                    step_number=step_number,
                    channel=OutreachChannel(step_config.get("channel", "email")),
                    template_id=step_config.get("template_id"),
                    status="pending",
                )
                steps.append(step)

        if steps:
            self.db.add_all(steps)
            self.db.commit()

        # Update total_contacts count
        sequence.total_contacts = len(sequence.target_contact_ids or [])
        self.db.commit()

        return steps

    def get_sequence(self, user_id: int, sequence_id: int) -> OutreachSequence:
        """Get a sequence by ID."""
        sequence = self.db.query(OutreachSequence).filter(
            OutreachSequence.id == sequence_id,
            OutreachSequence.user_id == user_id,
        ).first()
        if not sequence:
            raise HTTPException(status_code=404, detail="Sequence not found")
        return sequence

    def list_sequences(
        self,
        user_id: int,
        active_only: bool = False,
        limit: int = 50,
        offset: int = 0,
    ) -> List[OutreachSequence]:
        """List sequences for a user."""
        q = self.db.query(OutreachSequence).filter(OutreachSequence.user_id == user_id)
        if active_only:
            q = q.filter(OutreachSequence.active == True)
        return q.order_by(desc(OutreachSequence.created_at)).limit(limit).offset(offset).all()

    def update_sequence(
        self,
        user_id: int,
        sequence_id: int,
        payload: OutreachSequenceUpdate,
    ) -> OutreachSequence:
        """Update a sequence."""
        sequence = self.get_sequence(user_id, sequence_id)

        update_data = payload.model_dump(exclude_unset=True)
        for key, value in update_data.items():
            if hasattr(sequence, key):
                setattr(sequence, key, value)

        # If target_contact_ids changed, recreate steps
        if "target_contact_ids" in update_data:
            # Delete existing pending steps
            self.db.query(OutreachSequenceStep).filter(
                OutreachSequenceStep.sequence_id == sequence.id,
                OutreachSequenceStep.status == "pending",
            ).delete()
            self.db.commit()
            self._create_sequence_steps(sequence)

        self.db.commit()
        self.db.refresh(sequence)
        return sequence

    def delete_sequence(self, user_id: int, sequence_id: int) -> None:
        """Delete a sequence and its steps."""
        sequence = self.get_sequence(user_id, sequence_id)
        self.db.delete(sequence)
        self.db.commit()

    def start_sequence(self, user_id: int, sequence_id: int) -> OutreachSequence:
        """Start a sequence - schedule first steps."""
        sequence = self.get_sequence(user_id, sequence_id)
        sequence.active = True
        sequence.started_at = datetime.now(timezone.utc)
        self.db.commit()

        # Schedule first steps for each contact
        pending_steps = self.db.query(OutreachSequenceStep).filter(
            OutreachSequenceStep.sequence_id == sequence.id,
            OutreachSequenceStep.status == "pending",
        ).all()

        for step in pending_steps:
            if step.step_number == 1:
                step.status = "scheduled"
                step.scheduled_at = self._calculate_send_time(sequence, step)

        self.db.commit()
        return sequence

    def _calculate_send_time(
        self,
        sequence: OutreachSequence,
        step: OutreachSequenceStep,
    ) -> datetime:
        """Calculate when a step should be sent based on sequence config."""
        now = datetime.now(timezone.utc)

        # Get delay from template or step config
        delay_days = 0
        if step.template_id:
            template = self.db.get(OutreachTemplate, step.template_id)
            if template:
                delay_days = template.default_delay_days

        send_time = now + timedelta(days=delay_days)

        # Apply send window
        try:
            start_hour, start_min = map(int, sequence.send_window_start.split(":"))
            send_time = send_time.replace(hour=start_hour, minute=start_min, second=0, microsecond=0)
        except (ValueError, AttributeError):
            send_time = send_time.replace(hour=9, minute=0, second=0, microsecond=0)

        # Skip weekends if configured
        if sequence.exclude_weekends:
            while send_time.weekday() >= 5:  # Saturday=5, Sunday=6
                send_time += timedelta(days=1)

        return send_time

    def get_sequence_steps(
        self,
        user_id: int,
        sequence_id: int,
        contact_id: Optional[int] = None,
    ) -> List[OutreachSequenceStep]:
        """Get steps for a sequence."""
        self.get_sequence(user_id, sequence_id)  # Verify access

        q = self.db.query(OutreachSequenceStep).filter(
            OutreachSequenceStep.sequence_id == sequence_id
        )
        if contact_id:
            q = q.filter(OutreachSequenceStep.company_contact_id == contact_id)
        return q.order_by(OutreachSequenceStep.step_number).all()

    def get_sequence_stats(self, user_id: int, sequence_id: int) -> Dict[str, Any]:
        """Get statistics for a sequence."""
        sequence = self.get_sequence(user_id, sequence_id)

        steps = self.db.query(OutreachSequenceStep).filter(
            OutreachSequenceStep.sequence_id == sequence_id
        ).all()

        stats = {
            "total_steps": len(steps),
            "pending": sum(1 for s in steps if s.status == "pending"),
            "scheduled": sum(1 for s in steps if s.status == "scheduled"),
            "sent": sum(1 for s in steps if s.status == "sent"),
            "skipped": sum(1 for s in steps if s.status == "skipped"),
            "failed": sum(1 for s in steps if s.status == "failed"),
            "contacts_reached": len(set(s.company_contact_id for s in steps if s.status == "sent")),
        }

        return stats

    # =============================================================================
    # OutreachSequenceStep Operations
    # =============================================================================

    def create_sequence_step(
        self,
        user_id: int,
        payload: OutreachSequenceStepCreate,
    ) -> OutreachSequenceStep:
        """Create a single sequence step."""
        # Verify sequence belongs to user
        sequence = self.get_sequence(user_id, payload.sequence_id)

        step = OutreachSequenceStep(
            sequence_id=payload.sequence_id,
            company_contact_id=payload.company_contact_id,
            step_number=payload.step_number,
            channel=payload.channel,
            template_id=payload.template_id,
            status="pending",
        )
        self.db.add(step)
        self.db.commit()
        self.db.refresh(step)
        return step

    def update_sequence_step(
        self,
        user_id: int,
        step_id: int,
        payload: OutreachSequenceStepUpdate,
    ) -> OutreachSequenceStep:
        """Update a sequence step."""
        step = self.db.query(OutreachSequenceStep).join(OutreachSequence).filter(
            OutreachSequenceStep.id == step_id,
            OutreachSequence.user_id == user_id,
        ).first()
        if not step:
            raise HTTPException(status_code=404, detail="Sequence step not found")

        update_data = payload.model_dump(exclude_unset=True)
        for key, value in update_data.items():
            if hasattr(step, key):
                setattr(step, key, value)

        self.db.commit()
        self.db.refresh(step)
        return step

    def execute_sequence_step(
        self,
        user_id: int,
        step_id: int,
        interaction_id: Optional[int] = None,
    ) -> OutreachSequenceStep:
        """Mark a sequence step as executed."""
        step = self.db.query(OutreachSequenceStep).join(OutreachSequence).filter(
            OutreachSequenceStep.id == step_id,
            OutreachSequence.user_id == user_id,
        ).first()
        if not step:
            raise HTTPException(status_code=404, detail="Sequence step not found")

        step.status = "sent"
        step.sent_at = datetime.now(timezone.utc)
        if interaction_id:
            step.interaction_id = interaction_id

        # Update sequence stats
        sequence = self.db.get(OutreachSequence, step.sequence_id)
        if sequence:
            sequence.sent_count = self.db.query(OutreachSequenceStep).filter(
                OutreachSequenceStep.sequence_id == sequence.id,
                OutreachSequenceStep.status == "sent",
            ).count()

        self.db.commit()
        self.db.refresh(step)
        return step

    def skip_sequence_step(
        self,
        user_id: int,
        step_id: int,
        reason: str,
    ) -> OutreachSequenceStep:
        """Skip a sequence step with a reason."""
        step = self.db.query(OutreachSequenceStep).join(OutreachSequence).filter(
            OutreachSequenceStep.id == step_id,
            OutreachSequence.user_id == user_id,
        ).first()
        if not step:
            raise HTTPException(status_code=404, detail="Sequence step not found")

        step.status = "skipped"
        step.skipped_reason = reason
        self.db.commit()
        self.db.refresh(step)
        return step

    # =============================================================================
    # OutreachTemplate Operations
    # =============================================================================

    def create_template(
        self,
        user_id: int,
        payload: OutreachTemplateCreate,
    ) -> OutreachTemplate:
        """Create a new outreach template."""
        template = OutreachTemplate(
            user_id=user_id,
            name=payload.name,
            description=payload.description,
            outreach_type=payload.outreach_type,
            channel=payload.channel,
            subject_template=payload.subject_template,
            body_template=payload.body_template,
            placeholders=payload.placeholders,
            default_delay_days=payload.default_delay_days,
        )
        self.db.add(template)
        self.db.commit()
        self.db.refresh(template)
        return template

    def get_template(self, user_id: int, template_id: int) -> OutreachTemplate:
        """Get a template by ID."""
        template = self.db.query(OutreachTemplate).filter(
            OutreachTemplate.id == template_id,
            or_(
                OutreachTemplate.user_id == user_id,
                OutreachTemplate.is_system == True,
            ),
        ).first()
        if not template:
            raise HTTPException(status_code=404, detail="Template not found")
        return template

    def list_templates(
        self,
        user_id: int,
        channel: Optional[OutreachChannel] = None,
        outreach_type: Optional[OutreachType] = None,
        include_system: bool = True,
        limit: int = 100,
        offset: int = 0,
    ) -> List[OutreachTemplate]:
        """List templates for a user."""
        q = self.db.query(OutreachTemplate).filter(
            or_(
                OutreachTemplate.user_id == user_id,
                and_(include_system == True, OutreachTemplate.is_system == True),
            )
        )
        if channel:
            q = q.filter(OutreachTemplate.channel == channel)
        if outreach_type:
            q = q.filter(OutreachTemplate.outreach_type == outreach_type)
        return q.order_by(desc(OutreachTemplate.updated_at)).limit(limit).offset(offset).all()

    def update_template(
        self,
        user_id: int,
        template_id: int,
        payload: OutreachTemplateUpdate,
    ) -> OutreachTemplate:
        """Update a template."""
        template = self.db.query(OutreachTemplate).filter(
            OutreachTemplate.id == template_id,
            OutreachTemplate.user_id == user_id,
        ).first()
        if not template:
            raise HTTPException(status_code=404, detail="Template not found")

        update_data = payload.model_dump(exclude_unset=True)
        for key, value in update_data.items():
            if hasattr(template, key):
                setattr(template, key, value)

        self.db.commit()
        self.db.refresh(template)
        return template

    def delete_template(self, user_id: int, template_id: int) -> None:
        """Delete a template (only user-created templates)."""
        # First check if template exists (including system templates)
        template = self.db.get(OutreachTemplate, template_id)
        if not template:
            raise HTTPException(status_code=404, detail="Template not found")

        # Check if user has access to this template
        if template.user_id is not None and template.user_id != user_id and not template.is_system:
            raise HTTPException(status_code=404, detail="Template not found")

        if template.is_system:
            raise HTTPException(status_code=400, detail="Cannot delete system template")

        # For user-created templates, verify ownership
        if template.user_id != user_id:
            raise HTTPException(status_code=404, detail="Template not found")

        self.db.delete(template)
        self.db.commit()

    def render_template(
        self,
        template_id: int,
        variables: Dict[str, Any],
        user_id: int,
    ) -> Tuple[str, Optional[str]]:
        """Render a template with variable substitution."""
        template = self.get_template(user_id, template_id)

        subject = template.subject_template
        body = template.body_template

        if subject:
            for key, value in variables.items():
                subject = subject.replace(f"{{{{{key}}}}}", str(value))

        for key, value in variables.items():
            body = body.replace(f"{{{{{key}}}}}", str(value))

        # Track usage
        template.usage_count += 1
        self.db.commit()

        return subject, body

    def get_system_templates(self) -> List[OutreachTemplate]:
        """Get all system templates."""
        return self.db.query(OutreachTemplate).filter(
            OutreachTemplate.is_system == True
        ).all()

    def create_system_templates(self) -> List[OutreachTemplate]:
        """Create default system templates if they don't exist."""
        templates_data = [
            {
                "name": "Initial Email Outreach",
                "description": "First contact email to a recruiter",
                "outreach_type": OutreachType.INITIAL_CONTACT,
                "channel": OutreachChannel.EMAIL,
                "subject_template": "Interest in {{job_title}} role at {{company_name}}",
                "body_template": "Hi {{contact_name}},\n\nI came across the {{job_title}} position at {{company_name}} and was immediately drawn to the opportunity because {{reason}}.\n\nA bit about me: {{background_summary}}\n\nI've attached my resume for your review. I'd welcome the chance to discuss how my experience with {{key_skills}} could contribute to {{company_name}}'s goals.\n\nBest regards,\n{{sender_name}}\n{{sender_phone}}\n{{sender_email}}",
                "placeholders": {
                    "contact_name": {"label": "Contact Name", "required": True, "example": "Sarah"},
                    "job_title": {"label": "Job Title", "required": True, "example": "Senior Software Engineer"},
                    "company_name": {"label": "Company Name", "required": True, "example": "Acme Corp"},
                    "reason": {"label": "Why Interested", "required": True, "example": "your work in AI/ML"},
                    "background_summary": {"label": "Background Summary", "required": True, "example": "5 years of Python/React experience"},
                    "key_skills": {"label": "Key Skills", "required": True, "example": "Python, React, AWS"},
                    "sender_name": {"label": "Your Name", "required": True, "example": "John Doe"},
                    "sender_phone": {"label": "Phone", "required": False, "example": "(555) 123-4567"},
                    "sender_email": {"label": "Email", "required": True, "example": "john@example.com"},
                },
                "default_delay_days": 0,
                "is_system": True,
            },
            {
                "name": "Follow-up Email",
                "description": "Follow-up after initial outreach",
                "outreach_type": OutreachType.FOLLOW_UP,
                "channel": OutreachChannel.EMAIL,
                "subject_template": "Following up: {{job_title}} role at {{company_name}}",
                "body_template": "Hi {{contact_name}},\n\nI wanted to follow up on my previous note about the {{job_title}} position. I remain very interested in the opportunity and would love to connect.\n\nSince my last email, I've {{recent_accomplishment}} which I think aligns well with what you're looking for.\n\nHappy to chat at your convenience.\n\nBest,\n{{sender_name}}",
                "placeholders": {
                    "contact_name": {"label": "Contact Name", "required": True, "example": "Sarah"},
                    "job_title": {"label": "Job Title", "required": True, "example": "Senior Software Engineer"},
                    "company_name": {"label": "Company Name", "required": True, "example": "Acme Corp"},
                    "recent_accomplishment": {"label": "Recent Accomplishment", "required": True, "example": "completed a certification in Kubernetes"},
                    "sender_name": {"label": "Your Name", "required": True, "example": "John Doe"},
                },
                "default_delay_days": 7,
                "is_system": True,
            },
            {
                "name": "LinkedIn Connection Request",
                "description": "LinkedIn connection message to recruiter",
                "outreach_type": OutreachType.NETWORKING,
                "channel": OutreachChannel.LINKEDIN,
                "subject_template": None,
                "body_template": "Hi {{contact_name}}, I'm a {{current_role}} interested in opportunities at {{company_name}}. I've followed your work in {{industry}} and would value connecting. Thanks!",
                "placeholders": {
                    "contact_name": {"label": "Contact Name", "required": True, "example": "Sarah"},
                    "current_role": {"label": "Current Role", "required": True, "example": "Senior Software Engineer"},
                    "company_name": {"label": "Company Name", "required": True, "example": "Acme Corp"},
                    "industry": {"label": "Industry", "required": True, "example": "AI/ML"},
                },
                "default_delay_days": 0,
                "is_system": True,
            },
            {
                "name": "Thank You After Interview",
                "description": "Post-interview thank you note",
                "outreach_type": OutreachType.THANK_YOU,
                "channel": OutreachChannel.EMAIL,
                "subject_template": "Thank you - {{job_title}} interview",
                "body_template": "Hi {{contact_name}},\n\nThank you for taking the time to speak with me about the {{job_title}} role at {{company_name}}. I enjoyed learning more about {{topic_discussed}}.\n\nOur conversation reinforced my interest in the position, particularly {{specific_interest}}.\n\nI look forward to hearing about next steps.\n\nBest regards,\n{{sender_name}}",
                "placeholders": {
                    "contact_name": {"label": "Contact Name", "required": True, "example": "Sarah"},
                    "job_title": {"label": "Job Title", "required": True, "example": "Senior Software Engineer"},
                    "company_name": {"label": "Company Name", "required": True, "example": "Acme Corp"},
                    "topic_discussed": {"label": "Topic Discussed", "required": True, "example": "the team's architecture"},
                    "specific_interest": {"label": "Specific Interest", "required": True, "example": "the ML platform initiative"},
                    "sender_name": {"label": "Your Name", "required": True, "example": "John Doe"},
                },
                "default_delay_days": 0,
                "is_system": True,
            },
        ]

        created = []
        for tpl_data in templates_data:
            existing = self.db.query(OutreachTemplate).filter(
                OutreachTemplate.name == tpl_data["name"],
                OutreachTemplate.is_system == True,
            ).first()
            if not existing:
                template = OutreachTemplate(**tpl_data)
                # System templates can have user_id=None
                template.user_id = None
                self.db.add(template)
                created.append(template)

        if created:
            self.db.commit()
            for t in created:
                self.db.refresh(t)

        return created

    # =============================================================================
    # ContactRelationship Operations
    # =============================================================================

    def create_relationship(
        self,
        user_id: int,
        payload: ContactRelationshipCreate,
    ) -> ContactRelationship:
        """Create or update a contact relationship."""
        # Check if relationship already exists
        existing = self.db.query(ContactRelationship).filter(
            ContactRelationship.user_id == user_id,
            ContactRelationship.company_contact_id == payload.company_contact_id,
        ).first()

        if existing:
            # Update existing
            update_data = payload.model_dump(exclude_unset=True)
            for key, value in update_data.items():
                if hasattr(existing, key):
                    setattr(existing, key, value)
            self.db.commit()
            self.db.refresh(existing)
            return existing

        relationship = ContactRelationship(
            user_id=user_id,
            company_contact_id=payload.company_contact_id,
            relationship_strength=payload.relationship_strength,
            responsiveness=payload.responsiveness,
            personal_notes=payload.personal_notes,
            tags=payload.tags,
            preferred_channel=payload.preferred_channel,
            preferred_time=payload.preferred_time,
            do_not_contact=payload.do_not_contact,
            unsubscribe_reason=payload.unsubscribe_reason,
        )
        # Auto-calculate trust_level from strength
        if payload.relationship_strength >= 70:
            relationship.trust_level = "high"
        elif payload.relationship_strength >= 30:
            relationship.trust_level = "medium"
        else:
            relationship.trust_level = "low"
        self.db.add(relationship)
        self.db.commit()
        self.db.refresh(relationship)
        return relationship

    def get_relationship(
        self,
        user_id: int,
        contact_id: int,
    ) -> Optional[ContactRelationship]:
        """Get relationship for a contact."""
        return self.db.query(ContactRelationship).filter(
            ContactRelationship.user_id == user_id,
            ContactRelationship.company_contact_id == contact_id,
        ).first()

    def get_or_create_relationship(
        self,
        user_id: int,
        contact_id: int,
    ) -> ContactRelationship:
        """Get existing relationship or create new one."""
        relationship = self.get_relationship(user_id, contact_id)
        if not relationship:
            relationship = ContactRelationship(
                user_id=user_id,
                company_contact_id=contact_id,
            )
            self.db.add(relationship)
            self.db.commit()
            self.db.refresh(relationship)
        return relationship

    def update_relationship(
        self,
        user_id: int,
        contact_id: int,
        payload: ContactRelationshipUpdate,
    ) -> ContactRelationship:
        """Update a contact relationship."""
        relationship = self.get_or_create_relationship(user_id, contact_id)

        update_data = payload.model_dump(exclude_unset=True)
        for key, value in update_data.items():
            if hasattr(relationship, key):
                setattr(relationship, key, value)

        # Auto-calculate trust_level if strength was changed but trust_level wasn't explicitly set
        if "relationship_strength" in update_data and "trust_level" not in update_data:
            strength = relationship.relationship_strength
            if strength >= 70:
                relationship.trust_level = "high"
            elif strength >= 30:
                relationship.trust_level = "medium"
            else:
                relationship.trust_level = "low"

        self.db.commit()
        self.db.refresh(relationship)
        return relationship

    def list_relationships(
        self,
        user_id: int,
        min_strength: Optional[float] = None,
        tags: Optional[List[str]] = None,
        do_not_contact: Optional[bool] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> List[ContactRelationship]:
        """List relationships with filters."""
        q = self.db.query(ContactRelationship).filter(ContactRelationship.user_id == user_id)

        if min_strength is not None:
            q = q.filter(ContactRelationship.relationship_strength >= min_strength)
        if tags:
            for tag in tags:
                q = q.filter(ContactRelationship.tags.contains([tag]))
        if do_not_contact is not None:
            q = q.filter(ContactRelationship.do_not_contact == do_not_contact)

        return q.order_by(desc(ContactRelationship.relationship_strength)).limit(limit).offset(offset).all()

    def _update_relationship_metrics(
        self,
        user_id: int,
        contact_id: int,
        interaction: RecruiterInteraction,
    ) -> None:
        """Update relationship metrics based on new interaction."""
        relationship = self.get_or_create_relationship(user_id, contact_id)

        relationship.total_interactions += 1
        if interaction.direction == OutreachDirection.OUTBOUND:
            relationship.outbound_count += 1
            relationship.last_outbound_at = interaction.created_at
        else:
            relationship.inbound_count += 1
            relationship.last_inbound_at = interaction.created_at

        relationship.last_interaction_at = interaction.created_at

        # Update strength based on interaction
        if interaction.direction == OutreachDirection.INBOUND:
            relationship.relationship_strength = min(100, relationship.relationship_strength + 5)
        elif interaction.status == OutreachStatus.REPLIED:
            relationship.relationship_strength = min(100, relationship.relationship_strength + 3)
        elif interaction.status == OutreachStatus.OPENED:
            relationship.relationship_strength = min(100, relationship.relationship_strength + 1)
        elif interaction.status == OutreachStatus.BOUNCED:
            relationship.relationship_strength = max(0, relationship.relationship_strength - 10)

        # Update responsiveness
        if interaction.direction == OutreachDirection.INBOUND and interaction.replied_at and interaction.sent_at:
            response_time = (interaction.replied_at - interaction.sent_at).total_seconds() / 3600  # hours
            if response_time < 24:
                relationship.responsiveness = "fast"
            elif response_time < 72:
                relationship.responsiveness = "medium"
            else:
                relationship.responsiveness = "slow"

        # Update trust level based on strength
        if relationship.relationship_strength >= 70:
            relationship.trust_level = "high"
        elif relationship.relationship_strength >= 30:
            relationship.trust_level = "medium"
        else:
            relationship.trust_level = "low"

        self.db.commit()

    def _recalculate_relationship_metrics(
        self,
        user_id: int,
        contact_id: int,
    ) -> None:
        """Recalculate all relationship metrics from interactions."""
        relationship = self.get_relationship(user_id, contact_id)
        if not relationship:
            return

        interactions = self.db.query(RecruiterInteraction).filter(
            RecruiterInteraction.user_id == user_id,
            RecruiterInteraction.company_contact_id == contact_id,
        ).all()

        relationship.total_interactions = len(interactions)
        relationship.outbound_count = sum(1 for i in interactions if i.direction == OutreachDirection.OUTBOUND)
        relationship.inbound_count = sum(1 for i in interactions if i.direction == OutreachDirection.INBOUND)

        if interactions:
            relationship.last_interaction_at = max(i.created_at for i in interactions)
            outbound = [i for i in interactions if i.direction == OutreachDirection.OUTBOUND]
            inbound = [i for i in interactions if i.direction == OutreachDirection.INBOUND]
            if outbound:
                relationship.last_outbound_at = max(i.created_at for i in outbound)
            if inbound:
                relationship.last_inbound_at = max(i.created_at for i in inbound)

        # Recalculate strength
        strength = 0
        for i in interactions:
            if i.direction == OutreachDirection.INBOUND:
                strength += 5
            elif i.status == OutreachStatus.REPLIED:
                strength += 3
            elif i.status == OutreachStatus.OPENED:
                strength += 1
            elif i.status == OutreachStatus.BOUNCED:
                strength -= 10
        relationship.relationship_strength = max(0, min(100, strength))

        # Update trust level
        if relationship.relationship_strength >= 70:
            relationship.trust_level = "high"
        elif relationship.relationship_strength >= 30:
            relationship.trust_level = "medium"
        else:
            relationship.trust_level = "low"

        self.db.commit()

    def add_relationship_tag(
        self,
        user_id: int,
        contact_id: int,
        tag: str,
    ) -> ContactRelationship:
        """Add a tag to a relationship."""
        relationship = self.get_or_create_relationship(user_id, contact_id)
        tags = list(relationship.tags or [])
        if tag not in tags:
            tags.append(tag)
            relationship.tags = tags
            self.db.commit()
            self.db.refresh(relationship)
        return relationship

    def remove_relationship_tag(
        self,
        user_id: int,
        contact_id: int,
        tag: str,
    ) -> ContactRelationship:
        """Remove a tag from a relationship."""
        relationship = self.get_or_create_relationship(user_id, contact_id)
        tags = list(relationship.tags or [])
        if tag in tags:
            tags.remove(tag)
            relationship.tags = tags
            self.db.commit()
            self.db.refresh(relationship)
        return relationship

    # =============================================================================
    # OutreachAnalytics Operations
    # =============================================================================

    def get_analytics(
        self,
        user_id: int,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
    ) -> List[OutreachAnalytics]:
        """Get analytics for a date range."""
        q = self.db.query(OutreachAnalytics).filter(OutreachAnalytics.user_id == user_id)

        if start_date:
            q = q.filter(OutreachAnalytics.date >= start_date)
        if end_date:
            q = q.filter(OutreachAnalytics.date <= end_date)

        return q.order_by(desc(OutreachAnalytics.date)).all()

    def get_latest_analytics(self, user_id: int) -> Optional[OutreachAnalytics]:
        """Get the most recent analytics record."""
        return self.db.query(OutreachAnalytics).filter(
            OutreachAnalytics.user_id == user_id
        ).order_by(desc(OutreachAnalytics.date)).first()

    def calculate_daily_analytics(
        self,
        user_id: int,
        date: Optional[datetime] = None,
    ) -> OutreachAnalytics:
        """Calculate and store daily analytics."""
        if date is None:
            date = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)

        # Get or create analytics record
        analytics = self.db.query(OutreachAnalytics).filter(
            OutreachAnalytics.user_id == user_id,
            func.date(OutreachAnalytics.date) == date.date(),
        ).first()

        if not analytics:
            analytics = OutreachAnalytics(user_id=user_id, date=date)
            self.db.add(analytics)

        # Calculate metrics for the day
        start_of_day = date.replace(hour=0, minute=0, second=0, microsecond=0)
        end_of_day = start_of_day + timedelta(days=1)

        interactions = self.db.query(RecruiterInteraction).filter(
            RecruiterInteraction.user_id == user_id,
            RecruiterInteraction.created_at >= start_of_day,
            RecruiterInteraction.created_at < end_of_day,
        ).all()

        # Channel breakdown
        analytics.email_sent = sum(1 for i in interactions if i.channel == OutreachChannel.EMAIL and i.direction == OutreachDirection.OUTBOUND)
        analytics.email_opened = sum(1 for i in interactions if i.channel == OutreachChannel.EMAIL and i.opened_at is not None)
        analytics.email_replied = sum(1 for i in interactions if i.channel == OutreachChannel.EMAIL and i.replied_at is not None)
        analytics.email_bounced = sum(1 for i in interactions if i.channel == OutreachChannel.EMAIL and i.status == OutreachStatus.BOUNCED)
        analytics.linkedin_sent = sum(1 for i in interactions if i.channel == OutreachChannel.LINKEDIN and i.direction == OutreachDirection.OUTBOUND)
        analytics.linkedin_replied = sum(1 for i in interactions if i.channel == OutreachChannel.LINKEDIN and i.replied_at is not None)

        # Type breakdown
        analytics.initial_sent = sum(1 for i in interactions if i.outreach_type == OutreachType.INITIAL_CONTACT and i.direction == OutreachDirection.OUTBOUND)
        analytics.followup_sent = sum(1 for i in interactions if i.outreach_type == OutreachType.FOLLOW_UP and i.direction == OutreachDirection.OUTBOUND)

        # Rates
        total_sent = analytics.email_sent + analytics.linkedin_sent
        total_opened = analytics.email_opened + analytics.linkedin_replied  # LinkedIn doesn't track opens
        total_replied = analytics.email_replied + analytics.linkedin_replied

        analytics.overall_open_rate = (total_opened / total_sent * 100) if total_sent > 0 else 0.0
        analytics.overall_reply_rate = (total_replied / total_sent * 100) if total_sent > 0 else 0.0

        # Top performers
        # Top template
        template_stats = {}
        for i in interactions:
            if i.outreach_type and i.direction == OutreachDirection.OUTBOUND:
                # We'd need to link to template - skipping for now
                pass

        self.db.commit()
        self.db.refresh(analytics)
        return analytics

    def get_overall_stats(self, user_id: int) -> Dict[str, Any]:
        """Get overall outreach statistics."""
        interactions = self.db.query(RecruiterInteraction).filter(
            RecruiterInteraction.user_id == user_id
        ).all()

        total_outbound = sum(1 for i in interactions if i.direction == OutreachDirection.OUTBOUND)
        total_inbound = sum(1 for i in interactions if i.direction == OutreachDirection.INBOUND)
        total_replied = sum(1 for i in interactions if i.replied_at is not None)
        total_opened = sum(1 for i in interactions if i.opened_at is not None)
        total_bounced = sum(1 for i in interactions if i.status == OutreachStatus.BOUNCED)

        # By channel
        email_sent = sum(1 for i in interactions if i.channel == OutreachChannel.EMAIL and i.direction == OutreachDirection.OUTBOUND)
        email_opened = sum(1 for i in interactions if i.channel == OutreachChannel.EMAIL and i.opened_at is not None)
        email_replied = sum(1 for i in interactions if i.channel == OutreachChannel.EMAIL and i.replied_at is not None)
        linkedin_sent = sum(1 for i in interactions if i.channel == OutreachChannel.LINKEDIN and i.direction == OutreachDirection.OUTBOUND)
        linkedin_replied = sum(1 for i in interactions if i.channel == OutreachChannel.LINKEDIN and i.replied_at is not None)

        # By type
        initial_sent = sum(1 for i in interactions if i.outreach_type == OutreachType.INITIAL_CONTACT and i.direction == OutreachDirection.OUTBOUND)
        followup_sent = sum(1 for i in interactions if i.outreach_type == OutreachType.FOLLOW_UP and i.direction == OutreachDirection.OUTBOUND)

        # Response times
        response_times = []
        for i in interactions:
            if i.direction == OutreachDirection.INBOUND and i.sent_at and i.replied_at:
                hours = (i.replied_at - i.sent_at).total_seconds() / 3600
                response_times.append(hours)

        avg_response_time = sum(response_times) / len(response_times) if response_times else 0

        # Top contacts
        contact_stats = {}
        for i in interactions:
            if i.direction == OutreachDirection.INBOUND:
                contact_stats[i.company_contact_id] = contact_stats.get(i.company_contact_id, 0) + 1

        top_contacts = sorted(contact_stats.items(), key=lambda x: x[1], reverse=True)[:5]

        return {
            "total_interactions": len(interactions),
            "total_outbound": total_outbound,
            "total_inbound": total_inbound,
            "total_replied": total_replied,
            "total_opened": total_opened,
            "total_bounced": total_bounced,
            "overall_reply_rate": (total_replied / total_outbound * 100) if total_outbound > 0 else 0,
            "overall_open_rate": (total_opened / total_outbound * 100) if total_outbound > 0 else 0,
            "bounce_rate": (total_bounced / total_outbound * 100) if total_outbound > 0 else 0,
            "avg_response_time_hours": round(avg_response_time, 1),
            "by_channel": {
                "email": {
                    "sent": email_sent,
                    "opened": email_opened,
                    "replied": email_replied,
                    "open_rate": (email_opened / email_sent * 100) if email_sent > 0 else 0,
                    "reply_rate": (email_replied / email_sent * 100) if email_sent > 0 else 0,
                },
                "linkedin": {
                    "sent": linkedin_sent,
                    "replied": linkedin_replied,
                    "reply_rate": (linkedin_replied / linkedin_sent * 100) if linkedin_sent > 0 else 0,
                },
            },
            "by_type": {
                "initial_contact": initial_sent,
                "follow_up": followup_sent,
            },
            "top_contacts": [
                {"contact_id": cid, "inbound_count": count}
                for cid, count in top_contacts
            ],
        }

    # =============================================================================
    # Contact Operations (CompanyContact)
    # =============================================================================

    def get_contact(self, contact_id: int) -> Optional[CompanyContact]:
        """Get a contact by ID."""
        return self.db.get(CompanyContact, contact_id)

    def list_contacts_for_user(
        self,
        user_id: int,
        company_id: Optional[int] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> List[CompanyContact]:
        """List contacts accessible to user (via company intelligence)."""
        # This would typically join through company profiles the user has access to
        q = self.db.query(CompanyContact)
        if company_id:
            q = q.filter(CompanyContact.company_profile_id == company_id)
        return q.limit(limit).offset(offset).all()