"""Knowledge Graph service layer.

Implements CRUD operations and business logic for:
- KnowledgeEntity: entities like skills, companies, roles, technologies
- KnowledgeRelationship: relationships between entities
- SkillGap: user skill gaps relative to target roles/companies
- CareerPath: career progression paths between roles
- LearningResource: courses, certifications, books, etc.
- GraphAnalytics: precomputed graph metrics
- UserKnowledgeProfile: user's personal knowledge graph profile
"""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Optional

from fastapi import HTTPException
from sqlalchemy import and_, func, or_
from sqlalchemy.orm import Session, joinedload

from app.models.knowledge_graph import (
    CareerPath,
    EntityConfidence,
    EntityType,
    GraphAnalytics,
    KnowledgeEntity,
    KnowledgeRelationship,
    LearningResource,
    RelationshipType,
    SkillGap,
    UserKnowledgeProfile,
)
from app.schemas.knowledge_graph import (
    CareerPathCreate,
    CareerPathUpdate,
    GraphAnalyticsBase,
    KnowledgeEntityCreate,
    KnowledgeEntityUpdate,
    KnowledgeRelationshipCreate,
    KnowledgeRelationshipUpdate,
    LearningResourceCreate,
    LearningResourceUpdate,
    SkillGapCreate,
    SkillGapUpdate,
    UserKnowledgeProfileCreate,
    UserKnowledgeProfileUpdate,
)


# ============================================================================
# Helper Functions
# ============================================================================

def _generate_entity_id() -> str:
    """Generate a unique entity ID."""
    return str(uuid.uuid4())


def _generate_relationship_id() -> str:
    """Generate a unique relationship ID."""
    return str(uuid.uuid4())


def _generate_path_id() -> str:
    """Generate a unique career path ID."""
    return str(uuid.uuid4())


def _generate_resource_id() -> str:
    """Generate a unique learning resource ID."""
    return str(uuid.uuid4())


def _get_entity_or_404(db: Session, entity_id: int, user_id: Optional[int] = None) -> KnowledgeEntity:
    """Get entity by ID, optionally filtering by user."""
    query = db.query(KnowledgeEntity).filter(KnowledgeEntity.id == entity_id)
    if user_id is not None:
        query = query.filter(
            or_(KnowledgeEntity.user_id == user_id, KnowledgeEntity.user_id.is_(None))
        )
    entity = query.first()
    if entity is None:
        raise HTTPException(status_code=404, detail="Entity not found")
    return entity


def _get_relationship_or_404(db: Session, relationship_id: int, user_id: Optional[int] = None) -> KnowledgeRelationship:
    """Get relationship by ID, optionally filtering by user."""
    query = db.query(KnowledgeRelationship).filter(KnowledgeRelationship.id == relationship_id)
    if user_id is not None:
        query = query.join(KnowledgeEntity, KnowledgeRelationship.source_entity_id == KnowledgeEntity.id).filter(
            or_(KnowledgeEntity.user_id == user_id, KnowledgeEntity.user_id.is_(None))
        )
    relationship = query.first()
    if relationship is None:
        raise HTTPException(status_code=404, detail="Relationship not found")
    return relationship


# ============================================================================
# KnowledgeEntity CRUD
# ============================================================================

def create_entity(db: Session, user_id: Optional[int], payload: KnowledgeEntityCreate) -> KnowledgeEntity:
    """Create a new knowledge entity."""
    # Check for duplicate entity_id
    existing = db.query(KnowledgeEntity).filter(KnowledgeEntity.entity_id == payload.entity_id).first()
    if existing:
        raise HTTPException(status_code=409, detail=f"Entity with ID {payload.entity_id} already exists")

    entity = KnowledgeEntity(
        entity_id=payload.entity_id or _generate_entity_id(),
        entity_type=payload.entity_type,
        name=payload.name,
        display_name=payload.display_name,
        description=payload.description,
        aliases=payload.aliases,
        attributes=payload.attributes,
        confidence=payload.confidence,
        source=payload.source,
        source_url=payload.source_url,
        extracted_at=payload.extracted_at,
        embedding_model=payload.embedding_model,
        tags=payload.tags,
        user_id=user_id if payload.is_personal else None,
        is_personal=payload.is_personal,
    )
    db.add(entity)
    db.commit()
    db.refresh(entity)
    return entity


def get_entity(db: Session, entity_id: int, user_id: Optional[int] = None) -> KnowledgeEntity:
    """Get a knowledge entity by ID."""
    return _get_entity_or_404(db, entity_id, user_id)


def get_entity_by_entity_id(db: Session, entity_id: str, user_id: Optional[int] = None) -> Optional[KnowledgeEntity]:
    """Get a knowledge entity by entity_id (UUID)."""
    query = db.query(KnowledgeEntity).filter(KnowledgeEntity.entity_id == entity_id)
    if user_id is not None:
        query = query.filter(
            or_(KnowledgeEntity.user_id == user_id, KnowledgeEntity.user_id.is_(None))
        )
    return query.first()


def list_entities(
    db: Session,
    user_id: Optional[int] = None,
    entity_type: Optional[EntityType] = None,
    active: bool = True,
    search: Optional[str] = None,
    limit: int = 100,
    offset: int = 0,
) -> list[KnowledgeEntity]:
    """List knowledge entities with filters."""
    query = db.query(KnowledgeEntity)

    if user_id is not None:
        query = query.filter(
            or_(KnowledgeEntity.user_id == user_id, KnowledgeEntity.user_id.is_(None))
        )

    if entity_type:
        query = query.filter(KnowledgeEntity.entity_type == entity_type)

    if active is not None:
        query = query.filter(KnowledgeEntity.active.is_(active))

    if search:
        query = query.filter(
            or_(
                KnowledgeEntity.name.ilike(f"%{search}%"),
                KnowledgeEntity.display_name.ilike(f"%{search}%"),
                KnowledgeEntity.description.ilike(f"%{search}%"),
            )
        )

    return query.order_by(KnowledgeEntity.updated_at.desc().nulls_last()).limit(limit).offset(offset).all()


