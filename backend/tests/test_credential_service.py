"""Tests for Phase 19: Job Discovery Integrations - Credential Service."""
import pytest
from unittest.mock import patch, MagicMock

from app.services.integrations.credential_service import CredentialService
from app.models.integrations import JobProvider, IntegrationCredential, ProviderType
from app.models.models import User
from app.core.security import encrypt_value, decrypt_value


class TestCredentialService:
    """Tests for CredentialService."""

    def test_create_credential(self, db_session):
        """Test creating an encrypted credential."""
        user = User(email="cred_service_test@test.com", hashed_password="hash123")
        provider = JobProvider(name="LinkedIn", source_type=ProviderType.LINKEDIN)
        db_session.add_all([user, provider])
        db_session.commit()

        service = CredentialService(db_session)
        cred = service.create_credential(
            user_id=user.id,
            provider_id=provider.id,
            credential_type="api_key",
            key_name="api_key",
            value="my-secret-api-key"
        )

        assert cred.id is not None
        assert cred.user_id == user.id
        assert cred.provider_id == provider.id
        assert cred.credential_type == "api_key"
        assert cred.key_name == "api_key"
        # Value should be encrypted, not plaintext
        assert cred.encrypted_value != "my-secret-api-key"
        assert len(cred.encrypted_value) > 0

    def test_create_credential_duplicate(self, db_session):
        """Test creating duplicate credential fails."""
        user = User(email="cred_dup@test.com", hashed_password="hash123")
        provider = JobProvider(name="LinkedIn", source_type=ProviderType.LINKEDIN)
        db_session.add_all([user, provider])
        db_session.commit()

        service = CredentialService(db_session)
        service.create_credential(
            user_id=user.id,
            provider_id=provider.id,
            credential_type="api_key",
            key_name="api_key",
            value="key1"
        )

        # Try to create another with same user+provider+key_name
        with pytest.raises(Exception):
            service.create_credential(
                user_id=user.id,
                provider_id=provider.id,
                credential_type="oauth",
                key_name="api_key",  # Same key_name
                value="key2"
            )

    def test_get_credential(self, db_session):
        """Test retrieving a credential (without decryption)."""
        user = User(email="cred_get@test.com", hashed_password="hash123")
        provider = JobProvider(name="Indeed", source_type=ProviderType.INDEED)
        db_session.add_all([user, provider])
        db_session.commit()

        service = CredentialService(db_session)
        created = service.create_credential(
            user_id=user.id,
            provider_id=provider.id,
            credential_type="api_key",
            key_name="api_key",
            value="secret-key"
        )

        cred = service.get_credential(created.id, user.id)
        assert cred is not None
        assert cred.id == created.id
        # get_credential clears encrypted_value for security
        assert cred.encrypted_value is None

    def test_get_credential_wrong_user(self, db_session):
        """Test that users can't access other users' credentials."""
        user1 = User(email="user1@test.com", hashed_password="hash123")
        user2 = User(email="user2@test.com", hashed_password="hash123")
        provider = JobProvider(name="LinkedIn", source_type=ProviderType.LINKEDIN)
        db_session.add_all([user1, user2, provider])
        db_session.commit()

        service = CredentialService(db_session)
        cred = service.create_credential(
            user_id=user1.id,
            provider_id=provider.id,
            credential_type="api_key",
            key_name="api_key",
            value="user1-secret"
        )

        # User2 tries to access user1's credential
        result = service.get_credential(cred.id, user2.id)
        assert result is None

    def test_get_decrypted_value(self, db_session):
        """Test retrieving decrypted credential value."""
        user = User(email="cred_decrypt@test.com", hashed_password="hash123")
        provider = JobProvider(name="Glassdoor", source_type=ProviderType.GLASSDOOR)
        db_session.add_all([user, provider])
        db_session.commit()

        service = CredentialService(db_session)
        cred = service.create_credential(
            user_id=user.id,
            provider_id=provider.id,
            credential_type="api_key",
            key_name="api_key",
            value="my-decrypted-secret"
        )

        decrypted = service.get_decrypted_value(cred.id, user.id)
        assert decrypted == "my-decrypted-secret"

    def test_get_decrypted_value_wrong_user(self, db_session):
        """Test decryption fails for wrong user."""
        user1 = User(email="user1@test.com", hashed_password="hash123")
        user2 = User(email="user2@test.com", hashed_password="hash123")
        provider = JobProvider(name="LinkedIn", source_type=ProviderType.LINKEDIN)
        db_session.add_all([user1, user2, provider])
        db_session.commit()

        service = CredentialService(db_session)
        cred = service.create_credential(
            user_id=user1.id,
            provider_id=provider.id,
            credential_type="api_key",
            key_name="api_key",
            value="user1-secret"
        )

        # User2 tries to decrypt user1's credential
        with pytest.raises(ValueError, match="not found or access denied"):
            service.get_decrypted_value(cred.id, user2.id)

    def test_update_credential(self, db_session):
        """Test updating a credential."""
        user = User(email="cred_update@test.com", hashed_password="hash123")
        provider = JobProvider(name="HackerRank", source_type=ProviderType.HACKERRANK)
        db_session.add_all([user, provider])
        db_session.commit()

        service = CredentialService(db_session)
        cred = service.create_credential(
            user_id=user.id,
            provider_id=provider.id,
            credential_type="api_key",
            key_name="api_key",
            value="old-key"
        )

        updated = service.update_credential(
            credential_id=cred.id,
            user_id=user.id,
            value="new-key"
        )

        assert updated is not None
        decrypted = service.get_decrypted_value(updated.id, user.id)
        assert decrypted == "new-key"

    def test_update_credential_not_found(self, db_session):
        """Test updating non-existent credential raises ValueError."""
        user = User(email="cred_update_fail@test.com", hashed_password="hash123")
        provider = JobProvider(name="LinkedIn", source_type=ProviderType.LINKEDIN)
        db_session.add_all([user, provider])
        db_session.commit()

        service = CredentialService(db_session)
        with pytest.raises(ValueError, match="not found or access denied"):
            service.update_credential(
                credential_id=9999,
                user_id=user.id,
                value="new-secret"
            )

    def test_delete_credential(self, db_session):
        """Test deleting a credential."""
        user = User(email="cred_delete@test.com", hashed_password="hash123")
        provider = JobProvider(name="Indeed", source_type=ProviderType.INDEED)
        db_session.add_all([user, provider])
        db_session.commit()

        service = CredentialService(db_session)
        cred = service.create_credential(
            user_id=user.id,
            provider_id=provider.id,
            credential_type="api_key",
            key_name="api_key",
            value="to-delete"
        )

        success = service.delete_credential(cred.id, user.id)
        assert success is True

        # Verify it's gone
        result = service.get_credential(cred.id, user.id)
        assert result is None

    def test_delete_credential_wrong_user(self, db_session):
        """Test deleting another user's credential fails."""
        user1 = User(email="user1@test.com", hashed_password="hash123")
        user2 = User(email="user2@test.com", hashed_password="hash123")
        provider = JobProvider(name="LinkedIn", source_type=ProviderType.LINKEDIN)
        db_session.add_all([user1, user2, provider])
        db_session.commit()

        service = CredentialService(db_session)
        cred = service.create_credential(
            user_id=user1.id,
            provider_id=provider.id,
            credential_type="api_key",
            key_name="api_key",
            value="user1-secret"
        )

        success = service.delete_credential(cred.id, user2.id)
        assert success is False

        # Credential should still exist
        result = service.get_credential(cred.id, user1.id)
        assert result is not None

    def test_list_user_credentials(self, db_session):
        """Test listing user credentials."""
        user = User(email="cred_list@test.com", hashed_password="hash123")
        provider1 = JobProvider(name="LinkedIn", source_type=ProviderType.LINKEDIN)
        provider2 = JobProvider(name="Indeed", source_type=ProviderType.INDEED)
        db_session.add_all([user, provider1, provider2])
        db_session.commit()

        service = CredentialService(db_session)
        service.create_credential(user.id, provider1.id, "api_key", "api_key", "key1")
        service.create_credential(user.id, provider2.id, "api_key", "api_key", "key2")

        creds = service.list_user_credentials(user.id)
        assert len(creds) == 2

        # Verify encrypted_value is cleared in list
        for cred in creds:
            assert cred.encrypted_value is None

    def test_get_provider_credential(self, db_session):
        """Test getting credential for a specific provider."""
        user = User(email="cred_provider@test.com", hashed_password="hash123")
        provider = JobProvider(name="LinkedIn", source_type=ProviderType.LINKEDIN)
        db_session.add_all([user, provider])
        db_session.commit()

        service = CredentialService(db_session)
        service.create_credential(
            user_id=user.id,
            provider_id=provider.id,
            credential_type="api_key",
            key_name="api_key",
            value="provider-specific-key"
        )

        api_key = service.get_provider_credential(user.id, provider.id)
        assert api_key == "provider-specific-key"

    def test_get_provider_credential_not_found(self, db_session):
        """Test getting credential when none exists."""
        user = User(email="cred_none@test.com", hashed_password="hash123")
        provider = JobProvider(name="LinkedIn", source_type=ProviderType.LINKEDIN)
        db_session.add_all([user, provider])
        db_session.commit()

        service = CredentialService(db_session)
        api_key = service.get_provider_credential(user.id, provider.id)
        assert api_key is None


