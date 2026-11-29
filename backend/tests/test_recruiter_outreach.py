"""Tests for Recruiter Outreach service."""
import pytest
from datetime import datetime, timezone, timedelta
from sqlalchemy.orm import Session

from app.models.recruiter_outreach import (
    RecruiterInteraction,
    OutreachSequence,
    OutreachSequenceStep,
    OutreachTemplate,
    ContactRelationship,
    OutreachAnalytics,
    OutreachChannel,
    OutreachDirection,
    OutreachStatus,
    OutreachType,
)
from app.models.company_intelligence import CompanyContact, CompanyProfile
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
from app.services.recruiter_outreach.service import RecruiterOutreachService


class TestRecruiterOutreachService:
    """Tests for RecruiterOutreachService class."""

    @pytest.fixture
    def service(self, db_session):
        """Create a RecruiterOutreachService instance."""
        return RecruiterOutreachService(db_session)

    @pytest.fixture
    def test_contact(self, db_session):
        """Create a test contact for outreach."""
        company = CompanyProfile(
            name="Test Company",
            description="A test company",
        )
        db_session.add(company)
        db_session.commit()
        db_session.refresh(company)

        contact = CompanyContact(
            company_profile_id=company.id,
            full_name="Jane Recruiter",
            professional_email="jane@test.com",
            job_title="Senior Recruiter",
            source_url="https://example.com",
            source_type="manual",
        )
        db_session.add(contact)
        db_session.commit()
        db_session.refresh(contact)
        return contact