def update_entity(db: Session, entity_id: int, payload: KnowledgeEntityUpdate, user_id: Optional[int] = None) -> KnowledgeEntity:
    """Update a knowledge entity."""
    entity = _get_entity_or_404(db, entity_id, user_id)

    update_data = payload.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(entity, field, value)

    db.add(entity)
    db.commit()
    db.refresh(entity)
    return entity


def delete_entity(db: Session, entity_id: int, user_id: Optional[int] = None, soft: bool = True) -> None:
    """Delete a knowledge entity (soft delete by default)."""
    entity = _get_entity_or_404(db, entity_id, user_id)

    if soft:
        entity.active = False
        db.add(entity)
    else:
        # Hard delete - also delete relationships
        db.query(KnowledgeRelationship).filter(
            or_(
                KnowledgeRelationship.source_entity_id == entity_id,
                KnowledgeRelationship.target_entity_id == entity_id,
            )
        ).delete()
        db.delete(entity)

    db.commit()


def search_entities(
    db: Session,
    query_text: str,
    entity_types: Optional[list[EntityType]] = None,
    user_id: Optional[int] = None,
    limit: int = 20,
) -> list[KnowledgeEntity]:
    """Search entities by name/description with fuzzy matching."""
    query = db.query(KnowledgeEntity).filter(KnowledgeEntity.active == True)

    if user_id is not None:
        query = query.filter(
            or_(KnowledgeEntity.user_id == user_id, KnowledgeEntity.user_id.is_(None))
        )

    if entity_types:
        query = query.filter(KnowledgeEntity.entity_type.in_(entity_types))

    # Simple ILIKE search - could be enhanced with full-text search
    query = query.filter(
        or_(
            KnowledgeEntity.name.ilike(f"%{query_text}%"),
            KnowledgeEntity.display_name.ilike(f"%{query_text}%"),
            KnowledgeEntity.description.ilike(f"%{query_text}%"),
        )
    )

    return query.order_by(KnowledgeEntity.pagerank.desc().nulls_last()).limit(limit).all()


def merge_entities(db: Session, primary_id: int, secondary_id: int, user_id: Optional[int] = None, reason: str = "manual") -> KnowledgeEntity:
    """Merge two entities (deduplication)."""
    primary = _get_entity_or_404(db, primary_id, user_id)
    secondary = _get_entity_or_404(db, secondary_id, user_id)

    if primary.entity_type != secondary.entity_type:
        raise HTTPException(status_code=400, detail="Cannot merge entities of different types")

    # Update relationships pointing to secondary to point to primary
    db.query(KnowledgeRelationship).filter(
        KnowledgeRelationship.source_entity_id == secondary_id
    ).update({KnowledgeRelationship.source_entity_id: primary_id})

    db.query(KnowledgeRelationship).filter(
        KnowledgeRelationship.target_entity_id == secondary_id
    ).update({KnowledgeRelationship.target_entity_id: primary_id})

    # Merge aliases
    if secondary.aliases:
        primary_aliases = set(primary.aliases or [])
        secondary_aliases = set(secondary.aliases or [])
        primary.aliases = list(primary_aliases.union(secondary_aliases))

    # Merge attributes
    if secondary.attributes:
        primary.attributes = {**(primary.attributes or {}), **(secondary.attributes or {})}

    # Merge tags
    if secondary.tags:
        primary_tags = set(primary.tags or [])
        secondary_tags = set(secondary.tags or [])
        primary.tags = list(primary_tags.union(secondary_tags))

    # Mark secondary as merged
    secondary.active = False
    secondary.merged_into_id = primary_id
    secondary.merge_reason = reason

    db.add(primary)
    db.add(secondary)
    db.commit()
    db.refresh(primary)
    return primary


# ============================================================================
# KnowledgeRelationship CRUD
# ============================================================================

def create_relationship(db: Session, payload: KnowledgeRelationshipCreate) -> KnowledgeRelationship:
    """Create a new knowledge relationship."""
    # Verify source and target entities exist
    source = db.get(KnowledgeEntity, payload.source_entity_id)
    target = db.get(KnowledgeEntity, payload.target_entity_id)
    if not source or not target:
        raise HTTPException(status_code=404, detail="Source or target entity not found")

    # Check for duplicate
    existing = db.query(KnowledgeRelationship).filter(
        KnowledgeRelationship.source_entity_id == payload.source_entity_id,
        KnowledgeRelationship.target_entity_id == payload.target_entity_id,
        KnowledgeRelationship.relationship_type == payload.relationship_type,
    ).first()
    if existing:
        raise HTTPException(status_code=409, detail="Relationship already exists")

    relationship = KnowledgeRelationship(
        relationship_id=_generate_relationship_id(),
        source_entity_id=payload.source_entity_id,
        target_entity_id=payload.target_entity_id,
        relationship_type=payload.relationship_type,
        weight=payload.weight,
        confidence=payload.confidence,
        properties=payload.properties,
        valid_from=payload.valid_from,
        valid_to=payload.valid_to,
        is_current=payload.is_current,
        source=payload.source,
        source_url=payload.source_url,
        extraction_method=payload.extraction_method,
        extracted_at=payload.extracted_at or datetime.utcnow(),
    )
    db.add(relationship)
    db.commit()
    db.refresh(relationship)
    return relationship


def get_relationship(db: Session, relationship_id: int) -> KnowledgeRelationship:
    """Get a knowledge relationship by ID."""
    return _get_relationship_or_404(db, relationship_id)


