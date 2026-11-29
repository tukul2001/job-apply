"""Registry for portal skills - manages discovery and orchestration of portal skills."""
from __future__ import annotations

import asyncio
import logging
from typing import Any, Dict, List, Optional

from app.models.portal import PortalSkill as DBPortalSkill
from app.models.job_discovery import NormalizedJob

logger = logging.getLogger(__name__)


class PortalSkillRegistry:
    """Registry for discovering and managing portal skills."""

    _instance: Optional["PortalSkillRegistry"] = None
    _lock = asyncio.Lock()

    def __init__(self):
        self.__skills: Dict[str, type] = {}  # name -> class mapping
        self.__instances: Dict[str, Any] = {}  # skill_id -> instance

    @classmethod
    async def get_instance(cls) -> "PortalSkillRegistry":
        """Get singleton instance with thread-safe lazy init."""
        if cls._instance is None:
            async with cls._lock:
                if cls._instance is None:
                    cls._instance = cls()
        return cls._instance

    def register_skill(self, skill_class: type) -> None:
        """Register a portal skill class.

        Args:
            skill_class: A subclass of BasePortalSkill
        """
        from app.services.portal_skill.base import BasePortalSkill

        if not issubclass(skill_class, BasePortalSkill):
            raise ValueError(f"{skill_class.__name__} must inherit from BasePortalSkill")

        skill_name = skill_class.__name__
        self.__skills[skill_name] = skill_class
        logger.info(f"Registered portal skill: {skill_name}")

    def create_skill_instance(
        self,
        db_skill: DBPortalSkill,
    ) -> Any:
        """Create a skill instance from database record.

        Args:
            db_skill: PortalSkill database record

        Returns:
            Instantiated portal skill
        """
        skill_class = self.__skills.get(db_skill.name)
        if skill_class is None:
            raise ValueError(f"Unknown portal skill: {db_skill.name}")

        return skill_class(
            name=db_skill.name,
            config=db_skill.config,
            portal_type=db_skill.portal_type,
        )

    def list_skills(self) -> List[Dict[str, Any]]:
        """List all registered skill types."""
        return [
            {
                "name": name,
                "class": cls.__name__,
                "portal_type": getattr(cls, "portal_type", "unknown"),
            }
            for name, cls in self.__skills.items()
        ]

    async def execute_search(
        self,
        skill_instance: Any,
        query: str,
        **kwargs: Any,
    ) -> List[Dict[str, Any]]:
        """Execute a search on a portal skill.

        Args:
            skill_instance: The portal skill instance
            query: Search query
            **kwargs: Additional search parameters

        Returns:
            List of job dictionaries
        """
        try:
            results = await skill_instance.search(query, **kwargs)
            return [self._job_entry_to_dict(e) for e in results]
        except Exception as e:
            logger.error(f"Search failed for {skill_instance.skill_id}: {e}")
            raise

    def _job_entry_to_dict(self, job_entry: Any) -> Dict[str, Any]:
        """Convert JobEntry to dictionary."""
        if hasattr(job_entry, "__dict__"):
            return {
                "source_job_id": getattr(job_entry, "source_job_id", None),
                "source_url": str(getattr(job_entry, "source_url", None)),
                "title": getattr(job_entry, "title", None),
                "company_name": getattr(job_entry, "company_name", None),
                "location": getattr(job_entry, "location", None),
                "remote": getattr(job_entry, "remote", False),
                "description": getattr(job_entry, "description", None),
                "salary_range": getattr(job_entry, "salary_range", None),
                "posted_at": getattr(job_entry, "posted_at", None),
                "raw_data": getattr(job_entry, "raw_data", {}),
                "source": getattr(job_entry, "source", "portal_skill"),
            }
        return dict(job_entry) if isinstance(job_entry, dict) else {}

    async def close_all(self) -> None:
        """Close all skill instances."""
        for instance in self.__instances.values():
            if hasattr(instance, "close"):
                await instance.close()
        self.__instances.clear()