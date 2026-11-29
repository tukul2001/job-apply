"""Tests for Email Intelligence service."""
import pytest
from datetime import datetime, timezone, timedelta
from sqlalchemy.orm import Session
from fastapi import HTTPException

import app.services.email_intelligence.service as email_service
from app.models.email_intelligence import (
    EmailAccount,
    EmailMessage,
    EmailSyncLog,
    EmailTemplate,
    CalendarEvent,
    EmailSyncStatus,
    EmailClassification,
    EmailFolder,
)
from app.schemas.email_intelligence import (
    EmailAccountCreate,
    EmailAccountUpdate,
    EmailMessageCreate,
    EmailMessageUpdate,
    EmailClassificationRuleCreate,
    EmailClassificationRuleUpdate,
    EmailSyncLogCreate,
    EmailTemplateCreate,
    EmailTemplateUpdate,
    CalendarEventCreate,
    CalendarEventUpdate,
)
from app.services.email_intelligence.service import (
    create_email_account,
    get_email_account,
    list_email_accounts,
    update_email_account,
    delete_email_account,
    get_account_access_token,
    update_account_tokens,
    update_account_sync_status,
    disconnect_account,
    create_email_message,
    bulk_create_email_messages,
    list_email_messages,
    mark_messages_read,
    mark_messages_starred,
    move_messages_to_folder,
    classify_message,
    auto_classify_message,
    create_classification_rule,
    get_classification_rule,
    list_classification_rules,
    update_classification_rule,
    delete_classification_rule,
    create_sync_log,
    update_sync_log,
    get_sync_log,
    list_sync_logs,
    get_last_sync_log,
    get_sync_cursor,
    create_email_template,
    get_email_template,
    list_email_templates,
    update_email_template,
    delete_email_template,
    increment_template_usage,
    render_template,
    create_calendar_event,
    bulk_create_calendar_events,
    get_calendar_event,
    list_calendar_events,
    update_calendar_event,
    delete_calendar_event,
    get_upcoming_events,
    link_event_to_interaction,
    get_user_email_summary,
)


def _account_payload(email="test@gmail.com", provider="gmail", token="token"):
    return EmailAccountCreate(provider=provider, email_address=email, access_token=token)


class TestEmailAccount:
    """Tests for email account CRUD operations."""

    def test_create_email_account(self, db_session):
        """Test creating a new email account."""
        payload = EmailAccountCreate(
            provider="gmail",
            email_address="test@gmail.com",
            display_name="Test User",
            access_token="encrypted_access_token",
            refresh_token="encrypted_refresh_token",
            token_expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
        )
        account = create_email_account(db_session, user_id=1, payload=payload)

        assert account.user_id == 1
        assert account.provider.value == "gmail"
        assert account.email_address == "test@gmail.com"
        assert account.display_name == "Test User"
        assert account.active is True
        assert account.last_sync_status.value == EmailSyncStatus.PENDING.value

    def test_create_email_account_duplicate_raises(self, db_session):
        """Test that creating duplicate account raises 409."""
        create_email_account(db_session, user_id=1, payload=_account_payload())

        with pytest.raises(HTTPException) as exc:
            create_email_account(
                db_session,
                user_id=1,
                payload=EmailAccountCreate(provider="outlook", email_address="test@gmail.com", access_token="token2"),
            )
        assert exc.value.status_code == 409

    def test_get_email_account(self, db_session):
        """Test retrieving email account by ID."""
        created = create_email_account(db_session, user_id=1, payload=_account_payload())

        result = get_email_account(db_session, user_id=1, account_id=created.id)
        assert result.id == created.id
        assert result.email_address == "test@gmail.com"

    def test_get_email_account_not_found(self, db_session):
        """Test retrieving non-existent account raises 404."""
        with pytest.raises(HTTPException) as exc:
            get_email_account(db_session, user_id=1, account_id=999)
        assert exc.value.status_code == 404

    def test_get_email_account_wrong_user(self, db_session):
        """Test retrieving account with wrong user_id raises 404."""
        created = create_email_account(db_session, user_id=1, payload=_account_payload())

        with pytest.raises(HTTPException):
            get_email_account(db_session, user_id=2, account_id=created.id)

    def test_list_email_accounts(self, db_session):
        """Test listing email accounts."""
        create_email_account(db_session, user_id=1, payload=_account_payload("a@gmail.com"))
        create_email_account(db_session, user_id=1, payload=_account_payload("b@outlook.com", "outlook"))
        create_email_account(db_session, user_id=2, payload=_account_payload("c@gmail.com"))

        accounts = list_email_accounts(db_session, user_id=1)
        assert len(accounts) == 2

        accounts_active = list_email_accounts(db_session, user_id=1, active_only=True)
        assert len(accounts_active) == 2

    def test_update_email_account(self, db_session):
        """Test updating email account."""
        created = create_email_account(db_session, user_id=1, payload=_account_payload())

        updated = update_email_account(db_session, user_id=1, account_id=created.id, payload=EmailAccountUpdate(display_name="New Name"))
        assert updated.display_name == "New Name"

    def test_update_email_account_not_found(self, db_session):
        """Test updating non-existent account raises 404."""
        with pytest.raises(HTTPException):
            update_email_account(db_session, user_id=1, account_id=999, payload=EmailAccountUpdate(display_name="New"))

    def test_delete_email_account(self, db_session):
        """Test hard-deleting an email account."""
        created = create_email_account(db_session, user_id=1, payload=_account_payload())

        delete_email_account(db_session, user_id=1, account_id=created.id)

        with pytest.raises(HTTPException) as exc:
            get_email_account(db_session, user_id=1, account_id=created.id)
        assert exc.value.status_code == 404

    def test_disconnect_account(self, db_session):
        """Test disconnecting an account (soft disable, tokens wiped)."""
        created = create_email_account(db_session, user_id=1, payload=_account_payload())

        disconnected = disconnect_account(db_session, user_id=1, account_id=created.id)
        assert disconnected.active is False
        assert disconnected.sync_enabled is False
        assert disconnected.access_token_encrypted is None
        assert disconnected.refresh_token_encrypted is None