def list_relationships(
    db: Session,
    source_entity_id: Optional[int] = None,
    target_entity_id: Optional[int] = None,
    relationship_type: Optional[RelationshipType] = None,
    is_current: bool = True,
    limit: int = 100,
    offset: int = 0,
) -> list[KnowledgeRelationship]:
    """List knowledge relationships with filters."""
    query = db.query(KnowledgeRelationship)

    if source_entity_id:
        query = query.filter(KnowledgeRelationship.source_entity_id == source_entity_id)

    if target_entity_id:
        query = query.filter(KnowledgeRelationship.target_entity_id == target_entity_id)

    if relationship_type:
        query = query.filter(KnowledgeRelationship.relationship_type == relationship_type)

    if is_current is not None:
        query = query.filter(KnowledgeRelationship.is_current == is_current)

    return query.order_by(KnowledgeRelationship.created_at.desc()).limit(limit).offset(offset).all()


def update_relationship(
    db: Session,
    relationship_id: int,
    payload: KnowledgeRelationshipUpdate,
) -> KnowledgeRelationship:
    """Update a knowledge relationship."""
    relationship = _get_relationship_or_404(db, relationship_id)

    update_data = payload.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(relationship, field, value)

    # If marking as verified, set verification timestamp
    if payload.verified_by_user is True and not relationship.verified_by_user:
        relationship.verified_at = datetime.utcnow()

    db.add(relationship)
    db.commit()
    db.refresh(relationship)
    return relationship


def delete_relationship(db: Session, relationship_id: int) -> None:
    """Delete a knowledge relationship."""
    relationship = _get_relationship_or_404(db, relationship_id)
    db.delete(relationship)
    db.commit()


def get_outgoing_relationships(db: Session, entity_id: int, relationship_type: Optional[RelationshipType] = None) -> list[KnowledgeRelationship]:
    """Get all outgoing relationships from an entity."""
    query = db.query(KnowledgeRelationship).filter(
        KnowledgeRelationship.source_entity_id == entity_id,
        KnowledgeRelationship.is_current == True,
    )
    if relationship_type:
        query = query.filter(KnowledgeRelationship.relationship_type == relationship_type)
    return query.all()


def get_incoming_relationships(db: Session, entity_id: int, relationship_type: Optional[RelationshipType] = None) -> list[KnowledgeRelationship]:
    """Get all incoming relationships to an entity."""
    query = db.query(KnowledgeRelationship).filter(
        KnowledgeRelationship.target_entity_id == entity_id,
        KnowledgeRelationship.is_current == True,
    )
    if relationship_type:
        query = query.filter(KnowledgeRelationship.relationship_type == relationship_type)
    return query.all()


def traverse_graph(
    db: Session,
    start_entity_id: int,
    relationship_types: Optional[list[RelationshipType]] = None,
    max_depth: int = 2,
    direction: str = "both",  # "outgoing", "incoming", "both"
) -> dict[str, Any]:
    """Traverse the knowledge graph from a starting entity."""
    visited = set()
    nodes = {}
    edges = []

    def _traverse(entity_id: int, depth: int, path: list[int]):
        if depth > max_depth or entity_id in visited:
            return
        visited.add(entity_id)

        entity = db.get(KnowledgeEntity, entity_id)
        if entity:
            nodes[entity_id] = {
                "id": entity.id,
                "entity_id": entity.entity_id,
                "name": entity.name,
                "entity_type": entity.entity_type.value,
                "depth": depth,
            }

        # Get outgoing relationships
        if direction in ("outgoing", "both"):
            rels = get_outgoing_relationships(db, entity_id)
            for rel in rels:
                if relationship_types and rel.relationship_type not in relationship_types:
                    continue
                edges.append({
                    "source": rel.source_entity_id,
                    "target": rel.target_entity_id,
                    "type": rel.relationship_type.value,
                    "weight": rel.weight,
                })
                _traverse(rel.target_entity_id, depth + 1, path + [entity_id])

        # Get incoming relationships
        if direction in ("incoming", "both"):
            rels = get_incoming_relationships(db, entity_id)
            for rel in rels:
                if relationship_types and rel.relationship_type not in relationship_types:
                    continue
                edges.append({
                    "source": rel.source_entity_id,
                    "target": rel.target_entity_id,
                    "type": rel.relationship_type.value,
                    "weight": rel.weight,
                })
                _traverse(rel.source_entity_id, depth + 1, path + [entity_id])

    _traverse(start_entity_id, 0, [])
    return {"nodes": list(nodes.values()), "edges": edges}


def find_path(
    db: Session,
    from_entity_id: int,
    to_entity_id: int,
    relationship_types: Optional[list[RelationshipType]] = None,
    max_depth: int = 5,
) -> list[dict[str, Any]] | None:
    """Find shortest path between two entities using BFS."""
    from collections import deque

    queue = deque([(from_entity_id, [])])
    visited = {from_entity_id}

    while queue:
        current_id, path = queue.popleft()

        if current_id == to_entity_id:
            return path

        if len(path) >= max_depth:
            continue

        # Get neighbors
        neighbors = []
        if relationship_types is None:
            # Both directions
            outgoing = get_outgoing_relationships(db, current_id)
            incoming = get_incoming_relationships(db, current_id)
            for rel in outgoing:
                neighbors.append((rel.target_entity_id, rel))
            for rel in incoming:
                neighbors.append((rel.source_entity_id, rel))
        else:
            for rel_type in relationship_types:
                outgoing = get_outgoing_relationships(db, current_id, rel_type)
                incoming = get_incoming_relationships(db, current_id, rel_type)
                for rel in outgoing:
                    neighbors.append((rel.target_entity_id, rel))
                for rel in incoming:
                    neighbors.append((rel.source_entity_id, rel))

        for neighbor_id, rel in neighbors:
            if neighbor_id not in visited:
                visited.add(neighbor_id)
                new_path = path + [{
                    "source": rel.source_entity_id,
                    "target": rel.target_entity_id,
                    "type": rel.relationship_type.value,
                    "weight": rel.weight,
                }]
                queue.append((neighbor_id, new_path))

    return None


