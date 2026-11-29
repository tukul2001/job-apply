"""Credential service for encrypted provider credentials."""
import logging
from typing import Optional

from sqlalchemy.orm import Session

from app.models.integrations import IntegrationCredential
from app.core.security import encrypt_value, decrypt_value

logger = logging.getLogger(__name__)


class CredentialService:
    """Service for managing encrypted integration credentials."""

    def __init__(self, db: Session):
        self.db = db

    def create_credential(
        self,
        user_id: int,
        provider_id: int,
        credential_type: str,
        key_name: str,
        value: str
    ) -> IntegrationCredential:
        """Create a new encrypted credential.

        Args:
            user_id: The user who owns this credential
            provider_id: The provider this credential is for
            credential_type: Type of credential (e.g., "api_key", "oauth_token")
            key_name: Name of the credential field (e.g., "api_key", "client_secret")
            value: The plaintext credential value (will be encrypted)

        Returns:
            The created IntegrationCredential with ID populated
        """
        encrypted_value = encrypt_value(value)
        log_entry = IntegrationCredential(
            user_id=user_id,
            provider_id=provider_id,
            credential_type=credential_type,
            key_name=key_name,
            encrypted_value=encrypted_value
        )
        self.db.add(log_entry)
        self.db.commit()
        self.db.refresh(log_entry)

        logger.info(f"Created credential for user {user_id}, provider {provider_id}")
        return log_entry

    def get_decrypted_value(self, credential_id: int, user_id: int) -> str:
        """Get the decrypted value of a credential.

        Args:
            credential_id: The credential's ID
            user_id: The user requesting the value (for authorization)

        Returns:
            The decrypted credential value

        Raises:
            ValueError: If credential not found or access denied
        """
        credential = self.db.query(IntegrationCredential).filter(
            IntegrationCredential.id == credential_id,
            IntegrationCredential.user_id == user_id
        ).first()

        if not credential:
            raise ValueError(f"Credential {credential_id} not found or access denied")

        return decrypt_value(credential.encrypted_value)

    def get_credential(
        self,
        credential_id: int,
        user_id: int,
        include_value: bool = False
    ) -> Optional[IntegrationCredential]:
        """Get a credential by ID.

        Args:
            credential_id: The credential's ID
            user_id: The user requesting the credential (for authorization)
            include_value: If True, include the encrypted_value field

        Returns:
            The credential or None if not found
        """
        query = self.db.query(IntegrationCredential).filter(
            IntegrationCredential.id == credential_id,
            IntegrationCredential.user_id == user_id
        )

        credential = query.first()
        if not credential:
            return None

        if not include_value:
            # Clear sensitive data
            credential.encrypted_value = None

        return credential

    def list_user_credentials(
        self,
        user_id: int,
        provider_id: Optional[int] = None,
        limit: int = 50,
        offset: int = 0
    ) -> list[IntegrationCredential]:
        """List all credentials for a user (without sensitive values).

        Args:
            user_id: The user's ID
            provider_id: Optional provider filter
            limit: Maximum number of results
            offset: Number of results to skip

        Returns:
            List of credentials (encrypted_value cleared)
        """
        query = self.db.query(IntegrationCredential).filter(
            IntegrationCredential.user_id == user_id
        )

        if provider_id is not None:
            query = query.filter(IntegrationCredential.provider_id == provider_id)

        credentials = query.order_by(IntegrationCredential.created_at.desc()).offset(offset).limit(limit).all()

        # Clear sensitive data
        for cred in credentials:
            cred.encrypted_value = None

        return credentials

    def update_credential(
        self,
        credential_id: int,
        user_id: int,
        value: str
    ) -> IntegrationCredential:
        """Update a credential's encrypted value.

        Args:
            credential_id: The credential's ID
            user_id: The user updating the credential
            value: The new plaintext value

        Returns:
            The updated credential

        Raises:
            ValueError: If credential not found or access denied
        """
        credential = self.db.query(IntegrationCredential).filter(
            IntegrationCredential.id == credential_id,
            IntegrationCredential.user_id == user_id
        ).first()

        if not credential:
            raise ValueError(f"Credential {credential_id} not found or access denied")

        credential.encrypted_value = encrypt_value(value)
        self.db.commit()
        self.db.refresh(credential)

        logger.info(f"Updated credential {credential_id}")
        return credential

    def delete_credential(self, credential_id: int, user_id: int) -> bool:
        """Delete a credential.

        Args:
            credential_id: The credential's ID
            user_id: The user deleting the credential

        Returns:
            True if deleted, False if not found

        Raises:
            ValueError: If access denied
        """
        credential = self.db.query(IntegrationCredential).filter(
            IntegrationCredential.id == credential_id,
            IntegrationCredential.user_id == user_id
        ).first()

        if not credential:
            return False

        self.db.delete(credential)
        self.db.commit()

        logger.info(f"Deleted credential {credential_id}")
        return True

    def get_provider_credential(
        self,
        user_id: int,
        provider_id: int,
        key_name: str = "api_key"
    ) -> Optional[str]:
        """Get decrypted credential value for a provider.

        Args:
            user_id: The user requesting the credential
            provider_id: The provider ID
            key_name: The credential key name (default: "api_key")

        Returns:
            The decrypted value or None if not found
        """
        credential = self.db.query(IntegrationCredential).filter(
            IntegrationCredential.user_id == user_id,
            IntegrationCredential.provider_id == provider_id,
            IntegrationCredential.key_name == key_name
        ).first()

        if not credential:
            return None

        return decrypt_value(credential.encrypted_value)