"""Email Intelligence service: CRUD and business logic for email integration.

Handles Gmail/Outlook account connections, message sync, classification,
threading, templates, and calendar event integration.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from fastapi import HTTPException, status
from sqlalchemy import desc, func
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import Base
from app.models.email_intelligence import (
    CalendarEvent,
    EmailAccount,
    EmailClassification,
    EmailClassificationRule,
    EmailFolder,
    EmailMessage,
    EmailProvider,
    EmailSyncLog,
    EmailSyncStatus,
    EmailTemplate,
)
from app.schemas.email_intelligence import (
    CalendarEventCreate,
    CalendarEventUpdate,
    EmailAccountCreate,
    EmailAccountUpdate,
    EmailClassificationRuleCreate,
    EmailClassificationRuleUpdate,
    EmailMessageCreate,
    EmailMessageUpdate,
    EmailSyncLogCreate,
    EmailTemplateCreate,
    EmailTemplateUpdate,
)

# Encryption for OAuth tokens
try:
    from cryptography.fernet import Fernet

    _fernet = Fernet(settings.SECRET_KEY.encode()[:32].ljust(32, b"0"))
except Exception:
    _fernet = None


def _encrypt_token(token: str | None) -> bytes | None:
    """Encrypt a token for storage."""
    if token is None or _fernet is None:
        return None
    return _fernet.encrypt(token.encode())


def _decrypt_token(encrypted: bytes | None) -> str | None:
    """Decrypt a token from storage."""
    if encrypted is None or _fernet is None:
        return None
    try:
        return _fernet.decrypt(encrypted).decode()
    except Exception:
        return None


# ========================================================================
# Email Account Operations
# ========================================================================

def create_email_account(db: Session, user_id: int, payload: EmailAccountCreate) -> EmailAccount:
    """Create a new connected email account."""
    # Check for existing account
    existing = db.query(EmailAccount).filter(
        EmailAccount.user_id == user_id,
        EmailAccount.email_address == payload.email_address,
    ).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email account already connected",
        )

    account = EmailAccount(
        user_id=user_id,
        provider=payload.provider,
        email_address=payload.email_address,
        display_name=payload.display_name,
        access_token_encrypted=_encrypt_token(payload.access_token),
        refresh_token_encrypted=_encrypt_token(payload.refresh_token),
        token_expires_at=payload.token_expires_at,
        scopes=payload.scopes,
        sync_enabled=payload.sync_enabled,
        sync_folders=payload.sync_folders,
        sync_frequency_minutes=payload.sync_frequency_minutes,
        auto_classify=payload.auto_classify,
        auto_extract_job_info=payload.auto_extract_job_info,
        auto_create_interactions=payload.auto_create_interactions,
    )
    db.add(account)
    db.commit()
    db.refresh(account)
    return account


def get_email_account(db: Session, user_id: int, account_id: int) -> EmailAccount:
    """Get an email account by ID, ensuring ownership."""
    account = db.query(EmailAccount).filter(
        EmailAccount.id == account_id,
        EmailAccount.user_id == user_id,
    ).first()
    if not account:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Email account not found",
        )
    return account


def list_email_accounts(
    db: Session,
    user_id: int,
    active_only: bool = True,
    limit: int = 50,
    offset: int = 0,
) -> list[EmailAccount]:
    """List user's email accounts."""
    q = db.query(EmailAccount).filter(EmailAccount.user_id == user_id)
    if active_only:
        q = q.filter(EmailAccount.active == True)
    return q.order_by(EmailAccount.created_at.desc()).offset(offset).limit(limit).all()


def update_email_account(
    db: Session,
    user_id: int,
    account_id: int,
    payload: EmailAccountUpdate,
) -> EmailAccount:
    """Update an email account."""
    account = get_email_account(db, user_id, account_id)

    update_data = payload.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        if hasattr(account, key):
            setattr(account, key, value)

    db.add(account)
    db.commit()
    db.refresh(account)
    return account


def delete_email_account(db: Session, user_id: int, account_id: int) -> None:
    """Delete an email account and all associated data."""
    account = get_email_account(db, user_id, account_id)
    db.delete(account)
    db.commit()