# ============================================================================
# SkillGap CRUD & Analysis
# ============================================================================

def create_skill_gap(db: Session, user_id: int, payload: SkillGapCreate) -> SkillGap:
    """Create a new skill gap analysis."""
    # Verify target entity exists
    target = db.get(KnowledgeEntity, payload.target_entity_id)
    if not target:
        raise HTTPException(status_code=404, detail="Target entity not found")

    gap = SkillGap(
        user_id=user_id,
        target_entity_id=payload.target_entity_id,
        target_type=payload.target_type,
        missing_skills=payload.missing_skills,
        partial_skills=payload.partial_skills,
        matching_skills=payload.matching_skills,
        overall_match_score=payload.overall_match_score,
        skills_match_score=payload.skills_match_score,
        experience_match_score=payload.experience_match_score,
        education_match_score=payload.education_match_score,
        learning_priority=payload.learning_priority,
        estimated_learning_time=payload.estimated_learning_time,
        suggested_resources=payload.suggested_resources,
        status=payload.status,
    )
    db.add(gap)
    db.commit()
    db.refresh(gap)
    return gap


def get_skill_gap(db: Session, gap_id: int, user_id: int) -> SkillGap:
    """Get a skill gap by ID."""
    gap = db.query(SkillGap).filter(SkillGap.id == gap_id, SkillGap.user_id == user_id).first()
    if not gap:
        raise HTTPException(status_code=404, detail="Skill gap not found")
    return gap


def list_skill_gaps(
    db: Session,
    user_id: int,
    target_type: Optional[str] = None,
    status: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
) -> list[SkillGap]:
    """List skill gaps for a user."""
    query = db.query(SkillGap).filter(SkillGap.user_id == user_id)

    if target_type:
        query = query.filter(SkillGap.target_type == target_type)

    if status:
        query = query.filter(SkillGap.status == status)

    return query.order_by(SkillGap.created_at.desc()).limit(limit).offset(offset).all()


def update_skill_gap(db: Session, gap_id: int, user_id: int, payload: SkillGapUpdate) -> SkillGap:
    """Update a skill gap."""
    gap = get_skill_gap(db, gap_id, user_id)

    update_data = payload.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(gap, field, value)

    # Set timestamps for status changes
    if payload.status == "in_progress" and not gap.acknowledged_at:
        gap.acknowledged_at = datetime.utcnow()
    elif payload.status == "closed" and not gap.closed_at:
        gap.closed_at = datetime.utcnow()

    db.add(gap)
    db.commit()
    db.refresh(gap)
    return gap


def delete_skill_gap(db: Session, gap_id: int, user_id: int) -> None:
    """Delete a skill gap."""
    gap = get_skill_gap(db, gap_id, user_id)
    db.delete(gap)
    db.commit()


def analyze_skill_gap(
    db: Session,
    user_id: int,
    target_entity_id: int,
    target_type: str,  # "role" or "company"
    user_skills: Optional[list[dict[str, Any]]] = None,
) -> SkillGap:
    """Analyze skill gap between user and target role/company."""
    target = _get_entity_or_404(db, target_entity_id)

    # Get user's skills from profile
    profile = db.query(UserKnowledgeProfile).filter(UserKnowledgeProfile.user_id == user_id).first()
    user_skill_ids = profile.skill_entity_ids if profile else []

    # Get target's required skills
    if target_type == "role":
        # Get skills required for this role via relationships
        required_rels = db.query(KnowledgeRelationship).filter(
            KnowledgeRelationship.target_entity_id == target_entity_id,
            KnowledgeRelationship.relationship_type == RelationshipType.REQUIRES_SKILL,
            KnowledgeRelationship.is_current == True,
        ).all()
    elif target_type == "company":
        # Get skills commonly required by this company (via job postings)
        required_rels = db.query(KnowledgeRelationship).filter(
            KnowledgeRelationship.source_entity_id == target_entity_id,
            KnowledgeRelationship.relationship_type == RelationshipType.HIRING_FOR,
            KnowledgeRelationship.is_current == True,
        ).all()
        # Then get skills for those roles
        role_ids = [r.target_entity_id for r in required_rels]
        required_rels = db.query(KnowledgeRelationship).filter(
            KnowledgeRelationship.source_entity_id.in_(role_ids),
            KnowledgeRelationship.relationship_type == RelationshipType.REQUIRES_SKILL,
            KnowledgeRelationship.is_current == True,
        ).all()
    else:
        required_rels = []

    required_skill_ids = [r.source_entity_id for r in required_rels]

    # Get skill details
    required_skills = db.query(KnowledgeEntity).filter(
        KnowledgeEntity.id.in_(required_skill_ids)
    ).all() if required_skill_ids else []

    user_skill_entities = db.query(KnowledgeEntity).filter(
        KnowledgeEntity.id.in_(user_skill_ids)
    ).all() if user_skill_ids else []

    user_skill_names = {s.name.lower() for s in user_skill_entities}

    # Categorize skills
    missing_skills = []
    partial_skills = []
    matching_skills = []

    for req_skill in required_skills:
        skill_name_lower = req_skill.name.lower()
        importance = 1.0  # Could be enhanced with weight from relationship

        if skill_name_lower in user_skill_names:
            matching_skills.append({
                "skill_id": req_skill.id,
                "skill_name": req_skill.name,
                "importance": importance,
                "current_level": "proficient",
                "required_level": "proficient",
            })
        else:
            missing_skills.append({
                "skill_id": req_skill.id,
                "skill_name": req_skill.name,
                "importance": importance,
                "current_level": "none",
                "required_level": "proficient",
            })

    # Calculate scores
    total_required = len(required_skills)
    matched = len(matching_skills)
    overall_match_score = (matched / total_required * 100) if total_required > 0 else 100

    # Generate learning priority (sort by importance)
    learning_priority = sorted(
        missing_skills + partial_skills,
        key=lambda x: x.get("importance", 0),
        reverse=True,
    )

    # Estimate learning time (simplified)
    estimated_learning_time = {}
    for skill in learning_priority:
        # Base estimate: 4 weeks per skill, adjusted by difficulty if available
        estimated_learning_time[str(skill["skill_id"])] = 4

    # Create skill gap record
    gap = SkillGap(
        user_id=user_id,
        target_entity_id=target_entity_id,
        target_type=target_type,
        missing_skills=missing_skills,
        partial_skills=partial_skills,
        matching_skills=matching_skills,
        overall_match_score=overall_match_score,
        skills_match_score=overall_match_score,
        learning_priority=learning_priority,
        estimated_learning_time=estimated_learning_time,
        status="identified",
    )
    db.add(gap)
    db.commit()
    db.refresh(gap)
    return gap