class _FakeFernet:
    """Round-trip fake for Fernet encryption (enc:/dec: prefix)."""

    def encrypt(self, data: bytes) -> bytes:
        return b"enc:" + data

    def decrypt(self, data: bytes) -> bytes:
        assert data.startswith(b"enc:")
        return data[4:]


class TestEmailAccountTokens:
    """Tests for token encryption/decryption."""

    def test_get_account_access_token(self, db_session, monkeypatch):
        """Test decrypting access token (Fernet round trip)."""
        monkeypatch.setattr(email_service, "_fernet", _FakeFernet())
        payload = EmailAccountCreate(
            provider="gmail",
            email_address="test@gmail.com",
            access_token="encrypted_token_123",
            refresh_token="encrypted_refresh_456",
        )
        created = create_email_account(db_session, user_id=1, payload=payload)

        token = get_account_access_token(db_session, user_id=1, account_id=created.id)
        assert token == "encrypted_token_123"

    def test_get_account_access_token_not_found(self, db_session):
        """Test getting token for non-existent account raises 404."""
        with pytest.raises(HTTPException):
            get_account_access_token(db_session, user_id=1, account_id=999)

    def test_update_account_tokens(self, db_session, monkeypatch):
        """Test updating account tokens."""
        # Monkeypatch Fernet for direct encryption verification
        class FakeFernet:
            def encrypt(self, data: bytes) -> bytes:
                return b"enc:" + data
            def decrypt(self, data: bytes) -> bytes:
                assert data.startswith(b"enc:")
                return data[4:]

        import app.services.email_intelligence.service as svc
        monkeypatch.setattr(svc, "_fernet", FakeFernet(), raising=False)

        created = create_email_account(db_session, user_id=1, payload=_account_payload())

        new_expires = datetime.now(timezone.utc) + timedelta(hours=2)
        updated = update_account_tokens(
            db_session, user_id=1, account_id=created.id,
            access_token="new_access_token",
            refresh_token="new_refresh_token",
            expires_at=new_expires,
        )

        # Since _fernet is monkeypatched, encryption happens with our fake
        assert updated.access_token_encrypted is not None
        assert updated.refresh_token_encrypted is not None
        # SQLite doesn't preserve timezone info, so compare naive versions
        # The stored value loses tzinfo in SQLite, but the relative time is preserved
        stored_expires_naive = updated.token_expires_at.replace(tzinfo=None) if updated.token_expires_at.tzinfo else updated.token_expires_at
        expected_expires_naive = new_expires.replace(tzinfo=None)
        assert stored_expires_naive == expected_expires_naive, f"Expected {expected_expires_naive}, got {stored_expires_naive}"
        assert updated.connection_error is None

    def test_update_account_sync_status(self, db_session):
        """Test updating sync status."""
        created = create_email_account(db_session, user_id=1, payload=_account_payload())

        updated = update_account_sync_status(
            db_session, user_id=1, account_id=created.id,
            status=EmailSyncStatus.COMPLETED,
            emails_synced=50,
        )

        assert updated.last_sync_status.value == EmailSyncStatus.COMPLETED.value
        assert updated.last_sync_at is not None
        assert updated.emails_synced_total == 50


