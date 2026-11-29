"""Pydantic schemas for Knowledge Graph models."""
from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field
from enum import Enum

from app.models.knowledge_graph import EntityType, EntityConfidence, RelationshipType


class KnowledgeEntityBase(BaseModel):
    entity_id: str
    entity_type: EntityType
    name: str
    display_name: Optional[str] = None
    description: Optional[str] = None
    aliases: Optional[List[str]] = None
    attributes: Optional[Dict[str, Any]] = None
    confidence: EntityConfidence = EntityConfidence.MEDIUM
    source: Optional[str] = None
    source_url: Optional[str] = None
    extracted_at: Optional[datetime] = None
    embedding_model: Optional[str] = None
    tags: Optional[List[str]] = None
    is_personal: bool = False


class KnowledgeEntityCreate(KnowledgeEntityBase):
    pass


class KnowledgeEntityUpdate(BaseModel):
    name: Optional[str] = None
    display_name: Optional[str] = None
    description: Optional[str] = None
    aliases: Optional[List[str]] = None
    attributes: Optional[Dict[str, Any]] = None
    confidence: Optional[EntityConfidence] = None
    source: Optional[str] = None
    source_url: Optional[str] = None
    extracted_at: Optional[datetime] = None
    embedding_model: Optional[str] = None
    active: Optional[bool] = None
    merged_into_id: Optional[int] = None
    merge_reason: Optional[str] = None
    tags: Optional[List[str]] = None


class KnowledgeEntityResponse(KnowledgeEntityBase):
    id: int
    degree_centrality: float = 0.0
    betweenness_centrality: float = 0.0
    pagerank: float = 0.0
    community_id: Optional[int] = None
    active: bool = True
    merged_into_id: Optional[int] = None
    merge_reason: Optional[str] = None
    user_id: Optional[int] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class KnowledgeRelationshipBase(BaseModel):
    source_entity_id: int
    target_entity_id: int
    relationship_type: RelationshipType
    weight: float = Field(default=1.0, ge=0, le=1)
    confidence: EntityConfidence = EntityConfidence.MEDIUM
    properties: Optional[Dict[str, Any]] = None
    valid_from: Optional[datetime] = None
    valid_to: Optional[datetime] = None
    is_current: bool = True
    source: Optional[str] = None
    source_url: Optional[str] = None
    extraction_method: Optional[str] = None
    extracted_at: Optional[datetime] = None


class KnowledgeRelationshipCreate(KnowledgeRelationshipBase):
    pass


class KnowledgeRelationshipUpdate(BaseModel):
    weight: Optional[float] = Field(None, ge=0, le=1)
    confidence: Optional[EntityConfidence] = None
    properties: Optional[Dict[str, Any]] = None
    valid_from: Optional[datetime] = None
    valid_to: Optional[datetime] = None
    is_current: Optional[bool] = None
    verified_by_user: Optional[bool] = None
    verification_notes: Optional[str] = None


class KnowledgeRelationshipResponse(KnowledgeRelationshipBase):
    id: int
    relationship_id: str
    verified_by_user: bool = False
    verified_at: Optional[datetime] = None
    verification_notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class SkillGapBase(BaseModel):
    target_entity_id: int
    target_type: str  # role, company
    missing_skills: List[Dict[str, Any]]
    partial_skills: Optional[List[Dict[str, Any]]] = None
    matching_skills: Optional[List[Dict[str, Any]]] = None
    overall_match_score: float = Field(ge=0, le=100)
    skills_match_score: Optional[float] = Field(None, ge=0, le=100)
    experience_match_score: Optional[float] = Field(None, ge=0, le=100)
    education_match_score: Optional[float] = Field(None, ge=0, le=100)
    learning_priority: Optional[List[Dict[str, Any]]] = None
    estimated_learning_time: Optional[Dict[str, int]] = None
    suggested_resources: Optional[Dict[str, List[str]]] = None
    status: str = "identified"


class SkillGapCreate(SkillGapBase):
    pass


class SkillGapUpdate(BaseModel):
    missing_skills: Optional[List[Dict[str, Any]]] = None
    partial_skills: Optional[List[Dict[str, Any]]] = None
    matching_skills: Optional[List[Dict[str, Any]]] = None
    overall_match_score: Optional[float] = Field(None, ge=0, le=100)
    skills_match_score: Optional[float] = Field(None, ge=0, le=100)
    experience_match_score: Optional[float] = Field(None, ge=0, le=100)
    education_match_score: Optional[float] = Field(None, ge=0, le=100)
    learning_priority: Optional[List[Dict[str, Any]]] = None
    estimated_learning_time: Optional[Dict[str, int]] = None
    suggested_resources: Optional[Dict[str, List[str]]] = None
    status: Optional[str] = None
    acknowledged_at: Optional[datetime] = None
    closed_at: Optional[datetime] = None