def get_account_access_token(db: Session, user_id: int, account_id: int) -> str | None:
    """Get decrypted access token for an account."""
    account = get_email_account(db, user_id, account_id)
    return _decrypt_token(account.access_token_encrypted)


def get_account_refresh_token(db: Session, user_id: int, account_id: int) -> str | None:
    """Get decrypted refresh token for an account."""
    account = get_email_account(db, user_id, account_id)
    return _decrypt_token(account.refresh_token_encrypted)


def update_account_tokens(
    db: Session,
    user_id: int,
    account_id: int,
    access_token: str | None = None,
    refresh_token: str | None = None,
    expires_at: datetime | None = None,
) -> EmailAccount:
    """Update OAuth tokens for an account."""
    account = get_email_account(db, user_id, account_id)

    if access_token is not None:
        account.access_token_encrypted = _encrypt_token(access_token)
    if refresh_token is not None:
        account.refresh_token_encrypted = _encrypt_token(refresh_token)
    if expires_at is not None:
        # Ensure timezone-aware datetime is stored properly
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)
        account.token_expires_at = expires_at

    account.connection_error = None
    db.add(account)
    db.commit()
    db.refresh(account)
    return account


def update_account_sync_status(
    db: Session,
    user_id: int,
    account_id: int,
    status: EmailSyncStatus,
    error: str | None = None,
    emails_synced: int = 0,
    cursor: str | None = None,
) -> EmailAccount:
    """Update account sync status and statistics."""
    account = get_email_account(db, user_id, account_id)

    account.last_sync_at = datetime.now(timezone.utc)
    account.last_sync_status = status
    account.last_sync_error = error
    if emails_synced > 0:
        account.emails_synced_total += emails_synced

    db.add(account)
    db.commit()
    db.refresh(account)
    return account


def disconnect_account(db: Session, user_id: int, account_id: int) -> EmailAccount:
    """Disconnect an email account (soft delete - preserves history)."""
    account = get_email_account(db, user_id, account_id)
    account.active = False
    account.sync_enabled = False
    account.access_token_encrypted = None
    account.refresh_token_encrypted = None
    db.add(account)
    db.commit()
    db.refresh(account)
    return account


# ========================================================================
# Email Message Operations
# ========================================================================

def create_email_message(db: Session, payload: EmailMessageCreate) -> EmailMessage:
    """Create a new email message."""
    # Check for duplicate
    existing = db.query(EmailMessage).filter(
        EmailMessage.email_account_id == payload.email_account_id,
        EmailMessage.message_id == payload.message_id,
    ).first()
    if existing:
        return existing

    message = EmailMessage(**payload.model_dump())
    db.add(message)
    db.commit()
    db.refresh(message)
    return message


def bulk_create_email_messages(
    db: Session,
    account_id: int,
    messages: list[EmailMessageCreate],
) -> tuple[int, int]:
    """Bulk create email messages. Returns (added, updated).

    Deduplicates within batch (keeping last occurrence) and only counts
    as "updated" when data actually differs from existing record.
    """
    added = 0
    updated = 0

    # Keep the last occurrence of each message_id in the batch
    msg_map = {}
    for msg_data in messages:
        msg_map[msg_data.message_id] = msg_data

    for msg_data in msg_map.values():
        existing = db.query(EmailMessage).filter(
            EmailMessage.email_account_id == account_id,
            EmailMessage.message_id == msg_data.message_id,
        ).first()

        msg_dict = msg_data.model_dump()

        if existing:
            has_changes = False
            for key, value in msg_dict.items():
                if value is not None:
                    existing_val = getattr(existing, key, None)
                    # Normalize datetimes for comparison (SQLite stores naive, input is aware)
                    if isinstance(value, datetime) and isinstance(existing_val, datetime):
                        # Convert both to naive UTC for comparison
                        value_cmp = value.replace(tzinfo=None) if value.tzinfo else value
                        existing_cmp = existing_val.replace(tzinfo=None) if existing_val.tzinfo else existing_val
                        if value_cmp.replace(microsecond=0) != existing_cmp.replace(microsecond=0):
                            setattr(existing, key, value)
                            has_changes = True
                    elif existing_val != value:
                        setattr(existing, key, value)
                        has_changes = True
            if has_changes:
                updated += 1
        else:
            message = EmailMessage(**msg_dict)
            db.add(message)
            added += 1

    db.commit()
    return added, updated