class TestEmailMessage:
    """Tests for email message operations."""

    @pytest.fixture
    def account(self, db_session):
        return create_email_account(db_session, user_id=1, payload=_account_payload())

    def _msg(self, account, msg_id="<msg-1>", **kwargs):
        base = dict(
            email_account_id=account.id,
            message_id=msg_id,
            subject="Test",
            from_address="a@example.com",
            received_at=datetime.now(timezone.utc),
        )
        base.update(kwargs)
        return EmailMessageCreate(**base)

    def test_create_email_message(self, db_session, account):
        """Test creating an email message."""
        payload = self._msg(
            account,
            message_id="<msg-123@gmail.com>",
            thread_id="thread-123",
            subject="Test Subject",
            from_address="sender@example.com",
            to_addresses=[{"email": "recipient@example.com", "name": "Recipient"}],
            body_text="Hello world",
            body_html="<p>Hello world</p>",
        )
        message = create_email_message(db_session, payload=payload)

        assert message.email_account_id == account.id
        assert message.message_id == "<msg-123@gmail.com>"
        assert message.subject == "Test Subject"
        assert message.folder.value == EmailFolder.INBOX.value
        assert message.classification.value == EmailClassification.UNKNOWN.value
        assert message.to_addresses == [{"email": "recipient@example.com", "name": "Recipient"}]

    def test_create_email_message_duplicate_returns_existing(self, db_session, account):
        """Test that creating duplicate message_id returns the existing record."""
        msg1 = create_email_message(db_session, self._msg(account, subject="Original Subject"))
        msg2 = create_email_message(db_session, self._msg(account, subject="Updated Subject"))

        # Existing record is returned unchanged
        assert msg2.id == msg1.id
        assert msg2.subject == "Original Subject"

    def test_bulk_create_email_messages(self, db_session, account):
        """Test bulk creating email messages."""
        messages = [
            EmailMessageCreate(
                email_account_id=account.id,
                message_id=f"<msg-{i}@gmail.com>",
                subject=f"Subject {i}",
                from_address=f"sender{i}@example.com",
                received_at=datetime.now(timezone.utc),
            )
            for i in range(5)
        ]

        added, updated = bulk_create_email_messages(db_session, account_id=account.id, messages=messages)
        assert added == 5
        assert updated == 0

        # Verify count is 5
        all_msgs = list_email_messages(db_session, user_id=1, account_id=account.id)
        assert len(all_msgs) == 5

        # Add one duplicate - should update existing
        messages_dup = messages[:3] + [EmailMessageCreate(
            email_account_id=account.id,
            message_id="<msg-0@gmail.com>",
            subject="Updated Subject",
            from_address="sender@example.com",
            received_at=datetime.now(timezone.utc),
        )]
        added, updated = bulk_create_email_messages(db_session, account_id=account.id, messages=messages_dup)
        assert added == 0
        assert updated == 1

        # Verify count is still 5 (no new rows, just update)
        all_msgs = list_email_messages(db_session, user_id=1, account_id=account.id)
        assert len(all_msgs) == 5

    def test_list_email_messages(self, db_session, account):
        """Test listing email messages with filters."""
        create_email_message(db_session, self._msg(account, message_id="<msg-1>", subject="Hello", from_address="a@example.com"))
        create_email_message(db_session, self._msg(account, message_id="<msg-2>", subject="World", from_address="b@example.com"))

        messages = list_email_messages(db_session, user_id=1, account_id=account.id)
        assert len(messages) == 2

        # Filter by classification
        create_email_message(db_session, self._msg(
            account, message_id="<msg-3>", subject="Job",
            from_address="recruiter@company.com",
            classification=EmailClassification.RECRUITER_OUTREACH,
        ))
        recruiter_msgs = list_email_messages(
            db_session, user_id=1, account_id=account.id,
            classification=EmailClassification.RECRUITER_OUTREACH,
        )
        assert len(recruiter_msgs) == 1
        assert recruiter_msgs[0].subject == "Job"

        # Filter by folder
        inbox_msgs = list_email_messages(db_session, user_id=1, account_id=account.id, folder=EmailFolder.INBOX)
        assert len(inbox_msgs) == 3

        # Filter by search
        search_msgs = list_email_messages(db_session, user_id=1, account_id=account.id, search="Hello")
        assert len(search_msgs) == 1
        assert search_msgs[0].subject == "Hello"

    def test_mark_messages_read(self, db_session, account):
        """Test marking messages as read."""
        msg1 = create_email_message(db_session, self._msg(account, message_id="<msg-1>"))
        msg2 = create_email_message(db_session, self._msg(account, message_id="<msg-2>", from_address="c@d.com"))

        count = mark_messages_read(db_session, user_id=1, message_ids=[msg1.id, msg2.id])
        assert count == 2

        result = list_email_messages(db_session, user_id=1, account_id=account.id, is_read=True)
        assert len(result) == 2

    def test_mark_messages_starred(self, db_session, account):
        """Test marking messages as starred/unstarred."""
        msg = create_email_message(db_session, self._msg(account, message_id="<msg-1>"))

        count = mark_messages_starred(db_session, user_id=1, message_ids=[msg.id], starred=True)
        assert count == 1

        count = mark_messages_starred(db_session, user_id=1, message_ids=[msg.id], starred=False)
        assert count == 1

    def test_move_messages_to_folder(self, db_session, account):
        """Test moving messages to a folder."""
        msg1 = create_email_message(db_session, self._msg(account, message_id="<msg-1>"))
        msg2 = create_email_message(db_session, self._msg(account, message_id="<msg-2>", from_address="c@d.com"))

        count = move_messages_to_folder(db_session, user_id=1, message_ids=[msg1.id, msg2.id], folder=EmailFolder.ARCHIVE)
        assert count == 2

        result = list_email_messages(db_session, user_id=1, account_id=account.id, folder=EmailFolder.ARCHIVE)
        assert len(result) == 2