# ============================================================================
# CareerPath CRUD
# ============================================================================

def create_career_path(db: Session, payload: CareerPathCreate) -> CareerPath:
    """Create a new career path."""
    # Verify from and to roles exist
    from_role = db.get(KnowledgeEntity, payload.from_role_id)
    to_role = db.get(KnowledgeEntity, payload.to_role_id)
    if not from_role or not to_role:
        raise HTTPException(status_code=404, detail="From or to role not found")

    if from_role.entity_type != EntityType.ROLE or to_role.entity_type != EntityType.ROLE:
        raise HTTPException(status_code=400, detail="Both entities must be of type ROLE")

    # Check for duplicate
    existing = db.query(CareerPath).filter(
        CareerPath.from_role_id == payload.from_role_id,
        CareerPath.to_role_id == payload.to_role_id,
    ).first()
    if existing:
        raise HTTPException(status_code=409, detail="Career path already exists")

    path = CareerPath(
        path_id=_generate_path_id(),
        from_role_id=payload.from_role_id,
        to_role_id=payload.to_role_id,
        typical_duration_months=payload.typical_duration_months,
        difficulty=payload.difficulty,
        commonality=payload.commonality,
        intermediate_roles=payload.intermediate_roles,
        required_skills=payload.required_skills,
        recommended_certifications=payload.recommended_certifications,
        recommended_experiences=payload.recommended_experiences,
        success_rate=payload.success_rate,
        avg_salary_increase_pct=payload.avg_salary_increase_pct,
        source=payload.source,
        sample_size=payload.sample_size,
    )
    db.add(path)
    db.commit()
    db.refresh(path)
    return path


def get_career_path(db: Session, path_id: int) -> CareerPath:
    """Get a career path by ID."""
    path = db.get(CareerPath, path_id)
    if not path:
        raise HTTPException(status_code=404, detail="Career path not found")
    return path


def get_career_path_by_roles(db: Session, from_role_id: int, to_role_id: int) -> Optional[CareerPath]:
    """Get a career path by from/to role IDs."""
    return db.query(CareerPath).filter(
        CareerPath.from_role_id == from_role_id,
        CareerPath.to_role_id == to_role_id,
    ).first()


def list_career_paths(
    db: Session,
    from_role_id: Optional[int] = None,
    to_role_id: Optional[int] = None,
    difficulty: Optional[str] = None,
    min_commonality: float = 0.0,
    limit: int = 50,
    offset: int = 0,
) -> list[CareerPath]:
    """List career paths with filters."""
    query = db.query(CareerPath)

    if from_role_id:
        query = query.filter(CareerPath.from_role_id == from_role_id)

    if to_role_id:
        query = query.filter(CareerPath.to_role_id == to_role_id)

    if difficulty:
        query = query.filter(CareerPath.difficulty == difficulty)

    if min_commonality > 0:
        query = query.filter(CareerPath.commonality >= min_commonality)

    return query.order_by(CareerPath.commonality.desc()).limit(limit).offset(offset).all()


def update_career_path(db: Session, path_id: int, payload: CareerPathUpdate) -> CareerPath:
    """Update a career path."""
    path = get_career_path(db, path_id)

    update_data = payload.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(path, field, value)

    db.add(path)
    db.commit()
    db.refresh(path)
    return path


def delete_career_path(db: Session, path_id: int) -> None:
    """Delete a career path."""
    path = get_career_path(db, path_id)
    db.delete(path)
    db.commit()


def recommend_career_paths(
    db: Session,
    user_id: int,
    current_role_id: Optional[int] = None,
    target_role_id: Optional[int] = None,
    limit: int = 10,
) -> list[CareerPath]:
    """Recommend career paths for a user."""
    # Get user's current role from profile
    profile = db.query(UserKnowledgeProfile).filter(UserKnowledgeProfile.user_id == user_id).first()

    if current_role_id is None and profile and profile.role_entity_ids:
        current_role_id = profile.role_entity_ids[-1]  # Most recent role

    if current_role_id is None:
        return []

    # Find paths from current role
    query = db.query(CareerPath).filter(CareerPath.from_role_id == current_role_id)

    if target_role_id:
        query = query.filter(CareerPath.to_role_id == target_role_id)

    # Order by commonality and success rate
    paths = query.order_by(
        CareerPath.commonality.desc(),
        CareerPath.success_rate.desc().nulls_last(),
    ).limit(limit).all()

    return paths