def get_email_message(db: Session, user_id: int, message_id: int) -> EmailMessage:
    """Get an email message by ID, ensuring ownership via account."""
    message = db.query(EmailMessage).join(EmailAccount).filter(
        EmailMessage.id == message_id,
        EmailAccount.user_id == user_id,
    ).first()
    if not message:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Email message not found",
        )
    return message


def list_email_messages(
    db: Session,
    user_id: int,
    account_id: int | None = None,
    folder: EmailFolder | None = None,
    classification: EmailClassification | None = None,
    is_read: bool | None = None,
    search: str | None = None,
    from_address: str | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[EmailMessage]:
    """List email messages with filters."""
    q = db.query(EmailMessage).join(EmailAccount).filter(EmailAccount.user_id == user_id)

    if account_id:
        q = q.filter(EmailMessage.email_account_id == account_id)
    if folder:
        q = q.filter(EmailMessage.folder == folder)
    if classification:
        q = q.filter(EmailMessage.classification == classification)
    if is_read is not None:
        q = q.filter(EmailMessage.is_read == is_read)
    if search:
        needle = f"%{search}%"
        q = q.filter(
            (EmailMessage.subject.ilike(needle))
            | (EmailMessage.body_text.ilike(needle))
            | (EmailMessage.from_name.ilike(needle))
        )
    if from_address:
        q = q.filter(EmailMessage.from_address.ilike(f"%{from_address}%"))
    if date_from:
        q = q.filter(EmailMessage.received_at >= date_from)
    if date_to:
        q = q.filter(EmailMessage.received_at <= date_to)

    return q.order_by(desc(EmailMessage.received_at)).offset(offset).limit(limit).all()


def count_email_messages(
    db: Session,
    user_id: int,
    account_id: int | None = None,
    folder: EmailFolder | None = None,
    classification: EmailClassification | None = None,
    is_read: bool | None = None,
) -> int:
    """Count email messages with filters."""
    q = db.query(EmailMessage).join(EmailAccount).filter(EmailAccount.user_id == user_id)

    if account_id:
        q = q.filter(EmailMessage.email_account_id == account_id)
    if folder:
        q = q.filter(EmailMessage.folder == folder)
    if classification:
        q = q.filter(EmailMessage.classification == classification)
    if is_read is not None:
        q = q.filter(EmailMessage.is_read == is_read)

    return q.count()


def update_email_message(
    db: Session,
    user_id: int,
    message_id: int,
    payload: EmailMessageUpdate,
) -> EmailMessage:
    """Update an email message."""
    message = get_email_message(db, user_id, message_id)

    update_data = payload.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        if hasattr(message, key):
            setattr(message, key, value)

    # If classification was set, mark as processed
    if payload.classification is not None:
        message.classified_at = datetime.now(timezone.utc)
        message.processed = True
        message.processed_at = datetime.now(timezone.utc)

    db.add(message)
    db.commit()
    db.refresh(message)
    return message


def mark_messages_read(db: Session, user_id: int, message_ids: list[int]) -> int:
    """Mark multiple messages as read."""
    # Use subquery to avoid join() + update() compatibility issue
    account_ids = db.query(EmailAccount.id).filter(EmailAccount.user_id == user_id).subquery()
    count = db.query(EmailMessage).filter(
        EmailMessage.id.in_(message_ids),
        EmailMessage.email_account_id.in_(account_ids),
    ).update({EmailMessage.is_read: True}, synchronize_session=False)
    db.commit()
    return count


def mark_messages_starred(db: Session, user_id: int, message_ids: list[int], starred: bool = True) -> int:
    """Mark multiple messages as starred/unstarred."""
    # Use subquery to avoid join() + update() compatibility issue
    account_ids = db.query(EmailAccount.id).filter(EmailAccount.user_id == user_id).subquery()
    count = db.query(EmailMessage).filter(
        EmailMessage.id.in_(message_ids),
        EmailMessage.email_account_id.in_(account_ids),
    ).update({EmailMessage.is_starred: starred}, synchronize_session=False)
    db.commit()
    return count


def move_messages_to_folder(
    db: Session,
    user_id: int,
    message_ids: list[int],
    folder: EmailFolder,
) -> int:
    """Move multiple messages to a folder."""
    # Use subquery to avoid join() + update() compatibility issue
    account_ids = db.query(EmailAccount.id).filter(EmailAccount.user_id == user_id).subquery()
    count = db.query(EmailMessage).filter(
        EmailMessage.id.in_(message_ids),
        EmailMessage.email_account_id.in_(account_ids),
    ).update({EmailMessage.folder: folder}, synchronize_session=False)
    db.commit()
    return count


def delete_email_message(db: Session, user_id: int, message_id: int) -> None:
    """Delete an email message."""
    message = get_email_message(db, user_id, message_id)
    db.delete(message)
    db.commit()


def get_thread_messages(
    db: Session,
    user_id: int,
    thread_id: str,
    account_id: int | None = None,
) -> list[EmailMessage]:
    """Get all messages in a thread."""
    q = db.query(EmailMessage).join(EmailAccount).filter(
        EmailAccount.user_id == user_id,
        EmailMessage.thread_id == thread_id,
    )
    if account_id:
        q = q.filter(EmailMessage.email_account_id == account_id)
    return q.order_by(EmailMessage.received_at).all()


def get_message_stats(db: Session, user_id: int, account_id: int | None = None) -> dict[str, int]:
    """Get message statistics for a user or account."""
    q = db.query(EmailMessage).join(EmailAccount).filter(EmailAccount.user_id == user_id)
    if account_id:
        q = q.filter(EmailMessage.email_account_id == account_id)

    total = q.count()
    unread = q.filter(EmailMessage.is_read == False).count()
    starred = q.filter(EmailMessage.is_starred == True).count()

    # By classification
    by_classification = {}
    for cls in EmailClassification:
        count = q.filter(EmailMessage.classification == cls).count()
        if count > 0:
            by_classification[cls.value] = count

    # By folder
    by_folder = {}
    for folder in EmailFolder:
        count = q.filter(EmailMessage.folder == folder).count()
        if count > 0:
            by_folder[folder.value] = count

    return {
        "total": total,
        "unread": unread,
        "starred": starred,
        "by_classification": by_classification,
        "by_folder": by_folder,
    }


# ========================================================================
# Email Classification Operations
# ========================================================================

def classify_message(
    db: Session,
    user_id: int,
    message_id: int,
    classification: EmailClassification,
    confidence: float,
    model: str | None = None,
    extracted_data: dict | None = None,
) -> EmailMessage:
    """Classify an email message with AI results."""
    message = get_email_message(db, user_id, message_id)

    message.classification = classification
    message.classification_confidence = confidence
    message.classification_model = model
    message.classified_at = datetime.now(timezone.utc)
    message.processed = True
    message.processed_at = datetime.now(timezone.utc)

    if extracted_data:
        message.extracted_company = extracted_data.get("company")
        message.extracted_job_title = extracted_data.get("job_title")
        message.extracted_job_id = extracted_data.get("job_id")
        message.extracted_interview_info = extracted_data.get("interview_info")
        message.extracted_application_info = extracted_data.get("application_info")
        message.extracted_contact_info = extracted_data.get("contact_info")

    db.add(message)
    db.commit()
    db.refresh(message)
    return message


def auto_classify_message(db: Session, user_id: int, message_id: int) -> EmailMessage:
    """Auto-classify a message using rules and heuristics."""
    message = get_email_message(db, user_id, message_id)

    # Check user-defined rules first
    rules = db.query(EmailClassificationRule).filter(
        EmailClassificationRule.user_id == user_id,
        EmailClassificationRule.active == True,
    ).order_by(desc(EmailClassificationRule.priority)).all()

    for rule in rules:
        if _message_matches_rule(message, rule):
            return classify_message(
                db,
                user_id,
                message_id,
                rule.classification,
                0.95,
                "rule_based",
                _apply_rule_actions(message, rule),
            )

    # Fallback: keyword-based classification
    classification, confidence = _keyword_classify(message)
    if classification != EmailClassification.UNKNOWN:
        return classify_message(
            db,
            user_id,
            message_id,
            classification,
            confidence,
            "keyword_heuristic",
        )

    # Default
    return classify_message(
        db,
        user_id,
        message_id,
        EmailClassification.UNKNOWN,
        0.0,
        "none",
    )


def _message_matches_rule(message: EmailMessage, rule: EmailClassificationRule) -> bool:
    """Check if a message matches a classification rule."""
    # From contains
    if rule.from_contains:
        from_text = f"{message.from_name or ''} {message.from_address}".lower()
        if not any(s.lower() in from_text for s in rule.from_contains):
            return False

    # From domain
    if rule.from_domain:
        domain = message.from_address.split("@")[-1].lower()
        if domain not in [d.lower() for d in rule.from_domain]:
            return False

    # Subject contains
    if rule.subject_contains:
        subject = (message.subject or "").lower()
        if not any(s.lower() in subject for s in rule.subject_contains):
            return False

    # Body contains
    if rule.body_contains:
        body = (message.body_text or "").lower()
        if not any(s.lower() in body for s in rule.body_contains):
            return False

    # Has attachments
    if rule.has_attachments is not None:
        if message.has_attachments != rule.has_attachments:
            return False

    return True


def _apply_rule_actions(message: EmailMessage, rule: EmailClassificationRule) -> dict:
    """Apply rule actions and return extracted data."""
    actions = {}
    if rule.apply_label:
        actions["label"] = rule.apply_label
    if rule.mark_read:
        actions["mark_read"] = True
    if rule.mark_important:
        actions["mark_important"] = True
    return actions


def _keyword_classify(message: EmailMessage) -> tuple[EmailClassification, float]:
    """Simple keyword-based classification."""
    text = " ".join(filter(None, [
        message.subject or "",
        message.body_text or "",
        message.from_address or "",
    ])).lower()

    # Job application confirmations
    if any(kw in text for kw in ["application received", "application confirmed", "thank you for applying", "we received your application"]):
        return EmailClassification.JOB_APPLICATION_CONFIRMATION, 0.85

    # Interview invitations
    if any(kw in text for kw in ["interview invitation", "invite you to interview", "schedule an interview", "would like to interview"]):
        return EmailClassification.INTERVIEW_INVITATION, 0.9

    # Interview scheduling
    if any(kw in text for kw in ["interview scheduled", "interview confirmed", "interview details", "calendar invite"]):
        return EmailClassification.INTERVIEW_SCHEDULING, 0.85

    # Interview reminders
    if any(kw in text for kw in ["interview reminder", "reminder: interview", "upcoming interview"]):
        return EmailClassification.INTERVIEW_REMINDER, 0.8

    # Interview cancellations
    if any(kw in text for kw in ["interview cancelled", "interview canceled", "cancelled interview"]):
        return EmailClassification.INTERVIEW_CANCELLATION, 0.9

    # Rejections
    if any(kw in text for kw in ["unfortunately", "not moving forward", "not a fit", "decided to go with", "regret to inform"]):
        return EmailClassification.REJECTION, 0.8

    # Offers
    if any(kw in text for kw in ["job offer", "offer letter", "pleased to offer", "employment offer"]):
        return EmailClassification.OFFER, 0.9

    # Recruiter outreach
    if any(kw in text for kw in ["recruiter", "talent acquisition", "hiring manager", "reached out", "opportunity at"]):
        return EmailClassification.RECRUITER_OUTREACH, 0.75

    # Referrals
    if any(kw in text for kw in ["referral", "referred you", "recommended you"]):
        return EmailClassification.REFERRAL, 0.8

    # Job alerts
    if any(kw in text for kw in ["job alert", "new jobs", "matching jobs", "recommended jobs"]):
        return EmailClassification.JOB_ALERT, 0.75

    # Newsletters
    if any(kw in text for kw in ["newsletter", "weekly digest", "monthly update", "unsubscribe"]):
        return EmailClassification.NEWSLETTER, 0.7

    return EmailClassification.UNKNOWN, 0.0


def bulk_classify_messages(
    db: Session,
    user_id: int,
    message_ids: list[int],
) -> dict[str, int]:
    """Classify multiple messages."""
    results = {"classified": 0, "skipped": 0, "errors": 0}

    for msg_id in message_ids:
        try:
            message = get_email_message(db, user_id, msg_id)
            if message.classification == EmailClassification.UNKNOWN:
                auto_classify_message(db, user_id, msg_id)
                results["classified"] += 1
            else:
                results["skipped"] += 1
        except Exception:
            results["errors"] += 1

    return results


# ========================================================================
# Classification Rules Operations
# ========================================================================

def create_classification_rule(db: Session, user_id: int, payload: EmailClassificationRuleCreate) -> EmailClassificationRule:
    """Create a new classification rule."""
    rule = EmailClassificationRule(
        user_id=user_id,
        **payload.model_dump(),
    )
    db.add(rule)
    db.commit()
    db.refresh(rule)
    return rule


def get_classification_rule(db: Session, user_id: int, rule_id: int) -> EmailClassificationRule:
    """Get a classification rule by ID."""
    rule = db.query(EmailClassificationRule).filter(
        EmailClassificationRule.id == rule_id,
        EmailClassificationRule.user_id == user_id,
    ).first()
    if not rule:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Classification rule not found",
        )
    return rule


