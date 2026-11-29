"""Job Discovery Integrations package.

This package provides:
- BaseProvider: Abstract interface for job provider adapters
- LinkedIn, Indeed, Glassdoor, HackerRank providers: Concrete implementations
- CredentialService: Encrypted credential management
- SyncService: Background job synchronization with exponential backoff
- ProviderFactory: Provider adapter factory/registry
"""
from app.services.integrations.credential_service import CredentialService
from app.services.integrations.sync_service import SyncService
from app.services.integrations.provider_factory import ProviderFactory
from app.services.integrations.base import BaseProvider, ProviderConfig

__all__ = [
    "CredentialService",
    "SyncService",
    "ProviderFactory",
    "BaseProvider",
    "ProviderConfig",
]