class TestInteractionCRUD(TestRecruiterOutreachService):
    """Tests for RecruiterInteraction CRUD operations."""

    def test_create_interaction(self, service: RecruiterOutreachService, test_contact: CompanyContact):
        """Test creating a new interaction."""
        payload = RecruiterInteractionCreate(
            company_contact_id=test_contact.id,
            channel=OutreachChannel.EMAIL,
            direction=OutreachDirection.OUTBOUND,
            outreach_type=OutreachType.INITIAL_CONTACT,
            subject="Interest in Software Engineer role",
            body="Hi Jane, I'm interested...",
        )

        interaction = service.create_interaction(user_id=1, payload=payload)

        assert interaction.user_id == 1
        assert interaction.company_contact_id == test_contact.id
        assert interaction.channel == OutreachChannel.EMAIL
        assert interaction.direction == OutreachDirection.OUTBOUND
        assert interaction.outreach_type == OutreachType.INITIAL_CONTACT
        assert interaction.subject == "Interest in Software Engineer role"
        assert interaction.status == OutreachStatus.DRAFT

    def test_create_interaction_invalid_contact(self, service: RecruiterOutreachService):
        """Test creating interaction with non-existent contact raises error."""
        payload = RecruiterInteractionCreate(
            company_contact_id=999,
            channel=OutreachChannel.EMAIL,
            direction=OutreachDirection.OUTBOUND,
            outreach_type=OutreachType.INITIAL_CONTACT,
        )

        with pytest.raises(Exception, match="Contact not found"):
            service.create_interaction(user_id=1, payload=payload)

    def test_get_interaction(self, service: RecruiterOutreachService, test_contact: CompanyContact):
        """Test retrieving an interaction by ID."""
        payload = RecruiterInteractionCreate(
            company_contact_id=test_contact.id,
            channel=OutreachChannel.EMAIL,
            direction=OutreachDirection.OUTBOUND,
            outreach_type=OutreachType.INITIAL_CONTACT,
        )
        created = service.create_interaction(user_id=1, payload=payload)

        result = service.get_interaction(user_id=1, interaction_id=created.id)
        assert result.id == created.id
        assert result.subject == created.subject

    def test_get_interaction_not_found(self, service: RecruiterOutreachService):
        """Test retrieving non-existent interaction raises error."""
        with pytest.raises(Exception, match="Interaction not found"):
            service.get_interaction(user_id=1, interaction_id=999)

    def test_get_interaction_wrong_user(self, service: RecruiterOutreachService, test_contact: CompanyContact):
        """Test retrieving interaction by different user raises error."""
        payload = RecruiterInteractionCreate(
            company_contact_id=test_contact.id,
            channel=OutreachChannel.EMAIL,
            direction=OutreachDirection.OUTBOUND,
            outreach_type=OutreachType.INITIAL_CONTACT,
        )
        created = service.create_interaction(user_id=1, payload=payload)

        with pytest.raises(Exception, match="Interaction not found"):
            service.get_interaction(user_id=2, interaction_id=created.id)

    def test_list_interactions(self, service: RecruiterOutreachService, test_contact: CompanyContact):
        """Test listing interactions with filters."""
        # Create multiple interactions
        payload1 = RecruiterInteractionCreate(
            company_contact_id=test_contact.id,
            channel=OutreachChannel.EMAIL,
            direction=OutreachDirection.OUTBOUND,
            outreach_type=OutreachType.INITIAL_CONTACT,
            subject="Email 1",
        )
        payload2 = RecruiterInteractionCreate(
            company_contact_id=test_contact.id,
            channel=OutreachChannel.LINKEDIN,
            direction=OutreachDirection.OUTBOUND,
            outreach_type=OutreachType.FOLLOW_UP,
            subject="LinkedIn 1",
        )
        payload3 = RecruiterInteractionCreate(
            company_contact_id=test_contact.id,
            channel=OutreachChannel.EMAIL,
            direction=OutreachDirection.INBOUND,
            outreach_type=OutreachType.FOLLOW_UP,
            subject="Reply",
        )

        service.create_interaction(user_id=1, payload=payload1)
        service.create_interaction(user_id=1, payload=payload2)
        service.create_interaction(user_id=1, payload=payload3)

        # List all
        interactions = service.list_interactions(user_id=1)
        assert len(interactions) == 3

        # Filter by channel
        email_interactions = service.list_interactions(user_id=1, channel=OutreachChannel.EMAIL)
        assert len(email_interactions) == 2

        # Filter by direction
        outbound = service.list_interactions(user_id=1, direction=OutreachDirection.OUTBOUND)
        assert len(outbound) == 2

        # Filter by type
        initial = service.list_interactions(user_id=1, outreach_type=OutreachType.INITIAL_CONTACT)
        assert len(initial) == 1

    def test_update_interaction(self, service: RecruiterOutreachService, test_contact: CompanyContact):
        """Test updating an interaction."""
        payload = RecruiterInteractionCreate(
            company_contact_id=test_contact.id,
            channel=OutreachChannel.EMAIL,
            direction=OutreachDirection.OUTBOUND,
            outreach_type=OutreachType.INITIAL_CONTACT,
            subject="Original Subject",
        )
        created = service.create_interaction(user_id=1, payload=payload)

        update_payload = RecruiterInteractionUpdate(
            subject="Updated Subject",
            status=OutreachStatus.SENT,
        )
        updated = service.update_interaction(user_id=1, interaction_id=created.id, payload=update_payload)

        assert updated.subject == "Updated Subject"
        assert updated.status == OutreachStatus.SENT
        assert updated.sent_at is not None  # Auto-set when status changes to SENT

    def test_update_interaction_not_found(self, service: RecruiterOutreachService):
        """Test updating non-existent interaction raises error."""
        update_payload = RecruiterInteractionUpdate(subject="New Subject")
        with pytest.raises(Exception, match="Interaction not found"):
            service.update_interaction(user_id=1, interaction_id=999, payload=update_payload)

    def test_delete_interaction(self, service: RecruiterOutreachService, test_contact: CompanyContact):
        """Test deleting an interaction."""
        payload = RecruiterInteractionCreate(
            company_contact_id=test_contact.id,
            channel=OutreachChannel.EMAIL,
            direction=OutreachDirection.OUTBOUND,
            outreach_type=OutreachType.INITIAL_CONTACT,
        )
        created = service.create_interaction(user_id=1, payload=payload)

        service.delete_interaction(user_id=1, interaction_id=created.id)

        # Verify deleted
        with pytest.raises(Exception, match="Interaction not found"):
            service.get_interaction(user_id=1, interaction_id=created.id)

    def test_mark_interaction_sent(self, service: RecruiterOutreachService, test_contact: CompanyContact):
        """Test marking an interaction as sent with tracking info."""
        payload = RecruiterInteractionCreate(
            company_contact_id=test_contact.id,
            channel=OutreachChannel.EMAIL,
            direction=OutreachDirection.OUTBOUND,
            outreach_type=OutreachType.INITIAL_CONTACT,
        )
        created = service.create_interaction(user_id=1, payload=payload)

        sent = service.mark_interaction_sent(
            user_id=1,
            interaction_id=created.id,
            external_id="ext-123",
            message_id="msg-456",
            tracking_pixel_id="pixel-789",
        )

        assert sent.status == OutreachStatus.SENT
        assert sent.external_id == "ext-123"
        assert sent.message_id == "msg-456"
        assert sent.tracking_pixel_id == "pixel-789"
        assert sent.sent_at is not None

    def test_mark_interaction_opened(self, service: RecruiterOutreachService, test_contact: CompanyContact):
        """Test marking an interaction as opened (tracking pixel)."""
        payload = RecruiterInteractionCreate(
            company_contact_id=test_contact.id,
            channel=OutreachChannel.EMAIL,
            direction=OutreachDirection.OUTBOUND,
            outreach_type=OutreachType.INITIAL_CONTACT,
        )
        created = service.create_interaction(user_id=1, payload=payload)
        service.mark_interaction_sent(user_id=1, interaction_id=created.id)

        opened = service.mark_interaction_opened(user_id=1, interaction_id=created.id)

        assert opened.status == OutreachStatus.OPENED
        assert opened.opened_at is not None

    def test_mark_interaction_opened_not_sent(self, service: RecruiterOutreachService, test_contact: CompanyContact):
        """Test marking as opened when not sent doesn't change status."""
        payload = RecruiterInteractionCreate(
            company_contact_id=test_contact.id,
            channel=OutreachChannel.EMAIL,
            direction=OutreachDirection.OUTBOUND,
            outreach_type=OutreachType.INITIAL_CONTACT,
        )
        created = service.create_interaction(user_id=1, payload=payload)

        # Not sent yet, should not change
        result = service.mark_interaction_opened(user_id=1, interaction_id=created.id)
        assert result.status == OutreachStatus.DRAFT
        assert result.opened_at is None

    def test_mark_interaction_replied(self, service: RecruiterOutreachService, test_contact: CompanyContact):
        """Test marking an interaction as replied and creating inbound record."""
        payload = RecruiterInteractionCreate(
            company_contact_id=test_contact.id,
            channel=OutreachChannel.EMAIL,
            direction=OutreachDirection.OUTBOUND,
            outreach_type=OutreachType.INITIAL_CONTACT,
            subject="Initial",
        )
        created = service.create_interaction(user_id=1, payload=payload)
        service.mark_interaction_sent(user_id=1, interaction_id=created.id)

        original = service.mark_interaction_replied(
            user_id=1,
            interaction_id=created.id,
            reply_body="Thanks for reaching out!",
            reply_subject="Re: Initial",
        )

        assert original.status == OutreachStatus.REPLIED
        assert original.replied_at is not None

        # Check inbound reply was created
        interactions = service.list_interactions(user_id=1, direction=OutreachDirection.INBOUND)
        assert len(interactions) == 1
        assert interactions[0].body == "Thanks for reaching out!"
        assert interactions[0].in_reply_to_id == created.id

    def test_get_thread(self, service: RecruiterOutreachService, test_contact: CompanyContact):
        """Test getting all interactions in a thread."""
        payload = RecruiterInteractionCreate(
            company_contact_id=test_contact.id,
            channel=OutreachChannel.EMAIL,
            direction=OutreachDirection.OUTBOUND,
            outreach_type=OutreachType.INITIAL_CONTACT,
            subject="Thread Start",
        )
        created = service.create_interaction(user_id=1, payload=payload)
        service.mark_interaction_sent(user_id=1, interaction_id=created.id)
        service.mark_interaction_replied(user_id=1, interaction_id=created.id, reply_body="Reply")

        thread = service.get_thread(user_id=1, thread_id=created.thread_id)

        assert len(thread) == 2
        assert thread[0].id == created.id
        assert thread[1].direction == OutreachDirection.INBOUND