def list_classification_rules(
    db: Session,
    user_id: int,
    active_only: bool = True,
) -> list[EmailClassificationRule]:
    """List user's classification rules."""
    q = db.query(EmailClassificationRule).filter(EmailClassificationRule.user_id == user_id)
    if active_only:
        q = q.filter(EmailClassificationRule.active == True)
    return q.order_by(desc(EmailClassificationRule.priority), EmailClassificationRule.created_at).all()


def update_classification_rule(
    db: Session,
    user_id: int,
    rule_id: int,
    payload: EmailClassificationRuleUpdate,
) -> EmailClassificationRule:
    """Update a classification rule."""
    rule = get_classification_rule(db, user_id, rule_id)

    update_data = payload.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        if hasattr(rule, key):
            setattr(rule, key, value)

    db.add(rule)
    db.commit()
    db.refresh(rule)
    return rule


def delete_classification_rule(db: Session, user_id: int, rule_id: int) -> None:
    """Delete a classification rule."""
    rule = get_classification_rule(db, user_id, rule_id)
    db.delete(rule)
    db.commit()


# ========================================================================
# Email Sync Operations
# ========================================================================

def create_sync_log(db: Session, payload: EmailSyncLogCreate) -> EmailSyncLog:
    """Create a new sync log entry."""
    log = EmailSyncLog(**payload.model_dump())
    db.add(log)
    db.commit()
    db.refresh(log)
    return log


