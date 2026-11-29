"""Knowledge Graph models for career intelligence, skill mapping, and entity relationships."""
import enum
from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, JSON, Text, Boolean, Float, Enum as SQLEnum, LargeBinary, UniqueConstraint, Index
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship

from app.core.database import Base


class EntityType(str, enum.Enum):
    COMPANY = "company"
    ROLE = "role"
    SKILL = "skill"
    PERSON = "person"
    JOB = "job"
    APPLICATION = "application"
    INTERVIEW = "interview"
    SCHOOL = "school"
    CERTIFICATION = "certification"
    TECHNOLOGY = "technology"
    INDUSTRY = "industry"
    LOCATION = "location"
    PROJECT = "project"
    PUBLICATION = "publication"
    EVENT = "event"


class RelationshipType(str, enum.Enum):
    # Company relationships
    COMPETES_WITH = "competes_with"
    PARTNERS_WITH = "partners_with"
    ACQUIRED = "acquired"
    SUBSIDIARY_OF = "subsidiary_of"
    INVESTOR_IN = "investor_in"

    # Role relationships
    REPORTS_TO = "reports_to"
    MANAGES = "manages"
    PEER_OF = "peer_of"
    MENTORS = "mentors"
    COLLABORATES_WITH = "collaborates_with"

    # Skill relationships
    REQUIRES = "requires"
    RELATED_TO = "related_to"
    PREREQUISITE_FOR = "prerequisite_for"
    ALTERNATIVE_TO = "alternative_to"
    SUBCATEGORY_OF = "subcategory_of"

    # Person/Role/Company
    WORKS_AT = "works_at"
    WORKED_AT = "worked_at"
    HIRING_FOR = "hiring_for"
    RECRUITS_FOR = "recruits_for"
    INTERVIEWED_AT = "interviewed_at"
    APPLIED_TO = "applied_to"

    # Person/Skill
    HAS_SKILL = "has_skill"
    WANTS_SKILL = "wants_skill"
    TEACHES = "teaches"
    CERTIFIED_IN = "certified_in"
    ENDORSES = "endorses"

    # Job/Role/Skill
    REQUIRES_SKILL = "requires_skill"
    PREFERENCES_SKILL = "prefers_skill"
    TEACHES_SKILL = "teaches_skill"

    # Company/Industry/Location
    IN_INDUSTRY = "in_industry"
    LOCATED_IN = "located_in"
    HIRING_IN = "hiring_in"

    # Application/Job/Person
    APPLIED_TO_JOB = "applied_to_job"
    INTERVIEWED_FOR = "interviewed_for"
    REJECTED_FROM = "rejected_from"
    OFFERED = "offered"
    ACCEPTED = "accepted"

    # Generic
    RELATED_TO_GENERIC = "related_to"
    SIMILAR_TO = "similar_to"
    INFLUENCES = "influences"