class TestEmailClassification:
    """Tests for email classification."""

    @pytest.fixture
    def account(self, db_session):
        return create_email_account(db_session, user_id=1, payload=_account_payload())

    def test_classify_message(self, db_session, account):
        """Test manual classification of a message."""
        msg = create_email_message(db_session, EmailMessageCreate(
            email_account_id=account.id, message_id="<msg-1>", subject="Test",
            from_address="a@b.com", received_at=datetime.now(timezone.utc),
        ))

        classified = classify_message(
            db_session, user_id=1, message_id=msg.id,
            classification=EmailClassification.RECRUITER_OUTREACH, confidence=0.9,
            model="test-model", extracted_data={"company": "Acme Corp"},
        )

        assert classified.classification.value == EmailClassification.RECRUITER_OUTREACH.value
        assert classified.classification_confidence == 0.9
        assert classified.classification_model == "test-model"
        assert classified.extracted_company == "Acme Corp"

    def test_auto_classify_message_with_rules(self, db_session, account):
        """Test auto-classification using user rules."""
        create_classification_rule(db_session, user_id=1, payload=EmailClassificationRuleCreate(
            name="Job Application Rule",
            from_contains=["recruiter", "hiring"],
            classification=EmailClassification.JOB_APPLICATION_CONFIRMATION,
            priority=10,
        ))

        msg = create_email_message(db_session, EmailMessageCreate(
            email_account_id=account.id, message_id="<msg-1>", subject="Job Application",
            from_address="recruiter@company.com", received_at=datetime.now(timezone.utc),
        ))

        classified = auto_classify_message(db_session, user_id=1, message_id=msg.id)
        assert classified.classification.value == EmailClassification.JOB_APPLICATION_CONFIRMATION.value
        assert classified.classification_model == "rule_based"

    def test_auto_classify_message_keyword_fallback(self, db_session, account):
        """Test auto-classification with keyword fallback."""
        msg = create_email_message(db_session, EmailMessageCreate(
            email_account_id=account.id, message_id="<msg-1>", subject="Interview scheduled for Friday",
            from_address="hr@company.com", received_at=datetime.now(timezone.utc),
        ))

        classified = auto_classify_message(db_session, user_id=1, message_id=msg.id)
        # Keyword "interview scheduled" matches
        assert classified.classification.value == EmailClassification.INTERVIEW_SCHEDULING.value
        assert classified.classification_model == "keyword_heuristic"

    def test_auto_classify_message_unknown(self, db_session, account):
        """Test auto-classification defaults to UNKNOWN."""
        msg = create_email_message(db_session, EmailMessageCreate(
            email_account_id=account.id, message_id="<msg-1>", subject="Good morning",
            from_address="random@example.com", received_at=datetime.now(timezone.utc),
        ))

        classified = auto_classify_message(db_session, user_id=1, message_id=msg.id)
        assert classified.classification.value == EmailClassification.UNKNOWN.value