def update_sync_log(
    db: Session,
    log_id: int,
    status: EmailSyncStatus,
    messages_fetched: int = 0,
    messages_new: int = 0,
    messages_updated: int = 0,
    messages_deleted: int = 0,
    errors: list[str] | None = None,
    completed: bool = False,
    cursor: str | None = None,
) -> EmailSyncLog:
    """Update a sync log entry."""
    log = db.get(EmailSyncLog, log_id)
    if not log:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Sync log not found",
        )

    log.status = status
    log.messages_fetched = messages_fetched
    log.messages_new = messages_new
    log.messages_updated = messages_updated
    log.messages_deleted = messages_deleted
    log.errors = errors
    log.sync_cursor = cursor

    if completed:
        log.completed_at = datetime.now(timezone.utc)
        if log.started_at:
            # Handle both timezone-aware and naive datetimes
            started = log.started_at
            if started.tzinfo is None:
                started = started.replace(tzinfo=timezone.utc)
            duration = log.completed_at - started
            log.duration_ms = int(duration.total_seconds() * 1000)

    db.add(log)
    db.commit()
    db.refresh(log)
    return log


def get_sync_log(db: Session, log_id: int) -> EmailSyncLog:
    """Get a sync log by ID."""
    log = db.get(EmailSyncLog, log_id)
    if not log:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Sync log not found",
        )
    return log