def find_career_progression(
    db: Session,
    from_role_id: int,
    to_role_id: int,
    max_steps: int = 5,
) -> list[CareerPath]:
    """Find multi-step career progression path."""
    # BFS to find path
    from collections import deque

    queue = deque([(from_role_id, [])])
    visited = {from_role_id}

    while queue:
        current_role, path = queue.popleft()

        if current_role == to_role_id:
            return path

        if len(path) >= max_steps:
            continue

        # Get next possible roles
        next_paths = db.query(CareerPath).filter(CareerPath.from_role_id == current_role).all()

        for cp in next_paths:
            if cp.to_role_id not in visited:
                visited.add(cp.to_role_id)
                queue.append((cp.to_role_id, path + [cp]))

    return []


# ============================================================================
# LearningResource CRUD
# ============================================================================

def create_learning_resource(db: Session, payload: LearningResourceCreate) -> LearningResource:
    """Create a new learning resource."""
    # Check for duplicate resource_id
    existing = db.query(LearningResource).filter(LearningResource.resource_id == payload.resource_id).first()
    if existing:
        raise HTTPException(status_code=409, detail=f"Resource with ID {payload.resource_id} already exists")

    resource = LearningResource(
        resource_id=payload.resource_id or _generate_resource_id(),
        title=payload.title,
        description=payload.description,
        url=payload.url,
        provider=payload.provider,
        format=payload.format,
        duration_hours=payload.duration_hours,
        difficulty=payload.difficulty,
        language=payload.language,
        prerequisites=payload.prerequisites,
        skill_ids=payload.skill_ids,
        rating=payload.rating,
        review_count=payload.review_count,
        completion_rate=payload.completion_rate,
        cost=payload.cost,
        currency=payload.currency,
        tags=payload.tags,
        is_active=payload.is_active,
    )
    db.add(resource)
    db.commit()
    db.refresh(resource)
    return resource


def get_learning_resource(db: Session, resource_id: int) -> LearningResource:
    """Get a learning resource by ID."""
    resource = db.get(LearningResource, resource_id)
    if not resource:
        raise HTTPException(status_code=404, detail="Learning resource not found")
    return resource


def get_learning_resource_by_resource_id(db: Session, resource_id: str) -> Optional[LearningResource]:
    """Get a learning resource by resource_id (UUID)."""
    return db.query(LearningResource).filter(LearningResource.resource_id == resource_id).first()


def list_learning_resources(
    db: Session,
    skill_id: Optional[int] = None,
    provider: Optional[str] = None,
    format: Optional[str] = None,
    difficulty: Optional[str] = None,
    is_active: bool = True,
    max_cost: Optional[float] = None,
    limit: int = 50,
    offset: int = 0,
) -> list[LearningResource]:
    """List learning resources with filters."""
    query = db.query(LearningResource)

    if skill_id:
        # Filter by skill_id in skill_ids JSON array
        query = query.filter(LearningResource.skill_ids.contains([skill_id]))

    if provider:
        query = query.filter(LearningResource.provider == provider)

    if format:
        query = query.filter(LearningResource.format == format)

    if difficulty:
        query = query.filter(LearningResource.difficulty == difficulty)

    if is_active is not None:
        query = query.filter(LearningResource.is_active.is_(is_active))

    if max_cost is not None:
        query = query.filter(
            or_(
                LearningResource.cost.is_(None),
                LearningResource.cost <= max_cost,
            )
        )

    return query.order_by(LearningResource.rating.desc().nulls_last()).limit(limit).offset(offset).all()


def update_learning_resource(db: Session, resource_id: int, payload: LearningResourceUpdate) -> LearningResource:
    """Update a learning resource."""
    resource = get_learning_resource(db, resource_id)

    update_data = payload.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(resource, field, value)

    db.add(resource)
    db.commit()
    db.refresh(resource)
    return resource


def delete_learning_resource(db: Session, resource_id: int) -> None:
    """Delete a learning resource."""
    resource = get_learning_resource(db, resource_id)
    db.delete(resource)
    db.commit()


def recommend_learning_resources(
    db: Session,
    skill_ids: list[int],
    user_id: Optional[int] = None,
    max_results_per_skill: int = 3,
    preferred_format: Optional[str] = None,
    max_cost: Optional[float] = None,
) -> dict[int, list[LearningResource]]:
    """Recommend learning resources for a list of skill IDs."""
    recommendations = {}

    for skill_id in skill_ids:
        query = db.query(LearningResource).filter(
            LearningResource.skill_ids.contains([skill_id]),
            LearningResource.is_active.is_(True),
        )

        if preferred_format:
            query = query.filter(LearningResource.format == preferred_format)

        if max_cost is not None:
            query = query.filter(
                or_(
                    LearningResource.cost.is_(None),
                    LearningResource.cost <= max_cost,
                )
            )

        resources = query.order_by(
            LearningResource.rating.desc().nulls_last(),
            LearningResource.review_count.desc(),
        ).limit(max_results_per_skill).all()

        recommendations[skill_id] = resources

    return recommendations


# ============================================================================
# GraphAnalytics CRUD
# ============================================================================

def upsert_graph_analytics(db: Session, payload: GraphAnalyticsBase) -> GraphAnalytics:
    """Insert or update graph analytics for an entity."""
    analytics = db.query(GraphAnalytics).filter(
        GraphAnalytics.entity_id == payload.entity_id,
        GraphAnalytics.metric_name == payload.metric_name,
        GraphAnalytics.version == payload.version,
    ).first()

    if analytics:
        analytics.metric_value = payload.metric_value
        analytics.computed_at = datetime.utcnow()
    else:
        analytics = GraphAnalytics(
            entity_id=payload.entity_id,
            metric_name=payload.metric_name,
            metric_value=payload.metric_value,
            version=payload.version,
        )
        db.add(analytics)

    db.commit()
    db.refresh(analytics)
    return analytics