class EntityConfidence(str, enum.Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    VERIFIED = "verified"


class KnowledgeEntity(Base):
    """Entities in the career knowledge graph."""
    __tablename__ = "knowledge_entities"

    id = Column(Integer, primary_key=True, index=True)
    entity_id = Column(String, unique=True, index=True, nullable=False)  # UUID
    entity_type = Column(SQLEnum(EntityType), nullable=False, index=True)

    # Core attributes
    name = Column(String, nullable=False, index=True)
    display_name = Column(String, nullable=True)  # Formatted display name
    description = Column(Text, nullable=True)
    aliases = Column(JSON, nullable=True)  # Alternative names

    # Type-specific attributes (stored as JSON for flexibility)
    attributes = Column(JSON, nullable=True)  # Entity-type-specific fields

    # Examples by type:
    # COMPANY: {industry, size, headquarters, founded_year, website, linkedin, glassdoor_rating}
    # ROLE: {level, function, typical_skills, salary_range, career_path}
    # SKILL: {category, subcategory, difficulty, related_technologies, certifications}
    # PERSON: {current_role, current_company, years_experience, skills, education, location}
    # JOB: {title, company, location, salary, requirements, employment_type, remote_policy}
    # SCHOOL: {type, location, ranking, programs, notable_alumni}
    # CERTIFICATION: {issuer, validity_period, prerequisites, skills_covered}
    # TECHNOLOGY: {category, maturity, adoption_rate, related_skills, alternatives}

    # Confidence & provenance
    confidence = Column(SQLEnum(EntityConfidence), default=EntityConfidence.MEDIUM, index=True)
    source = Column(String, nullable=True)  # Source of entity (linkedin, resume, job_board, user_input, inference)
    source_url = Column(String, nullable=True)
    extracted_at = Column(DateTime(timezone=True), nullable=True)

    # Embedding for similarity search
    embedding = Column(LargeBinary, nullable=True)  # Vector embedding
    embedding_model = Column(String, nullable=True)
    embedding_updated_at = Column(DateTime(timezone=True), nullable=True)

    # Graph metrics
    degree_centrality = Column(Float, default=0.0)
    betweenness_centrality = Column(Float, default=0.0)
    pagerank = Column(Float, default=0.0)
    community_id = Column(Integer, nullable=True)

    # Status
    active = Column(Boolean, default=True)
    merged_into_id = Column(Integer, ForeignKey("knowledge_entities.id"), nullable=True)  # For deduplication
    merge_reason = Column(String, nullable=True)

    # User association
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)  # Null for global entities
    is_personal = Column(Boolean, default=False)  # User-specific entity

    # Metadata
    tags = Column(JSON, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # Relationships
    merged_into = relationship("KnowledgeEntity", remote_side=[id], backref="merged_entities")
    outgoing_relationships = relationship("KnowledgeRelationship", foreign_keys="KnowledgeRelationship.source_entity_id", back_populates="source_entity")
    incoming_relationships = relationship("KnowledgeRelationship", foreign_keys="KnowledgeRelationship.target_entity_id", back_populates="target_entity")

    __table_args__ = (
        Index('ix_knowledge_entity_type_name', 'entity_type', 'name'),
        Index('ix_knowledge_entity_user_type', 'user_id', 'entity_type'),
        Index('ix_knowledge_entity_active', 'active'),
    )


class KnowledgeRelationship(Base):
    """Relationships between entities in the knowledge graph."""
    __tablename__ = "knowledge_relationships"

    id = Column(Integer, primary_key=True, index=True)
    relationship_id = Column(String, unique=True, index=True, nullable=False)  # UUID

    # Entities
    source_entity_id = Column(Integer, ForeignKey("knowledge_entities.id"), index=True, nullable=False)
    target_entity_id = Column(Integer, ForeignKey("knowledge_entities.id"), index=True, nullable=False)

    # Relationship type
    relationship_type = Column(SQLEnum(RelationshipType), nullable=False, index=True)

    # Properties
    weight = Column(Float, default=1.0)  # Strength of relationship 0-1
    confidence = Column(SQLEnum(EntityConfidence), default=EntityConfidence.MEDIUM)
    properties = Column(JSON, nullable=True)  # Additional properties

    # Temporal
    valid_from = Column(DateTime(timezone=True), nullable=True)
    valid_to = Column(DateTime(timezone=True), nullable=True)  # Null = currently valid
    is_current = Column(Boolean, default=True, index=True)

    # Provenance
    source = Column(String, nullable=True)  # inferred, user_input, linkedin, resume, job_posting
    source_url = Column(String, nullable=True)
    extraction_method = Column(String, nullable=True)  # nlp, rule_based, user_confirmed, ml_model
    extracted_at = Column(DateTime(timezone=True), nullable=True)

    # Verification
    verified_by_user = Column(Boolean, default=False)
    verified_at = Column(DateTime(timezone=True), nullable=True)
    verification_notes = Column(Text, nullable=True)

    # Metadata
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # Relationships
    source_entity = relationship("KnowledgeEntity", foreign_keys=[source_entity_id], back_populates="outgoing_relationships")
    target_entity = relationship("KnowledgeEntity", foreign_keys=[target_entity_id], back_populates="incoming_relationships")

    __table_args__ = (
        UniqueConstraint('source_entity_id', 'target_entity_id', 'relationship_type', name='uq_knowledge_relationship_unique'),
        Index('ix_knowledge_relationship_type_current', 'relationship_type', 'is_current'),
        Index('ix_knowledge_relationship_source_type', 'source_entity_id', 'relationship_type'),
    )


class SkillGap(Base):
    """Identified skill gaps for a user relative to target roles/companies."""
    __tablename__ = "skill_gaps"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)

    # Target
    target_entity_id = Column(Integer, ForeignKey("knowledge_entities.id"), index=True, nullable=False)  # Role or Company
    target_type = Column(String, nullable=False)  # role, company

    # Gap details
    missing_skills = Column(JSON, nullable=False)  # List of {skill_id, skill_name, importance, current_level, required_level}
    partial_skills = Column(JSON, nullable=True)  # Skills user has but not at required level
    matching_skills = Column(JSON, nullable=True)  # Skills user has at required level

    # Scoring
    overall_match_score = Column(Float, nullable=False)  # 0-100
    skills_match_score = Column(Float, nullable=True)
    experience_match_score = Column(Float, nullable=True)
    education_match_score = Column(Float, nullable=True)

    # Recommendations
    learning_priority = Column(JSON, nullable=True)  # Ordered list of skills to learn
    estimated_learning_time = Column(JSON, nullable=True)  # {skill_id: weeks}
    suggested_resources = Column(JSON, nullable=True)  # {skill_id: [resource_urls]}

    # Status
    status = Column(String, default="identified")  # identified, in_progress, closed
    acknowledged_at = Column(DateTime(timezone=True), nullable=True)
    closed_at = Column(DateTime(timezone=True), nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    target_entity = relationship("KnowledgeEntity")


class CareerPath(Base):
    """Career progression paths between roles."""
    __tablename__ = "career_paths"

    id = Column(Integer, primary_key=True, index=True)
    path_id = Column(String, unique=True, index=True, nullable=False)  # UUID

    # Path definition
    from_role_id = Column(Integer, ForeignKey("knowledge_entities.id"), index=True, nullable=False)
    to_role_id = Column(Integer, ForeignKey("knowledge_entities.id"), index=True, nullable=False)

    # Path properties
    typical_duration_months = Column(Integer, nullable=True)
    difficulty = Column(String, nullable=True)  # easy, moderate, hard, very_hard
    commonality = Column(Float, default=0.0)  # How common this transition is 0-1

    # Required steps
    intermediate_roles = Column(JSON, nullable=True)  # List of role entity IDs
    required_skills = Column(JSON, nullable=True)  # Skills needed for transition
    recommended_certifications = Column(JSON, nullable=True)
    recommended_experiences = Column(JSON, nullable=True)  # Project types, responsibilities

    # Success indicators
    success_rate = Column(Float, nullable=True)  # Based on historical data
    avg_salary_increase_pct = Column(Float, nullable=True)

    # Source
    source = Column(String, default="inferred")  # inferred, linkedin_analysis, user_reported, industry_data
    sample_size = Column(Integer, nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    from_role = relationship("KnowledgeEntity", foreign_keys=[from_role_id])
    to_role = relationship("KnowledgeEntity", foreign_keys=[to_role_id])

    __table_args__ = (
        UniqueConstraint('from_role_id', 'to_role_id', name='uq_career_path_roles'),
    )


class LearningResource(Base):
    """Learning resources for skill acquisition."""
    __tablename__ = "learning_resources"

    id = Column(Integer, primary_key=True, index=True)
    resource_id = Column(String, unique=True, index=True, nullable=False)  # UUID

    # Resource info
    title = Column(String, nullable=False)
    description = Column(Text, nullable=True)
    url = Column(String, nullable=False)
    provider = Column(String, nullable=True)  # coursera, edx, udemy, pluralsight, youtube, book, documentation

    # Content
    format = Column(String, nullable=True)  # video, text, interactive, course, certification, book
    duration_hours = Column(Float, nullable=True)
    difficulty = Column(String, nullable=True)  # beginner, intermediate, advanced
    language = Column(String, default="en")
    prerequisites = Column(JSON, nullable=True)  # List of skill entity IDs

    # Skills covered
    skill_ids = Column(JSON, nullable=True)  # List of knowledge_entity IDs for skills

    # Quality
    rating = Column(Float, nullable=True)
    review_count = Column(Integer, default=0)
    completion_rate = Column(Float, nullable=True)
    cost = Column(Float, nullable=True)  # USD, null = free
    currency = Column(String, default="USD")

    # Metadata
    tags = Column(JSON, nullable=True)
    last_updated = Column(DateTime(timezone=True), nullable=True)
    is_active = Column(Boolean, default=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())


class GraphAnalytics(Base):
    """Precomputed graph analytics for performance."""
    __tablename__ = "graph_analytics"

    id = Column(Integer, primary_key=True, index=True)
    entity_id = Column(Integer, ForeignKey("knowledge_entities.id"), index=True, nullable=False)
    metric_name = Column(String, nullable=False, index=True)  # pagerank, centrality, community, etc.
    metric_value = Column(Float, nullable=False)
    computed_at = Column(DateTime(timezone=True), server_default=func.now())
    version = Column(String, default="1.0")

    __table_args__ = (
        UniqueConstraint('entity_id', 'metric_name', 'version', name='uq_graph_analytics_entity_metric'),
    )


class UserKnowledgeProfile(Base):
    """User's personal knowledge graph profile."""
    __tablename__ = "user_knowledge_profiles"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), unique=True, index=True, nullable=False)

    # User's entities
    skill_entity_ids = Column(JSON, nullable=True)  # Skills user has
    role_entity_ids = Column(JSON, nullable=True)  # Roles user has held
    company_entity_ids = Column(JSON, nullable=True)  # Companies user has worked at
    school_entity_ids = Column(JSON, nullable=True)
    certification_entity_ids = Column(JSON, nullable=True)
    project_entity_ids = Column(JSON, nullable=True)

    # Preferences
    target_role_entity_ids = Column(JSON, nullable=True)  # Aspirational roles
    target_company_entity_ids = Column(JSON, nullable=True)
    learning_skill_entity_ids = Column(JSON, nullable=True)  # Skills user wants to learn

    # Computed
    skill_vector = Column(LargeBinary, nullable=True)  # Embedding of user's skill profile
    last_computed_at = Column(DateTime(timezone=True), nullable=True)

    updated_at = Column(DateTime(timezone=True), onupdate=func.now())