class TestSequenceCRUD(TestRecruiterOutreachService):
    """Tests for OutreachSequence CRUD operations."""

    def test_create_sequence(self, service: RecruiterOutreachService, test_contact: CompanyContact):
        """Test creating a new sequence."""
        payload = OutreachSequenceCreate(
            name="Test Sequence",
            description="A test sequence",
            target_contact_ids=[test_contact.id],
            target_job_id=1,
            steps=[
                {"step_number": 1, "channel": "email", "template_id": None},
                {"step_number": 2, "channel": "linkedin", "template_id": None},
            ],
            max_steps=3,
            stop_on_reply=True,
            timezone="UTC",
        )

        sequence = service.create_sequence(user_id=1, payload=payload)

        assert sequence.user_id == 1
        assert sequence.name == "Test Sequence"
        assert sequence.target_contact_ids == [test_contact.id]
        assert sequence.target_job_id == 1
        assert sequence.max_steps == 3
        assert sequence.stop_on_reply is True
        assert sequence.active is False
        assert sequence.total_contacts == 1

        # Check steps were created

        # Check steps were created
        steps = service.get_sequence_steps(user_id=1, sequence_id=sequence.id)
        assert len(steps) == 2
        assert steps[0].step_number == 1
        assert steps[0].channel == OutreachChannel.EMAIL
        assert steps[1].step_number == 2
        assert steps[1].channel == OutreachChannel.LINKEDIN

    def test_get_sequence(self, service: RecruiterOutreachService, test_contact: CompanyContact):
        """Test retrieving a sequence by ID."""
        payload = OutreachSequenceCreate(
            name="Test",
            target_contact_ids=[test_contact.id],
            steps=[{"step_number": 1, "channel": "email"}],
        )
        created = service.create_sequence(user_id=1, payload=payload)

        result = service.get_sequence(user_id=1, sequence_id=created.id)
        assert result.id == created.id
        assert result.name == "Test"

    def test_get_sequence_not_found(self, service: RecruiterOutreachService):
        """Test retrieving non-existent sequence raises error."""
        with pytest.raises(Exception, match="Sequence not found"):
            service.get_sequence(user_id=1, sequence_id=999)

    def test_list_sequences(self, service: RecruiterOutreachService, test_contact: CompanyContact):
        """Test listing sequences."""
        payload1 = OutreachSequenceCreate(name="Seq 1", target_contact_ids=[test_contact.id], steps=[{"step_number": 1, "channel": "email"}])
        payload2 = OutreachSequenceCreate(name="Seq 2", target_contact_ids=[test_contact.id], steps=[{"step_number": 1, "channel": "email"}])

        service.create_sequence(user_id=1, payload=payload1)
        service.create_sequence(user_id=1, payload=payload2)

        sequences = service.list_sequences(user_id=1)
        assert len(sequences) == 2

        # Filter active only
        active = service.list_sequences(user_id=1, active_only=True)
        assert len(active) == 0

    def test_update_sequence(self, service: RecruiterOutreachService, test_contact: CompanyContact):
        """Test updating a sequence."""
        payload = OutreachSequenceCreate(
            name="Original",
            target_contact_ids=[test_contact.id],
            steps=[{"step_number": 1, "channel": "email"}],
        )
        created = service.create_sequence(user_id=1, payload=payload)

        update_payload = OutreachSequenceUpdate(name="Updated", description="New desc", active=True)
        updated = service.update_sequence(user_id=1, sequence_id=created.id, payload=update_payload)

        assert updated.name == "Updated"
        assert updated.description == "New desc"
        assert updated.active is True

    def test_update_sequence_contact_ids_recreates_steps(self, service: RecruiterOutreachService, test_contact: CompanyContact, db_session):
        """Test that changing target_contact_ids recreates pending steps."""
        contact2 = CompanyContact(
            company_profile_id=test_contact.company_profile_id,
            full_name="John Recruiter",
            professional_email="john@test.com",
            job_title="Recruiter",
            source_url="https://example.com",
            source_type="manual",
        )
        db_session.add(contact2)
        db_session.commit()
        db_session.refresh(contact2)

        payload = OutreachSequenceCreate(
            name="Test",
            target_contact_ids=[test_contact.id],
            steps=[{"step_number": 1, "channel": "email"}],
        )
        created = service.create_sequence(user_id=1, payload=payload)

        # Change contact IDs
        update_payload = OutreachSequenceUpdate(target_contact_ids=[contact2.id])
        updated = service.update_sequence(user_id=1, sequence_id=created.id, payload=update_payload)

        assert updated.target_contact_ids == [contact2.id]
        steps = service.get_sequence_steps(user_id=1, sequence_id=created.id)
        assert len(steps) == 1
        assert steps[0].company_contact_id == contact2.id

    def test_delete_sequence(self, service: RecruiterOutreachService, test_contact: CompanyContact):
        """Test deleting a sequence."""
        payload = OutreachSequenceCreate(
            name="Test",
            target_contact_ids=[test_contact.id],
            steps=[{"step_number": 1, "channel": "email"}],
        )
        created = service.create_sequence(user_id=1, payload=payload)

        service.delete_sequence(user_id=1, sequence_id=created.id)

        with pytest.raises(Exception, match="Sequence not found"):
            service.get_sequence(user_id=1, sequence_id=created.id)

    def test_start_sequence(self, service: RecruiterOutreachService, test_contact: CompanyContact):
        """Test starting a sequence schedules first steps."""
        payload = OutreachSequenceCreate(
            name="Test",
            target_contact_ids=[test_contact.id],
            steps=[
                {"step_number": 1, "channel": "email"},
                {"step_number": 2, "channel": "linkedin"},
            ],
        )
        created = service.create_sequence(user_id=1, payload=payload)

        started = service.start_sequence(user_id=1, sequence_id=created.id)

        assert started.active is True
        assert started.started_at is not None

        # First step should be scheduled
        steps = service.get_sequence_steps(user_id=1, sequence_id=created.id)
        step1 = next(s for s in steps if s.step_number == 1)
        step2 = next(s for s in steps if s.step_number == 2)
        assert step1.status == "scheduled"
        assert step1.scheduled_at is not None
        assert step2.status == "pending"  # Not scheduled yet

    def test_get_sequence_steps(self, service: RecruiterOutreachService, test_contact: CompanyContact):
        """Test getting steps for a sequence."""
        payload = OutreachSequenceCreate(
            name="Test",
            target_contact_ids=[test_contact.id],
            steps=[{"step_number": 1, "channel": "email"}, {"step_number": 2, "channel": "linkedin"}],
        )
        created = service.create_sequence(user_id=1, payload=payload)

        steps = service.get_sequence_steps(user_id=1, sequence_id=created.id)
        assert len(steps) == 2
        assert steps[0].step_number == 1
        assert steps[1].step_number == 2

        # Filter by contact
        steps_contact = service.get_sequence_steps(user_id=1, sequence_id=created.id, contact_id=test_contact.id)
        assert len(steps_contact) == 2

    def test_get_sequence_stats(self, service: RecruiterOutreachService, test_contact: CompanyContact):
        """Test getting sequence statistics."""
        payload = OutreachSequenceCreate(
            name="Test",
            target_contact_ids=[test_contact.id],
            steps=[
                {"step_number": 1, "channel": "email"},
                {"step_number": 2, "channel": "linkedin"},
            ],
        )
        created = service.create_sequence(user_id=1, payload=payload)

        # Execute first step
        steps = service.get_sequence_steps(user_id=1, sequence_id=created.id)
        service.execute_sequence_step(user_id=1, step_id=steps[0].id)

        stats = service.get_sequence_stats(user_id=1, sequence_id=created.id)

        assert stats["total_steps"] == 2
        assert stats["sent"] == 1
        assert stats["pending"] == 1
        assert stats["contacts_reached"] == 1


