"""Template Registry Service - user-defined CV and cover letter templates."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import HTTPException
from jinja2 import Template, Environment, BaseLoader
from sqlalchemy.orm import Session

from app.models.template import TemplateRegistry as DBTemplate


class TemplateCompileError(Exception):
    """Raised when template compilation or rendering fails."""
    pass


class TemplateRegistryService:
    """Service for managing custom templates."""

    def __init__(self, db: Session):
        self.db = db

    def list_templates(
        self,
        user_id: int,
        template_type: Optional[str] = None,
        include_inactive: bool = False,
    ) -> List[DBTemplate]:
        """List templates for a user.

        Args:
            user_id: User ID
            template_type: Filter by type (cv, cover_letter, application)
            include_inactive: Include inactive templates

        Returns:
            List of template records
        """
        query = self.db.query(DBTemplate).filter(
            DBTemplate.user_id == user_id,
            DBTemplate.is_active == True,
        )
        if template_type:
            query = query.filter(DBTemplate.template_type == template_type)
        if not include_inactive:
            query = query.filter(DBTemplate.is_active == True)
        return query.order_by(DBTemplate.created_at.desc()).all()

    def get_template(self, user_id: int, template_id: int) -> DBTemplate:
        """Get a specific template.

        Args:
            user_id: User ID (for ownership check)
            template_id: Template ID

        Returns:
            Template record

        Raises:
            HTTPException: 404 if not found or not owned by user
        """
        template = self.db.query(DBTemplate).filter(
            DBTemplate.id == template_id,
            DBTemplate.user_id == user_id,
        ).first()
        if not template:
            raise HTTPException(status_code=404, detail="Template not found")
        return template

    def create_template(
        self,
        user_id: int,
        name: str,
        template_type: str,
        content: str,
        content_format: str = "text",
        description: Optional[str] = None,
        supported_variables: Optional[List[str]] = None,
    ) -> DBTemplate:
        """Create a new template.

        Args:
            user_id: User ID
            name: Template name
            template_type: Type (cv, cover_letter, application)
            content: Template content
            content_format: Format (text, markdown, latex, html, jinja2)
            description: Optional description
            supported_variables: List of variables the template supports

        Returns:
            Created template record
        """
        template = DBTemplate(
            user_id=user_id,
            name=name,
            template_type=template_type,
            content_format=content_format,
            content=content,
            description=description,
            supported_variables=supported_variables or [],
        )
        self.db.add(template)
        self.db.commit()
        self.db.refresh(template)
        return template

    def update_template(self, user_id: int, template_id: int, **kwargs) -> DBTemplate:
        """Update a template.

        Args:
            user_id: User ID (for ownership check)
            template_id: Template ID
            **kwargs: Fields to update

        Returns:
            Updated template record
        """
        template = self.get_template(user_id, template_id)
        for field, value in kwargs.items():
            if hasattr(template, field):
                setattr(template, field, value)
        template.version = f"{int(template.version.split('.')[0] if '.' in template.version else 0) + 1}.0.0"
        template.updated_at = datetime.now(timezone.utc)
        self.db.commit()
        self.db.refresh(template)
        return template

    def delete_template(self, user_id: int, template_id: int) -> None:
        """Delete a template.

        Args:
            user_id: User ID (for ownership check)
            template_id: Template ID
        """
        template = self.get_template(user_id, template_id)
        self.db.delete(template)
        self.db.commit()

    def render_template(
        self,
        template: DBTemplate,
        variables: Dict[str, Any],
    ) -> str:
        """Render a template with variables.

        Args:
            template: Template record
            variables: Variables to substitute

        Returns:
            Rendered content

        Raises:
            TemplateCompileError: If rendering fails
        """
        if template.content_format == "jinja2":
            try:
                env = Environment(loader=BaseLoader())
                jinja_template = env.from_string(template.content)
                return jinja_template.render(**variables)
            except Exception as e:
                raise TemplateCompileError(f"Template rendering failed: {e}")
        else:
            # For non-jinja2 formats, do simple variable substitution
            return self._render_simple(template.content, variables)

    def _render_simple(self, content: str, variables: Dict[str, Any]) -> str:
        """Simple variable substitution for non-jinja2 formats."""
        result = content
        for key, value in variables.items():
            result = result.replace(f"{{{{ {key} }}}}", str(value))
            result = result.replace(f"{{{{{key}}}}}", str(value))
            result = result.replace(f"${key}", str(value))
        return result

    def get_default_templates(self) -> List[Dict[str, Any]]:
        """Get built-in default templates.

        Returns:
            List of default template specs
        """
        return [
            {
                "name": "modern-cv",
                "template_type": "cv",
                "content_format": "text",
                "description": "Modern CV format with skills section",
                "content": "# {name}\n\n## Contact\n{email} | {phone}\n\n## Skills\n{skills}\n\n## Experience\n{experience}\n\n## Education\n{education}",
                "supported_variables": ["name", "email", "phone", "skills", "experience", "education"],
            },
            {
                "name": "classic-cover-letter",
                "template_type": "cover_letter",
                "content_format": "text",
                "description": "Classic business cover letter format",
                "content": "Dear {hiring_manager},\n\nI am writing to apply for the {title} position at {company}.\n\n{body}\n\nThank you for your consideration.\n\nSincerely,\n{name}",
                "supported_variables": ["hiring_manager", "title", "company", "body", "name"],
            },
        ]