def get_graph_analytics(
    db: Session,
    entity_id: int,
    metric_name: Optional[str] = None,
    version: str = "1.0",
) -> list[GraphAnalytics]:
    """Get graph analytics for an entity."""
    query = db.query(GraphAnalytics).filter(
        GraphAnalytics.entity_id == entity_id,
        GraphAnalytics.version == version,
    )

    if metric_name:
        query = query.filter(GraphAnalytics.metric_name == metric_name)

    return query.all()


def get_top_entities_by_metric(
    db: Session,
    metric_name: str,
    entity_type: Optional[EntityType] = None,
    limit: int = 10,
    version: str = "1.0",
) -> list[tuple[KnowledgeEntity, float]]:
    """Get top entities by a specific metric."""
    query = db.query(GraphAnalytics, KnowledgeEntity).join(
        KnowledgeEntity, GraphAnalytics.entity_id == KnowledgeEntity.id
    ).filter(
        GraphAnalytics.metric_name == metric_name,
        GraphAnalytics.version == version,
    )

    if entity_type:
        query = query.filter(KnowledgeEntity.entity_type == entity_type)

    results = query.order_by(GraphAnalytics.metric_value.desc()).limit(limit).all()
    return [(entity, metric.metric_value) for metric, entity in results]


# ============================================================================
# UserKnowledgeProfile CRUD
# ============================================================================

def get_user_profile(db: Session, user_id: int) -> Optional[UserKnowledgeProfile]:
    """Get user's knowledge profile."""
    return db.query(UserKnowledgeProfile).filter(UserKnowledgeProfile.user_id == user_id).first()


def create_or_update_user_profile(
    db: Session,
    user_id: int,
    payload: UserKnowledgeProfileCreate | UserKnowledgeProfileUpdate,
) -> UserKnowledgeProfile:
    """Create or update user's knowledge profile."""
    profile = db.query(UserKnowledgeProfile).filter(UserKnowledgeProfile.user_id == user_id).first()

    if profile:
        update_data = payload.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(profile, field, value)
    else:
        profile = UserKnowledgeProfile(
            user_id=user_id,
            **payload.model_dump(exclude_unset=True),
        )
        db.add(profile)

    db.commit()
    db.refresh(profile)
    return profile


def add_skill_to_profile(db: Session, user_id: int, skill_entity_id: int) -> UserKnowledgeProfile:
    """Add a skill to user's profile."""
    profile = get_user_profile(db, user_id)
    if not profile:
        profile = UserKnowledgeProfile(user_id=user_id, skill_entity_ids=[])
        db.add(profile)

    skill_ids = set(profile.skill_entity_ids or [])
    skill_ids.add(skill_entity_id)
    profile.skill_entity_ids = list(skill_ids)

    db.commit()
    db.refresh(profile)
    return profile


def remove_skill_from_profile(db: Session, user_id: int, skill_entity_id: int) -> UserKnowledgeProfile:
    """Remove a skill from user's profile."""
    profile = get_user_profile(db, user_id)
    if not profile:
        raise HTTPException(status_code=404, detail="User profile not found")

    skill_ids = set(profile.skill_entity_ids or [])
    skill_ids.discard(skill_entity_id)
    profile.skill_entity_ids = list(skill_ids)

    db.commit()
    db.refresh(profile)
    return profile


def add_target_role(db: Session, user_id: int, role_entity_id: int) -> UserKnowledgeProfile:
    """Add a target role to user's profile."""
    profile = get_user_profile(db, user_id)
    if not profile:
        profile = UserKnowledgeProfile(user_id=user_id, target_role_entity_ids=[])
        db.add(profile)

    role_ids = set(profile.target_role_entity_ids or [])
    role_ids.add(role_entity_id)
    profile.target_role_entity_ids = list(role_ids)

    db.commit()
    db.refresh(profile)
    return profile


def add_learning_goal(db: Session, user_id: int, skill_entity_id: int) -> UserKnowledgeProfile:
    """Add a learning goal (skill to learn) to user's profile."""
    profile = get_user_profile(db, user_id)
    if not profile:
        profile = UserKnowledgeProfile(user_id=user_id, learning_skill_entity_ids=[])
        db.add(profile)

    skill_ids = set(profile.learning_skill_entity_ids or [])
    skill_ids.add(skill_entity_id)
    profile.learning_skill_entity_ids = list(skill_ids)

    db.commit()
    db.refresh(profile)
    return profile


# ============================================================================
# Graph Analytics Computation
# ============================================================================

def compute_pagerank(db: Session, damping: float = 0.85, iterations: int = 100) -> dict[int, float]:
    """Compute PageRank for all entities in the graph."""
    # Get all active entities
    entities = db.query(KnowledgeEntity).filter(KnowledgeEntity.active.is_(True)).all()
    entity_ids = [e.id for e in entities]

    if not entity_ids:
        return {}

    # Get all current relationships
    relationships = db.query(KnowledgeRelationship).filter(
        KnowledgeRelationship.is_current.is_(True),
        KnowledgeRelationship.source_entity_id.in_(entity_ids),
        KnowledgeRelationship.target_entity_id.in_(entity_ids),
    ).all()

    # Build adjacency list
    outlinks = {eid: [] for eid in entity_ids}
    for rel in relationships:
        outlinks[rel.source_entity_id].append(rel.target_entity_id)

    # Initialize PageRank
    n = len(entity_ids)
    pagerank = {eid: 1.0 / n for eid in entity_ids}

    # Power iteration
    for _ in range(iterations):
        new_pagerank = {}
        for eid in entity_ids:
            rank_sum = 0.0
            # Find entities that link to this one
            for source_id, targets in outlinks.items():
                if eid in targets:
                    rank_sum += pagerank[source_id] / len(targets) if targets else 0
            new_pagerank[eid] = (1 - damping) / n + damping * rank_sum
        pagerank = new_pagerank

    return pagerank