class TestSequenceStepOperations(TestRecruiterOutreachService):
    """Tests for OutreachSequenceStep operations."""

    def test_create_sequence_step(self, service: RecruiterOutreachService, test_contact: CompanyContact):
        """Test creating a single sequence step."""
        # First create a sequence
        payload = OutreachSequenceCreate(
            name="Test",
            target_contact_ids=[test_contact.id],
            steps=[{"step_number": 1, "channel": "email"}],
        )
        sequence = service.create_sequence(user_id=1, payload=payload)

        step_payload = OutreachSequenceStepCreate(
            sequence_id=sequence.id,
            company_contact_id=test_contact.id,
            step_number=3,
            channel=OutreachChannel.LINKEDIN,
        )
        step = service.create_sequence_step(user_id=1, payload=step_payload)

        assert step.sequence_id == sequence.id
        assert step.company_contact_id == test_contact.id
        assert step.step_number == 3
        assert step.channel == OutreachChannel.LINKEDIN
        assert step.status == "pending"

    def test_update_sequence_step(self, service: RecruiterOutreachService, test_contact: CompanyContact):
        """Test updating a sequence step."""
        payload = OutreachSequenceCreate(
            name="Test",
            target_contact_ids=[test_contact.id],
            steps=[{"step_number": 1, "channel": "email"}],
        )
        sequence = service.create_sequence(user_id=1, payload=payload)
        steps = service.get_sequence_steps(user_id=1, sequence_id=sequence.id)
        step = steps[0]

        update_payload = OutreachSequenceStepUpdate(
            status="sent",
            template_id=1,
        )
        updated = service.update_sequence_step(user_id=1, step_id=step.id, payload=update_payload)

        assert updated.status == "sent"
        assert updated.template_id == 1

    def test_execute_sequence_step(self, service: RecruiterOutreachService, test_contact: CompanyContact):
        """Test executing a sequence step."""
        payload = OutreachSequenceCreate(
            name="Test",
            target_contact_ids=[test_contact.id],
            steps=[{"step_number": 1, "channel": "email"}],
        )
        sequence = service.create_sequence(user_id=1, payload=payload)
        steps = service.get_sequence_steps(user_id=1, sequence_id=sequence.id)
        step = steps[0]

        executed = service.execute_sequence_step(user_id=1, step_id=step.id, interaction_id=100)

        assert executed.status == "sent"
        assert executed.sent_at is not None
        assert executed.interaction_id == 100

        # Check sequence stats updated
        stats = service.get_sequence_stats(user_id=1, sequence_id=sequence.id)
        assert stats["sent"] == 1

    def test_skip_sequence_step(self, service: RecruiterOutreachService, test_contact: CompanyContact):
        """Test skipping a sequence step."""
        payload = OutreachSequenceCreate(
            name="Test",
            target_contact_ids=[test_contact.id],
            steps=[{"step_number": 1, "channel": "email"}],
        )
        sequence = service.create_sequence(user_id=1, payload=payload)
        steps = service.get_sequence_steps(user_id=1, sequence_id=sequence.id)
        step = steps[0]

        skipped = service.skip_sequence_step(user_id=1, step_id=step.id, reason="Contact opted out")

        assert skipped.status == "skipped"
        assert skipped.skipped_reason == "Contact opted out"