def list_sync_logs(
    db: Session,
    account_id: int,
    limit: int = 50,
    offset: int = 0,
) -> list[EmailSyncLog]:
    """List sync logs for an account."""
    return db.query(EmailSyncLog).filter(
        EmailSyncLog.email_account_id == account_id,
    ).order_by(desc(EmailSyncLog.started_at)).offset(offset).limit(limit).all()


def get_last_sync_log(db: Session, account_id: int) -> EmailSyncLog | None:
    """Get the most recent sync log for an account."""
    return db.query(EmailSyncLog).filter(
        EmailSyncLog.email_account_id == account_id,
    ).order_by(desc(EmailSyncLog.started_at)).first()


def get_sync_cursor(db: Session, account_id: int) -> str | None:
    """Get the last sync cursor for incremental sync."""
    log = get_last_sync_log(db, account_id)
    return log.sync_cursor if log else None


# ========================================================================
# Email Template Operations
# ========================================================================

def create_email_template(db: Session, user_id: int, payload: EmailTemplateCreate) -> EmailTemplate:
    """Create a new email template."""
    template = EmailTemplate(
        user_id=user_id,
        **payload.model_dump(),
    )
    db.add(template)
    db.commit()
    db.refresh(template)
    return template


def get_email_template(db: Session, user_id: int, template_id: int) -> EmailTemplate:
    """Get an email template by ID."""
    template = db.query(EmailTemplate).filter(
        EmailTemplate.id == template_id,
        EmailTemplate.user_id == user_id,
    ).first()
    if not template:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Email template not found",
        )
    return template