class TestClassificationRule:
    """Tests for classification rules CRUD."""

    def test_create_classification_rule(self, db_session):
        """Test creating a classification rule."""
        rule = create_classification_rule(db_session, user_id=1, payload=EmailClassificationRuleCreate(
            name="Test Rule",
            subject_contains=["interview"],
            classification=EmailClassification.INTERVIEW_INVITATION,
            priority=5,
        ))

        assert rule.user_id == 1
        assert rule.name == "Test Rule"
        assert rule.subject_contains == ["interview"]
        assert rule.classification.value == EmailClassification.INTERVIEW_INVITATION.value
        assert rule.priority == 5
        assert rule.active is True

    def test_get_classification_rule(self, db_session):
        """Test retrieving a classification rule."""
        created = create_classification_rule(db_session, user_id=1, payload=EmailClassificationRuleCreate(
            name="Test", classification="job_application_confirmation",
        ))

        result = get_classification_rule(db_session, user_id=1, rule_id=created.id)
        assert result.id == created.id

    def test_get_classification_rule_wrong_user(self, db_session):
        """Test retrieving rule with wrong user_id raises 404."""
        created = create_classification_rule(db_session, user_id=1, payload=EmailClassificationRuleCreate(
            name="Test", classification="job_application_confirmation",
        ))

        with pytest.raises(HTTPException):
            get_classification_rule(db_session, user_id=2, rule_id=created.id)

    def test_list_classification_rules(self, db_session):
        """Test listing classification rules."""
        create_classification_rule(db_session, user_id=1, payload=EmailClassificationRuleCreate(name="Rule 1", classification="job_application_confirmation"))
        create_classification_rule(db_session, user_id=1, payload=EmailClassificationRuleCreate(name="Rule 2", classification="interview_invitation"))
        create_classification_rule(db_session, user_id=2, payload=EmailClassificationRuleCreate(name="Rule 3", classification="offer"))

        rules = list_classification_rules(db_session, user_id=1)
        assert len(rules) == 2

        active_rules = list_classification_rules(db_session, user_id=1, active_only=True)
        assert len(active_rules) == 2

    def test_update_classification_rule(self, db_session):
        """Test updating a classification rule."""
        created = create_classification_rule(db_session, user_id=1, payload=EmailClassificationRuleCreate(
            name="Old", classification="job_application_confirmation", priority=1,
        ))

        updated = update_classification_rule(db_session, user_id=1, rule_id=created.id, payload=EmailClassificationRuleUpdate(name="New", priority=10))
        assert updated.name == "New"
        assert updated.priority == 10

    def test_delete_classification_rule(self, db_session):
        """Test deleting a classification rule."""
        created = create_classification_rule(db_session, user_id=1, payload=EmailClassificationRuleCreate(
            name="Test", classification="job_application_confirmation",
        ))

        delete_classification_rule(db_session, user_id=1, rule_id=created.id)
        with pytest.raises(HTTPException):
            get_classification_rule(db_session, user_id=1, rule_id=created.id)