class TestTemplateOperations(TestRecruiterOutreachService):
    """Tests for OutreachTemplate operations."""

    def test_create_template(self, service: RecruiterOutreachService):
        """Test creating a new template."""
        payload = OutreachTemplateCreate(
            name="Custom Template",
            description="My custom template",
            outreach_type=OutreachType.INITIAL_CONTACT,
            channel=OutreachChannel.EMAIL,
            subject_template="Hello {{contact_name}}",
            body_template="Hi {{contact_name}}, I'm interested in {{job_title}}",
            placeholders={
                "contact_name": {"label": "Contact Name", "required": True, "example": "Jane"},
                "job_title": {"label": "Job Title", "required": True, "example": "Engineer"},
            },
            default_delay_days=2,
        )

        template = service.create_template(user_id=1, payload=payload)

        assert template.user_id == 1
        assert template.name == "Custom Template"
        assert template.outreach_type == OutreachType.INITIAL_CONTACT
        assert template.channel == OutreachChannel.EMAIL
        assert template.subject_template == "Hello {{contact_name}}"
        assert template.default_delay_days == 2
        assert template.is_system is False

    def test_get_template(self, service: RecruiterOutreachService):
        """Test getting a template by ID."""
        payload = OutreachTemplateCreate(
            name="Test Template",
            outreach_type=OutreachType.INITIAL_CONTACT,
            channel=OutreachChannel.EMAIL,
            subject_template="Subject",
            body_template="Body",
        )
        created = service.create_template(user_id=1, payload=payload)

        result = service.get_template(user_id=1, template_id=created.id)
        assert result.id == created.id

    def test_get_template_not_found(self, service: RecruiterOutreachService):
        """Test getting non-existent template raises error."""
        with pytest.raises(Exception, match="Template not found"):
            service.get_template(user_id=1, template_id=999)

    def test_list_templates(self, service: RecruiterOutreachService):
        """Test listing templates with filters."""
        payload1 = OutreachTemplateCreate(name="Email 1", outreach_type=OutreachType.INITIAL_CONTACT, channel=OutreachChannel.EMAIL, subject_template="S", body_template="B")
        payload2 = OutreachTemplateCreate(name="LinkedIn 1", outreach_type=OutreachType.NETWORKING, channel=OutreachChannel.LINKEDIN, subject_template=None, body_template="B")
        payload3 = OutreachTemplateCreate(name="Email 2", outreach_type=OutreachType.FOLLOW_UP, channel=OutreachChannel.EMAIL, subject_template="S", body_template="B")

        service.create_template(user_id=1, payload=payload1)
        service.create_template(user_id=1, payload=payload2)
        service.create_template(user_id=1, payload=payload3)

        all_templates = service.list_templates(user_id=1)
        assert len(all_templates) == 3

        email_templates = service.list_templates(user_id=1, channel=OutreachChannel.EMAIL)
        assert len(email_templates) == 2

        initial_templates = service.list_templates(user_id=1, outreach_type=OutreachType.INITIAL_CONTACT)
        assert len(initial_templates) == 1

    def test_update_template(self, service: RecruiterOutreachService):
        """Test updating a template."""
        payload = OutreachTemplateCreate(
            name="Original",
            outreach_type=OutreachType.INITIAL_CONTACT,
            channel=OutreachChannel.EMAIL,
            subject_template="Original",
            body_template="Original",
        )
        created = service.create_template(user_id=1, payload=payload)

        update_payload = OutreachTemplateUpdate(name="Updated", subject_template="Updated Subject")
        updated = service.update_template(user_id=1, template_id=created.id, payload=update_payload)

        assert updated.name == "Updated"
        assert updated.subject_template == "Updated Subject"

    def test_update_template_not_found(self, service: RecruiterOutreachService):
        """Test updating non-existent template raises error."""
        update_payload = OutreachTemplateUpdate(name="New")
        with pytest.raises(Exception, match="Template not found"):
            service.update_template(user_id=1, template_id=999, payload=update_payload)

    def test_update_template_wrong_user(self, service: RecruiterOutreachService):
        """Test updating another user's template raises error."""
        payload = OutreachTemplateCreate(name="User1", outreach_type=OutreachType.INITIAL_CONTACT, channel=OutreachChannel.EMAIL, subject_template="S", body_template="B")
        created = service.create_template(user_id=1, payload=payload)

        update_payload = OutreachTemplateUpdate(name="Hacked")
        with pytest.raises(Exception, match="Template not found"):
            service.update_template(user_id=2, template_id=created.id, payload=update_payload)

    def test_delete_template(self, service: RecruiterOutreachService):
        """Test deleting a user-created template."""
        payload = OutreachTemplateCreate(name="To Delete", outreach_type=OutreachType.INITIAL_CONTACT, channel=OutreachChannel.EMAIL, subject_template="S", body_template="B")
        created = service.create_template(user_id=1, payload=payload)

        service.delete_template(user_id=1, template_id=created.id)

        with pytest.raises(Exception, match="Template not found"):
            service.get_template(user_id=1, template_id=created.id)

    def test_delete_system_template_raises(self, service: RecruiterOutreachService):
        """Test deleting a system template raises error."""
        # Create system templates
        service.create_system_templates()

        system_templates = service.get_system_templates()
        assert len(system_templates) > 0

        system_template = system_templates[0]
        with pytest.raises(Exception, match="Cannot delete system template"):
            service.delete_template(user_id=1, template_id=system_template.id)

    def test_render_template(self, service: RecruiterOutreachService):
        """Test rendering a template with variables."""
        payload = OutreachTemplateCreate(
            name="Test",
            outreach_type=OutreachType.INITIAL_CONTACT,
            channel=OutreachChannel.EMAIL,
            subject_template="Hello {{contact_name}}",
            body_template="Hi {{contact_name}}, I'm {{sender_name}} applying for {{job_title}}",
            placeholders={},
        )
        created = service.create_template(user_id=1, payload=payload)

        subject, body = service.render_template(
            template_id=created.id,
            variables={
                "contact_name": "Jane",
                "sender_name": "John",
                "job_title": "Software Engineer",
            },
            user_id=1,
        )

        assert subject == "Hello Jane"
        assert body == "Hi Jane, I'm John applying for Software Engineer"

        # Check usage count incremented
        template = service.get_template(user_id=1, template_id=created.id)
        assert template.usage_count == 1

    def test_get_system_templates(self, service: RecruiterOutreachService):
        """Test getting all system templates."""
        # Initially no system templates
        templates = service.get_system_templates()
        assert len(templates) == 0

        # Create them
        created = service.create_system_templates()
        assert len(created) == 4  # 4 default templates

        templates = service.get_system_templates()
        assert len(templates) == 4

        # Check template names
        names = [t.name for t in templates]
        assert "Initial Email Outreach" in names
        assert "Follow-up Email" in names
        assert "LinkedIn Connection Request" in names
        assert "Thank You After Interview" in names

    def test_create_system_templates_idempotent(self, service: RecruiterOutreachService):
        """Test creating system templates twice doesn't duplicate."""
        service.create_system_templates()
        created = service.create_system_templates()

        assert len(created) == 0  # No new ones created


