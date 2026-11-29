"""Provider factory for creating job provider adapters."""
import logging
from typing import Dict, Optional, Type

from app.models.integrations import ProviderType
from app.services.integrations.base import BaseProvider, ProviderConfig
from app.services.integrations.linkedin import LinkedInProvider
from app.services.integrations.indeed import IndeedProvider
from app.services.integrations.glassdoor import GlassdoorProvider
from app.services.integrations.hackerrank import HackerRankProvider

logger = logging.getLogger(__name__)


class ProviderFactory:
    """Factory for creating job provider adapters.

    Usage:
        factory = ProviderFactory()
        factory.register("linkedin", LinkedInProvider)
        provider = factory.create("linkedin", config)
    """

    def __init__(self):
        self._providers: Dict[str, Type[BaseProvider]] = {}
        self._default_providers()

    def _default_providers(self) -> None:
        """Register default providers."""
        self.register(ProviderType.LINKEDIN.value, LinkedInProvider)
        self.register(ProviderType.INDEED.value, IndeedProvider)
        self.register(ProviderType.GLASSDOOR.value, GlassdoorProvider)
        self.register(ProviderType.HACKERRANK.value, HackerRankProvider)
        self.register("other", LinkedInProvider)  # Fallback

    def register(self, source_type: str, provider_class: Type[BaseProvider]) -> None:
        """Register a provider adapter.

        Args:
            source_type: The provider's source type identifier
            provider_class: The provider class (must inherit from BaseProvider)
        """
        if not issubclass(provider_class, BaseProvider):
            raise ValueError(f"Provider class {provider_class.__name__} must inherit from BaseProvider")

        self._providers[source_type] = provider_class
        logger.info(f"Registered provider: {source_type}")

    def create(
        self,
        source_type: str,
        config: ProviderConfig
    ) -> BaseProvider:
        """Create a provider adapter instance.

        Args:
            source_type: The provider's source type identifier
            config: Provider configuration

        Returns:
            An instance of the provider adapter

        Raises:
            ValueError: If provider type is not registered
        """
        provider_class = self._providers.get(source_type)
        if not provider_class:
            raise ValueError(f"Unknown provider type: {source_type}. "
                           f"Available: {list(self._providers.keys())}")

        return provider_class(config)

    def get_available_providers(self) -> list[str]:
        """Get list of registered provider types."""
        return list(self._providers.keys())

    def is_registered(self, source_type: str) -> bool:
        """Check if a provider type is registered."""
        return source_type in self._providers

    def get_provider_class(self, source_type: str) -> Optional[Type[BaseProvider]]:
        """Get the provider class for a source type."""
        return self._providers.get(source_type)