class TestEncryption:
    """Tests for encryption functions."""

    def test_encrypt_decrypt_roundtrip(self):
        """Test encrypt/decrypt round trip."""
        original = "my-secret-api-key-12345"
        encrypted = encrypt_value(original)
        decrypted = decrypt_value(encrypted)
        assert decrypted == original

    def test_encrypt_different_each_time(self):
        """Test encryption produces different output each time (due to random IV)."""
        original = "test-key"
        encrypted1 = encrypt_value(original)
        encrypted2 = encrypt_value(original)
        # Should be different due to random initialization vector
        assert encrypted1 != encrypted2
        # But both should decrypt to same value
        assert decrypt_value(encrypted1) == original
        assert decrypt_value(encrypted2) == original

    def test_encrypt_empty_string(self):
        """Test encrypting empty string."""
        encrypted = encrypt_value("")
        decrypted = decrypt_value(encrypted)
        assert decrypted == ""

    def test_encrypt_special_characters(self):
        """Test encrypting special characters."""
        original = "!@#$%^&*()_+-=[]{}|;':\",./<>?"
        encrypted = encrypt_value(original)
        decrypted = decrypt_value(encrypted)
        assert decrypted == original

    def test_encrypt_unicode(self):
        """Test encrypting unicode characters."""
        original = "密钥-ключ-ключ-🔑"
        encrypted = encrypt_value(original)
        decrypted = decrypt_value(encrypted)
        assert decrypted == original


if __name__ == "__main__":
    pytest.main([__file__, "-v"])