class TestContactRelationship(TestRecruiterOutreachService):
    """Tests for ContactRelationship operations."""

    def test_create_relationship(self, service: RecruiterOutreachService, test_contact: CompanyContact):
        """Test creating a new contact relationship."""
        payload = ContactRelationshipCreate(
            company_contact_id=test_contact.id,
            relationship_strength=50.0,
            trust_level="medium",
            responsiveness="fast",
            personal_notes="Met at conference",
            tags=["conference", "referred"],
            preferred_channel=OutreachChannel.EMAIL,
        )

        relationship = service.create_relationship(user_id=1, payload=payload)

        assert relationship.user_id == 1
        assert relationship.company_contact_id == test_contact.id
        assert relationship.relationship_strength == 50.0
        assert relationship.trust_level == "medium"
        assert relationship.responsiveness == "fast"
        assert relationship.personal_notes == "Met at conference"
        assert relationship.tags == ["conference", "referred"]
        assert relationship.preferred_channel == OutreachChannel.EMAIL

    def test_create_relationship_updates_existing(self, service: RecruiterOutreachService, test_contact: CompanyContact):
        """Test creating relationship when one exists updates it."""
        payload1 = ContactRelationshipCreate(company_contact_id=test_contact.id, relationship_strength=30.0)
        rel1 = service.create_relationship(user_id=1, payload=payload1)

        payload2 = ContactRelationshipCreate(company_contact_id=test_contact.id, relationship_strength=70.0)
        rel2 = service.create_relationship(user_id=1, payload=payload2)

        assert rel2.id == rel1.id
        assert rel2.relationship_strength == 70.0

    def test_get_relationship(self, service: RecruiterOutreachService, test_contact: CompanyContact):
        """Test getting relationship for a contact."""
        payload = ContactRelationshipCreate(company_contact_id=test_contact.id, relationship_strength=50.0)
        created = service.create_relationship(user_id=1, payload=payload)

        result = service.get_relationship(user_id=1, contact_id=test_contact.id)
        assert result.id == created.id
        assert result.relationship_strength == 50.0

    def test_get_relationship_not_found(self, service: RecruiterOutreachService, test_contact: CompanyContact):
        """Test getting non-existent relationship returns None."""
        result = service.get_relationship(user_id=1, contact_id=test_contact.id)
        assert result is None

    def test_get_or_create_relationship(self, service: RecruiterOutreachService, test_contact: CompanyContact):
        """Test getting or creating a relationship."""
        # Should create new
        rel1 = service.get_or_create_relationship(user_id=1, contact_id=test_contact.id)
        assert rel1 is not None
        assert rel1.company_contact_id == test_contact.id

        # Should return existing
        rel2 = service.get_or_create_relationship(user_id=1, contact_id=test_contact.id)
        assert rel2.id == rel1.id

    def test_update_relationship(self, service: RecruiterOutreachService, test_contact: CompanyContact):
        """Test updating a relationship."""
        payload = ContactRelationshipCreate(company_contact_id=test_contact.id, relationship_strength=30.0)
        service.create_relationship(user_id=1, payload=payload)

        update_payload = ContactRelationshipUpdate(
            relationship_strength=60.0,
            trust_level="high",
            tags=["updated"],
        )
        updated = service.update_relationship(user_id=1, contact_id=test_contact.id, payload=update_payload)

        assert updated.relationship_strength == 60.0
        assert updated.trust_level == "high"
        assert updated.tags == ["updated"]

    def test_list_relationships(self, service: RecruiterOutreachService, test_contact: CompanyContact, db_session):
        """Test listing relationships with filters."""
        contact2 = CompanyContact(
            company_profile_id=test_contact.company_profile_id,
            full_name="John Recruiter",
            professional_email="john@test.com",
            job_title="Recruiter",
            source_url="https://example.com",
            source_type="manual",
        )
        db_session.add(contact2)
        db_session.commit()
        db_session.refresh(contact2)

        service.create_relationship(user_id=1, payload=ContactRelationshipCreate(company_contact_id=test_contact.id, relationship_strength=80.0, tags=["important"]))
        service.create_relationship(user_id=1, payload=ContactRelationshipCreate(company_contact_id=contact2.id, relationship_strength=40.0))

        relationships = service.list_relationships(user_id=1)
        assert len(relationships) == 2

        # Filter by min strength
        strong = service.list_relationships(user_id=1, min_strength=70.0)
        assert len(strong) == 1
        assert strong[0].relationship_strength == 80.0

        # Filter by tags
        tagged = service.list_relationships(user_id=1, tags=["important"])
        assert len(tagged) == 1

    def test_add_relationship_tag(self, service: RecruiterOutreachService, test_contact: CompanyContact):
        """Test adding a tag to a relationship."""
        service.create_relationship(user_id=1, payload=ContactRelationshipCreate(company_contact_id=test_contact.id, tags=["existing"]))

        updated = service.add_relationship_tag(user_id=1, contact_id=test_contact.id, tag="new-tag")

        assert "existing" in updated.tags
        assert "new-tag" in updated.tags

        # Adding duplicate tag doesn't duplicate
        updated2 = service.add_relationship_tag(user_id=1, contact_id=test_contact.id, tag="new-tag")
        assert updated2.tags.count("new-tag") == 1

    def test_remove_relationship_tag(self, service: RecruiterOutreachService, test_contact: CompanyContact):
        """Test removing a tag from a relationship."""
        service.create_relationship(user_id=1, payload=ContactRelationshipCreate(company_contact_id=test_contact.id, tags=["tag1", "tag2"]))

        updated = service.remove_relationship_tag(user_id=1, contact_id=test_contact.id, tag="tag1")

        assert "tag1" not in updated.tags
        assert "tag2" in updated.tags

        # Removing non-existent tag is no-op
        updated2 = service.remove_relationship_tag(user_id=1, contact_id=test_contact.id, tag="tag1")
        assert updated2.tags == ["tag2"]