def list_email_templates(
    db: Session,
    user_id: int,
    classification: EmailClassification | None = None,
    is_default: bool | None = None,
) -> list[EmailTemplate]:
    """List user's email templates."""
    q = db.query(EmailTemplate).filter(EmailTemplate.user_id == user_id)
    if classification:
        q = q.filter(EmailTemplate.for_classification == classification)
    if is_default is not None:
        q = q.filter(EmailTemplate.is_default == is_default)
    return q.order_by(desc(EmailTemplate.usage_count), EmailTemplate.created_at).all()


def update_email_template(
    db: Session,
    user_id: int,
    template_id: int,
    payload: EmailTemplateUpdate,
) -> EmailTemplate:
    """Update an email template."""
    template = get_email_template(db, user_id, template_id)

    update_data = payload.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        if hasattr(template, key):
            setattr(template, key, value)

    db.add(template)
    db.commit()
    db.refresh(template)
    return template


def delete_email_template(db: Session, user_id: int, template_id: int) -> None:
    """Delete an email template."""
    template = get_email_template(db, user_id, template_id)
    db.delete(template)
    db.commit()


def increment_template_usage(db: Session, user_id: int, template_id: int) -> EmailTemplate:
    """Increment template usage count."""
    template = get_email_template(db, user_id, template_id)
    template.usage_count += 1
    db.add(template)
    db.commit()
    db.refresh(template)
    return template


def render_template(
    template: EmailTemplate,
    context: dict[str, Any],
) -> tuple[str, str]:
    """Render a template with context variables."""
    subject = template.subject_template or ""
    body = template.body_template

    # Simple placeholder replacement
    for key, value in context.items():
        placeholder = f"{{{{{key}}}}}"
        subject = subject.replace(placeholder, str(value))
        body = body.replace(placeholder, str(value))

    return subject, body


# ========================================================================
# Calendar Event Operations
# ========================================================================

def create_calendar_event(db: Session, payload: CalendarEventCreate) -> CalendarEvent:
    """Create a new calendar event."""
    # Check for duplicate
    existing = db.query(CalendarEvent).filter(
        CalendarEvent.email_account_id == payload.email_account_id,
        CalendarEvent.event_id == payload.event_id,
    ).first()
    if existing:
        return existing

    event = CalendarEvent(**payload.model_dump())
    db.add(event)
    db.commit()
    db.refresh(event)
    return event


def bulk_create_calendar_events(
    db: Session,
    account_id: int,
    events: list[CalendarEventCreate],
) -> tuple[int, int]:
    """Bulk create calendar events. Returns (added, updated)."""
    added = 0
    updated = 0

    for event_data in events:
        existing = db.query(CalendarEvent).filter(
            CalendarEvent.email_account_id == account_id,
            CalendarEvent.event_id == event_data.event_id,
        ).first()

        if existing:
            for key, value in event_data.model_dump().items():
                if value is not None:
                    setattr(existing, key, value)
            updated += 1
        else:
            event = CalendarEvent(**event_data.model_dump())
            db.add(event)
            added += 1

    db.commit()
    return added, updated