class SkillGapResponse(SkillGapBase):
    id: int
    user_id: int
    acknowledged_at: Optional[datetime] = None
    closed_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class CareerPathBase(BaseModel):
    from_role_id: int
    to_role_id: int
    typical_duration_months: Optional[int] = None
    difficulty: Optional[str] = None
    commonality: float = Field(default=0.0, ge=0, le=1)
    intermediate_roles: Optional[List[int]] = None
    required_skills: Optional[List[int]] = None
    recommended_certifications: Optional[List[int]] = None
    recommended_experiences: Optional[List[Dict[str, Any]]] = None
    success_rate: Optional[float] = Field(None, ge=0, le=1)
    avg_salary_increase_pct: Optional[float] = None
    source: str = "inferred"
    sample_size: Optional[int] = None


class CareerPathCreate(CareerPathBase):
    pass


class CareerPathUpdate(BaseModel):
    typical_duration_months: Optional[int] = None
    difficulty: Optional[str] = None
    commonality: Optional[float] = Field(None, ge=0, le=1)
    intermediate_roles: Optional[List[int]] = None
    required_skills: Optional[List[int]] = None
    recommended_certifications: Optional[List[int]] = None
    recommended_experiences: Optional[List[Dict[str, Any]]] = None
    success_rate: Optional[float] = Field(None, ge=0, le=1)
    avg_salary_increase_pct: Optional[float] = None
    source: Optional[str] = None
    sample_size: Optional[int] = None


class CareerPathResponse(CareerPathBase):
    id: int
    path_id: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class LearningResourceBase(BaseModel):
    resource_id: str
    title: str
    description: Optional[str] = None
    url: str
    provider: Optional[str] = None
    format: Optional[str] = None
    duration_hours: Optional[float] = None
    difficulty: Optional[str] = None
    language: str = "en"
    prerequisites: Optional[List[int]] = None
    skill_ids: Optional[List[int]] = None
    rating: Optional[float] = Field(None, ge=0, le=5)
    review_count: int = 0
    completion_rate: Optional[float] = Field(None, ge=0, le=1)
    cost: Optional[float] = None
    currency: str = "USD"
    tags: Optional[List[str]] = None
    is_active: bool = True


class LearningResourceCreate(LearningResourceBase):
    pass


class LearningResourceUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    url: Optional[str] = None
    provider: Optional[str] = None
    format: Optional[str] = None
    duration_hours: Optional[float] = None
    difficulty: Optional[str] = None
    language: Optional[str] = None
    prerequisites: Optional[List[int]] = None
    skill_ids: Optional[List[int]] = None
    rating: Optional[float] = Field(None, ge=0, le=5)
    review_count: Optional[int] = None
    completion_rate: Optional[float] = Field(None, ge=0, le=1)
    cost: Optional[float] = None
    currency: Optional[str] = None
    tags: Optional[List[str]] = None
    last_updated: Optional[datetime] = None
    is_active: Optional[bool] = None


class LearningResourceResponse(LearningResourceBase):
    id: int
    last_updated: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class GraphAnalyticsBase(BaseModel):
    entity_id: int
    metric_name: str
    metric_value: float
    version: str = "1.0"


class GraphAnalyticsResponse(GraphAnalyticsBase):
    id: int
    computed_at: datetime

    class Config:
        from_attributes = True


class UserKnowledgeProfileBase(BaseModel):
    skill_entity_ids: Optional[List[int]] = None
    role_entity_ids: Optional[List[int]] = None
    company_entity_ids: Optional[List[int]] = None
    school_entity_ids: Optional[List[int]] = None
    certification_entity_ids: Optional[List[int]] = None
    project_entity_ids: Optional[List[int]] = None
    target_role_entity_ids: Optional[List[int]] = None
    target_company_entity_ids: Optional[List[int]] = None
    learning_skill_entity_ids: Optional[List[int]] = None


class UserKnowledgeProfileCreate(UserKnowledgeProfileBase):
    pass


class UserKnowledgeProfileUpdate(UserKnowledgeProfileBase):
    pass


class UserKnowledgeProfileResponse(UserKnowledgeProfileBase):
    id: int
    user_id: int
    last_computed_at: Optional[datetime] = None
    updated_at: datetime

    class Config:
        from_attributes = True