class TestRelationshipMetrics(TestRecruiterOutreachService):
    """Tests for relationship metrics updates."""

    def test_update_relationship_metrics_on_inbound(self, service: RecruiterOutreachService, test_contact: CompanyContact):
        """Test metrics update on inbound interaction."""
        payload = RecruiterInteractionCreate(
            company_contact_id=test_contact.id,
            channel=OutreachChannel.EMAIL,
            direction=OutreachDirection.INBOUND,
            outreach_type=OutreachType.FOLLOW_UP,
        )
        service.create_interaction(user_id=1, payload=payload)

        relationship = service.get_relationship(user_id=1, contact_id=test_contact.id)
        assert relationship.total_interactions == 1
        assert relationship.inbound_count == 1
        assert relationship.outbound_count == 0
        assert relationship.relationship_strength == 5  # +5 for inbound

    def test_update_relationship_metrics_on_outbound_opened(self, service: RecruiterOutreachService, test_contact: CompanyContact):
        """Test metrics update on outbound opened."""
        payload = RecruiterInteractionCreate(
            company_contact_id=test_contact.id,
            channel=OutreachChannel.EMAIL,
            direction=OutreachDirection.OUTBOUND,
            outreach_type=OutreachType.INITIAL_CONTACT,
        )
        interaction = service.create_interaction(user_id=1, payload=payload)

        # Update to OPENED
        update_payload = RecruiterInteractionUpdate(status=OutreachStatus.OPENED)
        service.update_interaction(user_id=1, interaction_id=interaction.id, payload=update_payload)

        relationship = service.get_relationship(user_id=1, contact_id=test_contact.id)
        assert relationship.relationship_strength == 1  # +1 for opened

    def test_update_relationship_metrics_on_replied(self, service: RecruiterOutreachService, test_contact: CompanyContact):
        """Test metrics update on replied."""
        payload = RecruiterInteractionCreate(
            company_contact_id=test_contact.id,
            channel=OutreachChannel.EMAIL,
            direction=OutreachDirection.OUTBOUND,
            outreach_type=OutreachType.INITIAL_CONTACT,
        )
        interaction = service.create_interaction(user_id=1, payload=payload)

        update_payload = RecruiterInteractionUpdate(status=OutreachStatus.REPLIED)
        service.update_interaction(user_id=1, interaction_id=interaction.id, payload=update_payload)

        relationship = service.get_relationship(user_id=1, contact_id=test_contact.id)
        assert relationship.relationship_strength == 3  # +3 for replied

    def test_update_relationship_metrics_on_bounced(self, service: RecruiterOutreachService, test_contact: CompanyContact):
        """Test metrics update on bounced."""
        payload = RecruiterInteractionCreate(
            company_contact_id=test_contact.id,
            channel=OutreachChannel.EMAIL,
            direction=OutreachDirection.OUTBOUND,
            outreach_type=OutreachType.INITIAL_CONTACT,
        )
        interaction = service.create_interaction(user_id=1, payload=payload)
        service.mark_interaction_sent(user_id=1, interaction_id=interaction.id)

        update_payload = RecruiterInteractionUpdate(status=OutreachStatus.BOUNCED)
        service.update_interaction(user_id=1, interaction_id=interaction.id, payload=update_payload)

        relationship = service.get_relationship(user_id=1, contact_id=test_contact.id)
        assert relationship.relationship_strength == 0  # -10 clamped to 0 (min is 0)

    def test_recalculate_relationship_metrics(self, service: RecruiterOutreachService, test_contact: CompanyContact):
        """Test recalculating relationship metrics from interactions."""
        # Create multiple interactions
        service.create_interaction(user_id=1, payload=RecruiterInteractionCreate(
            company_contact_id=test_contact.id, channel=OutreachChannel.EMAIL,
            direction=OutreachDirection.OUTBOUND, outreach_type=OutreachType.INITIAL_CONTACT,
        ))
        service.create_interaction(user_id=1, payload=RecruiterInteractionCreate(
            company_contact_id=test_contact.id, channel=OutreachChannel.EMAIL,
            direction=OutreachDirection.INBOUND, outreach_type=OutreachType.FOLLOW_UP,
        ))
        service.create_interaction(user_id=1, payload=RecruiterInteractionCreate(
            company_contact_id=test_contact.id, channel=OutreachChannel.EMAIL,
            direction=OutreachDirection.OUTBOUND, outreach_type=OutreachType.FOLLOW_UP,
        ))

        relationship = service.get_relationship(user_id=1, contact_id=test_contact.id)
        assert relationship.total_interactions == 3
        assert relationship.outbound_count == 2
        assert relationship.inbound_count == 1

    def test_responsiveness_calculation(self, service: RecruiterOutreachService, test_contact: CompanyContact):
        """Test responsiveness is calculated based on response time."""
        # Create outbound interaction
        payload = RecruiterInteractionCreate(
            company_contact_id=test_contact.id,
            channel=OutreachChannel.EMAIL,
            direction=OutreachDirection.OUTBOUND,
            outreach_type=OutreachType.INITIAL_CONTACT,
        )
        interaction = service.create_interaction(user_id=1, payload=payload)
        service.mark_interaction_sent(user_id=1, interaction_id=interaction.id)

        # Create inbound reply within 24 hours
        reply_payload = RecruiterInteractionCreate(
            company_contact_id=test_contact.id,
            channel=OutreachChannel.EMAIL,
            direction=OutreachDirection.INBOUND,
            outreach_type=OutreachType.FOLLOW_UP,
            subject="Re: Test",
            body="Reply",
        )
        reply = service.create_interaction(user_id=1, payload=reply_payload)

        # Update the reply with sent_at and replied_at, then trigger metrics update
        now = datetime.now(timezone.utc)
        update_payload = RecruiterInteractionUpdate(
            sent_at=now - timedelta(hours=12),
            replied_at=now,
        )
        service.update_interaction(user_id=1, interaction_id=reply.id, payload=update_payload)

        relationship = service.get_relationship(user_id=1, contact_id=test_contact.id)
        assert relationship.responsiveness == "fast"

    def test_trust_level_from_strength(self, service: RecruiterOutreachService, test_contact: CompanyContact):
        """Test trust level is derived from relationship strength."""
        # High strength
        service.create_relationship(user_id=1, payload=ContactRelationshipCreate(company_contact_id=test_contact.id, relationship_strength=80.0))
        rel = service.get_relationship(user_id=1, contact_id=test_contact.id)
        assert rel.trust_level == "high"

        # Medium strength
        service.update_relationship(user_id=1, contact_id=test_contact.id, payload=ContactRelationshipUpdate(relationship_strength=50.0))
        rel = service.get_relationship(user_id=1, contact_id=test_contact.id)
        assert rel.trust_level == "medium"

        # Low strength
        service.update_relationship(user_id=1, contact_id=test_contact.id, payload=ContactRelationshipUpdate(relationship_strength=20.0))
        rel = service.get_relationship(user_id=1, contact_id=test_contact.id)
        assert rel.trust_level == "low"