class TestSyncLog:
    """Tests for sync log operations."""

    @pytest.fixture
    def account(self, db_session):
        return create_email_account(db_session, user_id=1, payload=_account_payload())

    def test_create_sync_log(self, db_session, account):
        """Test creating a sync log."""
        payload = EmailSyncLogCreate(
            email_account_id=account.id,
            status=EmailSyncStatus.SYNCING,
            folders_synced=["inbox", "sent"],
        )
        log = create_sync_log(db_session, payload=payload)

        assert log.email_account_id == account.id
        assert log.status.value == EmailSyncStatus.SYNCING.value
        assert log.folders_synced == ["inbox", "sent"]
        assert log.started_at is not None

    def test_update_sync_log(self, db_session, account):
        """Test updating a sync log."""
        log = create_sync_log(db_session, payload=EmailSyncLogCreate(
            email_account_id=account.id, status=EmailSyncStatus.SYNCING,
            started_at=datetime.now(timezone.utc),
        ))

        updated = update_sync_log(
            db_session, log_id=log.id,
            status=EmailSyncStatus.COMPLETED,
            messages_fetched=25, messages_new=20,
            completed=True, cursor="cursor123",
        )
        assert updated.status.value == EmailSyncStatus.COMPLETED.value
        assert updated.messages_fetched == 25
        assert updated.messages_new == 20
        assert updated.sync_cursor == "cursor123"
        assert updated.completed_at is not None
        assert updated.duration_ms is not None

    def test_get_sync_log(self, db_session, account):
        """Test retrieving a sync log."""
        log = create_sync_log(db_session, payload=EmailSyncLogCreate(email_account_id=account.id, status=EmailSyncStatus.SYNCING))

        result = get_sync_log(db_session, log_id=log.id)
        assert result.id == log.id

    def test_get_sync_log_not_found(self, db_session):
        """Test retrieving non-existent sync log raises 404."""
        with pytest.raises(HTTPException):
            get_sync_log(db_session, log_id=999)

    def test_list_sync_logs(self, db_session, account):
        """Test listing sync logs."""
        create_sync_log(db_session, payload=EmailSyncLogCreate(email_account_id=account.id, status=EmailSyncStatus.COMPLETED))
        create_sync_log(db_session, payload=EmailSyncLogCreate(email_account_id=account.id, status=EmailSyncStatus.FAILED))

        logs = list_sync_logs(db_session, account_id=account.id, limit=10)
        assert len(logs) == 2

    def test_get_last_sync_log(self, db_session, account):
        """Test getting the last sync log."""
        create_sync_log(db_session, payload=EmailSyncLogCreate(email_account_id=account.id, status=EmailSyncStatus.COMPLETED))
        create_sync_log(db_session, payload=EmailSyncLogCreate(email_account_id=account.id, status=EmailSyncStatus.FAILED))

        last = get_last_sync_log(db_session, account_id=account.id)
        assert last is not None
        assert last.email_account_id == account.id

    def test_get_sync_cursor(self, db_session, account):
        """Test getting sync cursor from last sync."""
        create_sync_log(db_session, payload=EmailSyncLogCreate(
            email_account_id=account.id, status=EmailSyncStatus.COMPLETED, sync_cursor="cursor123",
        ))

        cursor = get_sync_cursor(db_session, account_id=account.id)
        assert cursor == "cursor123"


