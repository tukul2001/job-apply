"""Portal Skill System - pluggable job entry sources."""
from app.services.portal_skill.registry import PortalSkillRegistry
from app.services.portal_skill.base import BasePortalSkill

__all__ = ["PortalSkillRegistry", "BasePortalSkill"]