def compute_degree_centrality(db: Session) -> dict[int, float]:
    """Compute degree centrality for all entities."""
    entities = db.query(KnowledgeEntity).filter(KnowledgeEntity.active.is_(True)).all()
    entity_ids = [e.id for e in entities]

    if not entity_ids:
        return {}

    relationships = db.query(KnowledgeRelationship).filter(
        KnowledgeRelationship.is_current.is_(True),
        KnowledgeRelationship.source_entity_id.in_(entity_ids),
        KnowledgeRelationship.target_entity_id.in_(entity_ids),
    ).all()

    n = len(entity_ids)
    max_degree = n - 1 if n > 1 else 1

    degree_counts = {eid: 0 for eid in entity_ids}
    for rel in relationships:
        degree_counts[rel.source_entity_id] += 1
        degree_counts[rel.target_entity_id] += 1

    return {eid: count / max_degree for eid, count in degree_counts.items()}


def compute_betweenness_centrality(db: Session, sample_size: Optional[int] = None) -> dict[int, float]:
    """Compute betweenness centrality (approximation for large graphs)."""
    entities = db.query(KnowledgeEntity).filter(KnowledgeEntity.active.is_(True)).all()
    entity_ids = [e.id for e in entities]

    if not entity_ids:
        return {}

    relationships = db.query(KnowledgeRelationship).filter(
        KnowledgeRelationship.is_current.is_(True),
        KnowledgeRelationship.source_entity_id.in_(entity_ids),
        KnowledgeRelationship.target_entity_id.in_(entity_ids),
    ).all()

    # Build adjacency
    adj = {eid: [] for eid in entity_ids}
    for rel in relationships:
        adj[rel.source_entity_id].append(rel.target_entity_id)
        adj[rel.target_entity_id].append(rel.source_entity_id)

    # Sample nodes for approximation
    import random
    if sample_size and sample_size < len(entity_ids):
        sources = random.sample(entity_ids, sample_size)
    else:
        sources = entity_ids

    betweenness = {eid: 0.0 for eid in entity_ids}

    for s in sources:
        # BFS from s
        stack = []
        pred = {eid: [] for eid in entity_ids}
        sigma = {eid: 0 for eid in entity_ids}
        dist = {eid: -1 for eid in entity_ids}

        sigma[s] = 1
        dist[s] = 0
        queue = [s]

        while queue:
            v = queue.pop(0)
            stack.append(v)
            for w in adj[v]:
                if dist[w] < 0:
                    queue.append(w)
                    dist[w] = dist[v] + 1
                if dist[w] == dist[v] + 1:
                    sigma[w] += sigma[v]
                    pred[w].append(v)

        # Accumulate dependencies
        delta = {eid: 0.0 for eid in entity_ids}
        while stack:
            w = stack.pop()
            for v in pred[w]:
                delta[v] += (sigma[v] / sigma[w]) * (1 + delta[w])
            if w != s:
                betweenness[w] += delta[w]

    # Normalize
    n = len(entity_ids)
    if n > 2:
        scale = 1 / ((n - 1) * (n - 2))
        betweenness = {eid: val * scale for eid, val in betweenness.items()}

    return betweenness


def detect_communities(db: Session, resolution: float = 1.0) -> dict[int, int]:
    """Detect communities using Louvain method (simplified)."""
    # This is a placeholder - real implementation would use python-louvain or networkx
    entities = db.query(KnowledgeEntity).filter(KnowledgeEntity.active.is_(True)).all()
    entity_ids = [e.id for e in entities]

    if not entity_ids:
        return {}

    # Simple community assignment based on entity type for now
    communities = {}
    for entity in entities:
        # Assign community based on entity type
        type_communities = {
            EntityType.SKILL: 1,
            EntityType.ROLE: 2,
            EntityType.COMPANY: 3,
            EntityType.TECHNOLOGY: 4,
            EntityType.INDUSTRY: 5,
        }
        communities[entity.id] = type_communities.get(entity.entity_type, 0)

    return communities


def update_all_graph_metrics(db: Session) -> dict[str, int]:
    """Update all graph analytics metrics for all entities."""
    results = {"pagerank": 0, "degree_centrality": 0, "betweenness_centrality": 0, "communities": 0}

    # Compute PageRank
    pagerank = compute_pagerank(db)
    for entity_id, value in pagerank.items():
        upsert_graph_analytics(db, GraphAnalyticsBase(
            entity_id=entity_id,
            metric_name="pagerank",
            metric_value=value,
        ))
        # Also update entity directly
        entity = db.get(KnowledgeEntity, entity_id)
        if entity:
            entity.pagerank = value
        results["pagerank"] += 1

    # Compute degree centrality
    degree = compute_degree_centrality(db)
    for entity_id, value in degree.items():
        upsert_graph_analytics(db, GraphAnalyticsBase(
            entity_id=entity_id,
            metric_name="degree_centrality",
            metric_value=value,
        ))
        entity = db.get(KnowledgeEntity, entity_id)
        if entity:
            entity.degree_centrality = value
        results["degree_centrality"] += 1

    # Compute betweenness centrality
    betweenness = compute_betweenness_centrality(db)
    for entity_id, value in betweenness.items():
        upsert_graph_analytics(db, GraphAnalyticsBase(
            entity_id=entity_id,
            metric_name="betweenness_centrality",
            metric_value=value,
        ))
        entity = db.get(KnowledgeEntity, entity_id)
        if entity:
            entity.betweenness_centrality = value
        results["betweenness_centrality"] += 1

    # Detect communities
    communities = detect_communities(db)
    for entity_id, community_id in communities.items():
        upsert_graph_analytics(db, GraphAnalyticsBase(
            entity_id=entity_id,
            metric_name="community",
            metric_value=float(community_id),
        ))
        entity = db.get(KnowledgeEntity, entity_id)
        if entity:
            entity.community_id = community_id
        results["communities"] += 1

    db.commit()
    return results