class TestEmailTemplate:
    """Tests for email template operations."""

    def _template_payload(self, **kwargs):
        base = dict(name="Test", body_template="Test body")
        base.update(kwargs)
        return EmailTemplateCreate(**base)

    def test_create_email_template(self, db_session):
        """Test creating an email template."""
        template = create_email_template(db_session, user_id=1, payload=EmailTemplateCreate(
            name="Job Application",
            subject_template="Application for {{job_title}}",
            body_template="Hi {{recruiter_name}},\n\nI'm applying for {{job_title}}.",
            placeholders={"job_title": {"label": "Job Title", "required": True}},
        ))

        assert template.user_id == 1
        assert template.name == "Job Application"
        assert template.subject_template == "Application for {{job_title}}"
        assert template.body_template.startswith("Hi {{recruiter_name}}")
        assert template.placeholders == {"job_title": {"label": "Job Title", "required": True}}
        assert template.usage_count == 0
        assert template.is_default is False

    def test_list_email_templates(self, db_session):
        """Test listing email templates."""
        create_email_template(db_session, user_id=1, payload=self._template_payload(name="Template 1", body_template="B1"))
        create_email_template(db_session, user_id=1, payload=self._template_payload(name="Template 2", body_template="B2", is_default=True))
        create_email_template(db_session, user_id=2, payload=self._template_payload(name="Template 3", body_template="B3"))

        templates = list_email_templates(db_session, user_id=1)
        assert len(templates) == 2

        defaults = list_email_templates(db_session, user_id=1, is_default=True)
        assert len(defaults) == 1
        assert defaults[0].name == "Template 2"

    def test_update_email_template(self, db_session):
        """Test updating an email template."""
        created = create_email_template(db_session, user_id=1, payload=self._template_payload(name="Old", body_template="Old"))

        updated = update_email_template(db_session, user_id=1, template_id=created.id, payload=EmailTemplateUpdate(name="New", subject_template="New subject"))
        assert updated.name == "New"
        assert updated.subject_template == "New subject"

    def test_delete_email_template(self, db_session):
        """Test deleting an email template."""
        created = create_email_template(db_session, user_id=1, payload=self._template_payload())

        delete_email_template(db_session, user_id=1, template_id=created.id)
        with pytest.raises(HTTPException):
            get_email_template(db_session, user_id=1, template_id=created.id)

    def test_increment_template_usage(self, db_session):
        """Test incrementing template usage count."""
        created = create_email_template(db_session, user_id=1, payload=self._template_payload())

        updated = increment_template_usage(db_session, user_id=1, template_id=created.id)
        assert updated.usage_count == 1

        result = get_email_template(db_session, user_id=1, template_id=created.id)
        assert result.usage_count == 1

    def test_render_template(self, db_session):
        """Test rendering a template with context variables."""
        created = create_email_template(db_session, user_id=1, payload=EmailTemplateCreate(
            name="Test",
            subject_template="Hello {{name}}",
            body_template="Hi {{name}}, welcome to {{company}}!",
            placeholders={"name": {"label": "Name", "required": True}, "company": {"label": "Company"}},
        ))

        subject, body = render_template(created, {"name": "John", "company": "Acme"})
        assert subject == "Hello John"
        assert body == "Hi John, welcome to Acme!"