def get_calendar_event(db: Session, user_id: int, event_id: int) -> CalendarEvent:
    """Get a calendar event by ID, ensuring ownership via account."""
    event = db.query(CalendarEvent).join(EmailAccount).filter(
        CalendarEvent.id == event_id,
        EmailAccount.user_id == user_id,
    ).first()
    if not event:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Calendar event not found",
        )
    return event


def list_calendar_events(
    db: Session,
    user_id: int,
    account_id: int | None = None,
    start_from: datetime | None = None,
    start_to: datetime | None = None,
    status: str | None = None,
    linked_job_id: int | None = None,
    linked_application_id: int | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[CalendarEvent]:
    """List calendar events with filters."""
    q = db.query(CalendarEvent).join(EmailAccount).filter(EmailAccount.user_id == user_id)

    if account_id:
        q = q.filter(CalendarEvent.email_account_id == account_id)
    if start_from:
        q = q.filter(CalendarEvent.start_time >= start_from)
    if start_to:
        q = q.filter(CalendarEvent.start_time <= start_to)
    if status:
        q = q.filter(CalendarEvent.status == status)
    if linked_job_id:
        q = q.filter(CalendarEvent.linked_job_id == linked_job_id)
    if linked_application_id:
        q = q.filter(CalendarEvent.linked_application_id == linked_application_id)

    return q.order_by(CalendarEvent.start_time).offset(offset).limit(limit).all()


def update_calendar_event(
    db: Session,
    user_id: int,
    event_id: int,
    payload: CalendarEventUpdate,
) -> CalendarEvent:
    """Update a calendar event."""
    event = get_calendar_event(db, user_id, event_id)

    update_data = payload.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        if hasattr(event, key):
            setattr(event, key, value)

    db.add(event)
    db.commit()
    db.refresh(event)
    return event


def delete_calendar_event(db: Session, user_id: int, event_id: int) -> None:
    """Delete a calendar event."""
    event = get_calendar_event(db, user_id, event_id)
    db.delete(event)
    db.commit()


def get_upcoming_events(
    db: Session,
    user_id: int,
    days: int = 7,
    account_id: int | None = None,
) -> list[CalendarEvent]:
    """Get upcoming calendar events."""
    now = datetime.now(timezone.utc)
    end = now + timedelta(days=days)

    q = db.query(CalendarEvent).join(EmailAccount).filter(
        EmailAccount.user_id == user_id,
        CalendarEvent.start_time >= now,
        CalendarEvent.start_time <= end,
        CalendarEvent.status != "cancelled",
    )
    if account_id:
        q = q.filter(CalendarEvent.email_account_id == account_id)

    return q.order_by(CalendarEvent.start_time).all()


def link_event_to_interaction(
    db: Session,
    user_id: int,
    event_id: int,
    interaction_id: int,
) -> CalendarEvent:
    """Link a calendar event to a recruiter interaction."""
    event = get_calendar_event(db, user_id, event_id)
    event.linked_interaction_id = interaction_id
    db.add(event)
    db.commit()
    db.refresh(event)
    return event


# ========================================================================
# Utility Functions
# ========================================================================

def get_user_email_summary(db: Session, user_id: int) -> dict[str, Any]:
    """Get a summary of user's email intelligence data."""
    accounts = list_email_accounts(db, user_id, active_only=True)

    total_messages = 0
    total_unread = 0
    total_synced = 0
    by_provider = {}

    for account in accounts:
        stats = get_message_stats(db, user_id, account.id)
        total_messages += stats["total"]
        total_unread += stats["unread"]
        total_synced += account.emails_synced_total

        provider = account.provider.value
        if provider not in by_provider:
            by_provider[provider] = {"accounts": 0, "messages": 0}
        by_provider[provider]["accounts"] += 1
        by_provider[provider]["messages"] += stats["total"]

    return {
        "accounts": len(accounts),
        "total_messages": total_messages,
        "total_unread": total_unread,
        "total_synced": total_synced,
        "by_provider": by_provider,
        "accounts_detail": [
            {
                "id": a.id,
                "email": a.email_address,
                "provider": a.provider.value,
                "last_sync": a.last_sync_at.isoformat() if a.last_sync_at else None,
                "sync_status": a.last_sync_status.value,
                "emails_synced": a.emails_synced_total,
            }
            for a in accounts
        ],
    }