class TestAnalytics(TestRecruiterOutreachService):
    """Tests for OutreachAnalytics operations."""

    def test_get_analytics(self, service: RecruiterOutreachService, test_contact: CompanyContact):
        """Test getting analytics for a date range."""
        # Create some interactions
        service.create_interaction(user_id=1, payload=RecruiterInteractionCreate(
            company_contact_id=test_contact.id, channel=OutreachChannel.EMAIL,
            direction=OutreachDirection.OUTBOUND, outreach_type=OutreachType.INITIAL_CONTACT,
        ))

        start = datetime.now(timezone.utc) - timedelta(days=7)
        end = datetime.now(timezone.utc) + timedelta(days=1)

        analytics = service.get_analytics(user_id=1, start_date=start, end_date=end)
        assert isinstance(analytics, list)

    def test_calculate_daily_analytics(self, service: RecruiterOutreachService, test_contact: CompanyContact):
        """Test calculating daily analytics."""
        # Create interactions
        service.create_interaction(user_id=1, payload=RecruiterInteractionCreate(
            company_contact_id=test_contact.id, channel=OutreachChannel.EMAIL,
            direction=OutreachDirection.OUTBOUND, outreach_type=OutreachType.INITIAL_CONTACT,
        ))
        service.create_interaction(user_id=1, payload=RecruiterInteractionCreate(
            company_contact_id=test_contact.id, channel=OutreachChannel.LINKEDIN,
            direction=OutreachDirection.OUTBOUND, outreach_type=OutreachType.NETWORKING,
        ))

        date = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
        analytics = service.calculate_daily_analytics(user_id=1, date=date)

        assert analytics.user_id == 1
        # Compare date parts since SQLite may return naive datetime
        assert analytics.date.date() == date.date()
        assert analytics.email_sent == 1
        assert analytics.linkedin_sent == 1
        assert analytics.initial_sent == 1
        assert analytics.followup_sent == 0

    def test_get_overall_stats(self, service: RecruiterOutreachService, test_contact: CompanyContact):
        """Test getting overall outreach statistics."""
        # Create interactions
        service.create_interaction(user_id=1, payload=RecruiterInteractionCreate(
            company_contact_id=test_contact.id, channel=OutreachChannel.EMAIL,
            direction=OutreachDirection.OUTBOUND, outreach_type=OutreachType.INITIAL_CONTACT,
        ))
        service.create_interaction(user_id=1, payload=RecruiterInteractionCreate(
            company_contact_id=test_contact.id, channel=OutreachChannel.EMAIL,
            direction=OutreachDirection.INBOUND, outreach_type=OutreachType.FOLLOW_UP,
        ))
        service.create_interaction(user_id=1, payload=RecruiterInteractionCreate(
            company_contact_id=test_contact.id, channel=OutreachChannel.LINKEDIN,
            direction=OutreachDirection.OUTBOUND, outreach_type=OutreachType.NETWORKING,
        ))

        stats = service.get_overall_stats(user_id=1)

        assert stats["total_interactions"] == 3
        assert stats["total_outbound"] == 2
        assert stats["total_inbound"] == 1
        assert stats["by_channel"]["email"]["sent"] == 1
        assert stats["by_channel"]["linkedin"]["sent"] == 1
        assert stats["by_type"]["initial_contact"] == 1
        assert stats["by_type"]["follow_up"] == 0  # The inbound is FOLLOW_UP type but direction is INBOUND

    def test_overall_stats_with_replies(self, service: RecruiterOutreachService, test_contact: CompanyContact):
        """Test overall stats include reply/open rates."""
        # Outbound sent
        interaction1 = service.create_interaction(user_id=1, payload=RecruiterInteractionCreate(
            company_contact_id=test_contact.id, channel=OutreachChannel.EMAIL,
            direction=OutreachDirection.OUTBOUND, outreach_type=OutreachType.INITIAL_CONTACT,
        ))
        service.mark_interaction_sent(user_id=1, interaction_id=interaction1.id)
        service.mark_interaction_opened(user_id=1, interaction_id=interaction1.id)

        # Another outbound
        interaction2 = service.create_interaction(user_id=1, payload=RecruiterInteractionCreate(
            company_contact_id=test_contact.id, channel=OutreachChannel.EMAIL,
            direction=OutreachDirection.OUTBOUND, outreach_type=OutreachType.FOLLOW_UP,
        ))
        service.mark_interaction_sent(user_id=1, interaction_id=interaction2.id)
        # Not opened

        stats = service.get_overall_stats(user_id=1)

        assert stats["total_outbound"] == 2
        assert stats["total_opened"] == 1
        assert stats["overall_open_rate"] == 50.0
        assert stats["by_channel"]["email"]["open_rate"] == 50.0


class TestContactOperations(TestRecruiterOutreachService):
    """Tests for CompanyContact operations."""

    def test_get_contact(self, service: RecruiterOutreachService, test_contact: CompanyContact):
        """Test getting a contact by ID."""
        result = service.get_contact(test_contact.id)
        assert result is not None
        assert result.id == test_contact.id
        assert result.full_name == "Jane Recruiter"

    def test_get_contact_not_found(self, service: RecruiterOutreachService):
        """Test getting non-existent contact returns None."""
        result = service.get_contact(999)
        assert result is None

    def test_list_contacts_for_user(self, service: RecruiterOutreachService, test_contact: CompanyContact):
        """Test listing contacts."""
        contacts = service.list_contacts_for_user(user_id=1, company_id=test_contact.company_profile_id)
        assert len(contacts) >= 1
        assert any(c.id == test_contact.id for c in contacts)