class TestCalendarEvent:
    """Tests for calendar event operations."""

    @pytest.fixture
    def account(self, db_session):
        return create_email_account(db_session, user_id=1, payload=_account_payload())

    def _event(self, account, event_id="evt-123", summary="Test", **kwargs):
        start = datetime.now(timezone.utc) + timedelta(hours=1)
        base = dict(
            email_account_id=account.id,
            event_id=event_id,
            summary=summary,
            start_time=start,
            end_time=start + timedelta(hours=1),
        )
        base.update(kwargs)
        return CalendarEventCreate(**base)

    def test_create_calendar_event(self, db_session, account):
        """Test creating a calendar event."""
        event = create_calendar_event(db_session, payload=self._event(
            account,
            summary="Interview",
            description="Technical interview",
            location="Video call",
            attendees=[{"email": "interviewer@company.com", "name": "Interviewer"}],
        ))

        assert event.email_account_id == account.id
        assert event.event_id == "evt-123"
        assert event.summary == "Interview"
        assert event.status == "confirmed"

    def test_bulk_create_calendar_events(self, db_session, account):
        """Test bulk creating calendar events."""
        start = datetime.now(timezone.utc) + timedelta(hours=1)
        events = [
            CalendarEventCreate(
                email_account_id=account.id,
                event_id=f"evt-{i}",
                summary=f"Event {i}",
                start_time=start + timedelta(hours=i),
                end_time=start + timedelta(hours=i + 1),
            )
            for i in range(3)
        ]

        added, updated = bulk_create_calendar_events(db_session, account_id=account.id, events=events)
        assert added == 3
        assert updated == 0

        # One duplicate now updates
        dup = [CalendarEventCreate(
            email_account_id=account.id, event_id="evt-0", summary="Event 0 updated",
            start_time=start, end_time=start + timedelta(hours=1),
        )]
        added, updated = bulk_create_calendar_events(db_session, account_id=account.id, events=dup)
        assert added == 0
        assert updated == 1

    def test_get_calendar_event(self, db_session, account):
        """Test retrieving a calendar event."""
        created = create_calendar_event(db_session, payload=self._event(account, summary="Test"))

        result = get_calendar_event(db_session, user_id=1, event_id=created.id)
        assert result.id == created.id

    def test_get_calendar_event_not_found(self, db_session):
        """Test retrieving non-existent event raises 404."""
        with pytest.raises(HTTPException):
            get_calendar_event(db_session, user_id=1, event_id=999)

    def test_list_calendar_events(self, db_session, account):
        """Test listing calendar events."""
        start = datetime.now(timezone.utc) + timedelta(hours=1)
        create_calendar_event(db_session, payload=self._event(account, event_id="evt-1", summary="Event 1"))
        create_calendar_event(db_session, payload=self._event(account, event_id="evt-2", summary="Event 2", start_time=start + timedelta(days=1), end_time=start + timedelta(days=1, hours=1)))

        events = list_calendar_events(db_session, user_id=1, account_id=account.id)
        assert len(events) == 2

    def test_update_calendar_event(self, db_session, account):
        """Test updating a calendar event."""
        created = create_calendar_event(db_session, payload=self._event(account, summary="Old"))

        updated = update_calendar_event(db_session, user_id=1, event_id=created.id, payload=CalendarEventUpdate(summary="New Summary", status="cancelled"))
        assert updated.summary == "New Summary"
        assert updated.status == "cancelled"

    def test_delete_calendar_event(self, db_session, account):
        """Test deleting a calendar event."""
        created = create_calendar_event(db_session, payload=self._event(account))

        delete_calendar_event(db_session, user_id=1, event_id=created.id)
        with pytest.raises(HTTPException):
            get_calendar_event(db_session, user_id=1, event_id=created.id)

    def test_get_upcoming_events(self, db_session, account):
        """Test getting upcoming events."""
        now = datetime.now(timezone.utc)

        # Past event
        create_calendar_event(db_session, payload=CalendarEventCreate(
            email_account_id=account.id, event_id="evt-1", summary="Past",
            start_time=now - timedelta(days=1), end_time=now - timedelta(hours=23),
        ))
        # Future event
        create_calendar_event(db_session, payload=CalendarEventCreate(
            email_account_id=account.id, event_id="evt-2", summary="Future",
            start_time=now + timedelta(days=1), end_time=now + timedelta(days=1, hours=1),
        ))

        upcoming = get_upcoming_events(db_session, user_id=1, days=7, account_id=account.id)
        assert len(upcoming) == 1
        assert upcoming[0].summary == "Future"

    def test_link_event_to_interaction(self, db_session, account):
        """Test linking calendar event to interaction."""
        event = create_calendar_event(db_session, payload=self._event(account, summary="Interview"))

        linked = link_event_to_interaction(db_session, user_id=1, event_id=event.id, interaction_id=42)
        assert linked.linked_interaction_id == 42


class TestUserEmailSummary:
    """Tests for user email summary."""

    def test_get_user_email_summary(self, db_session):
        """Test getting user email summary stats."""
        account = create_email_account(db_session, user_id=1, payload=_account_payload())

        create_email_message(db_session, EmailMessageCreate(
            email_account_id=account.id, message_id="<msg-1>", subject="Job",
            from_address="a@b.com", received_at=datetime.now(timezone.utc),
            classification=EmailClassification.RECRUITER_OUTREACH, is_read=True,
        ))
        create_email_message(db_session, EmailMessageCreate(
            email_account_id=account.id, message_id="<msg-2>", subject="Interview",
            from_address="c@d.com", received_at=datetime.now(timezone.utc),
            classification=EmailClassification.INTERVIEW_INVITATION, is_read=True,
        ))
        create_email_message(db_session, EmailMessageCreate(
            email_account_id=account.id, message_id="<msg-3>", subject="Spam",
            from_address="e@f.com", received_at=datetime.now(timezone.utc),
            classification=EmailClassification.SPAM, is_read=True,
        ))
        create_email_message(db_session, EmailMessageCreate(
            email_account_id=account.id, message_id="<msg-4>", subject="Unread",
            from_address="g@h.com", received_at=datetime.now(timezone.utc), is_read=False,
        ))

        summary = get_user_email_summary(db_session, user_id=1)

        assert summary["accounts"] == 1
        assert summary["total_messages"] == 4
        assert summary["total_unread"] == 1
        assert summary["total_synced"] == 0
        assert "gmail" in summary["by_provider"]
        assert len(summary["accounts_detail"]) == 1
