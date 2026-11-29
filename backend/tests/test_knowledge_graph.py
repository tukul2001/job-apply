"""Tests for Knowledge Graph service."""
import uuid
import pytest
from datetime import datetime, timezone
from sqlalchemy.orm import Session
from fastapi import HTTPException

from app.models.knowledge_graph import (
    KnowledgeEntity,
    KnowledgeRelationship,
    SkillGap,
    CareerPath,
    LearningResource,
    GraphAnalytics,
    UserKnowledgeProfile,
    EntityType,
    RelationshipType,
)
from app.schemas.knowledge_graph import (
    KnowledgeEntityCreate,
    KnowledgeEntityUpdate,
    KnowledgeRelationshipCreate,
    KnowledgeRelationshipUpdate,
    SkillGapCreate,
    SkillGapUpdate,
    CareerPathCreate,
    CareerPathUpdate,
    LearningResourceCreate,
    LearningResourceUpdate,
    GraphAnalyticsBase,
    UserKnowledgeProfileCreate,
    UserKnowledgeProfileUpdate,
)
from app.services.knowledge_graph.service import (
    create_entity,
    get_entity,
    get_entity_by_entity_id,
    list_entities,
    update_entity,
    delete_entity,
    search_entities,
    merge_entities,
    create_relationship,
    get_relationship,
    list_relationships,
    update_relationship,
    delete_relationship,
    get_outgoing_relationships,
    get_incoming_relationships,
    traverse_graph,
    find_path,
    create_skill_gap,
    get_skill_gap,
    list_skill_gaps,
    update_skill_gap,
    delete_skill_gap,
    analyze_skill_gap,
    create_career_path,
    get_career_path,
    list_career_paths,
    recommend_career_paths,
    find_career_progression,
    create_learning_resource,
    recommend_learning_resources,
    upsert_graph_analytics,
    get_graph_analytics,
    get_top_entities_by_metric,
    get_user_profile,
    create_or_update_user_profile,
    add_skill_to_profile,
    remove_skill_from_profile,
    add_target_role,
    add_learning_goal,
    compute_pagerank,
    compute_degree_centrality,
    compute_betweenness_centrality,
    detect_communities,
    update_all_graph_metrics,
)


class TestEntity:
    """Tests for knowledge entity CRUD operations."""

    def test_create_entity(self, db_session):
        """Test creating a new entity."""
        entity = create_entity(db_session, user_id=1, payload=KnowledgeEntityCreate(
            entity_id="skill-python",
            entity_type=EntityType.SKILL,
            name="Python",
            description="Programming language",
            aliases=["Python3", "py"],
            attributes={"category": "programming"},
            is_personal=True,
        ))

        assert entity.user_id == 1
        assert entity.entity_id == "skill-python"
        assert entity.entity_type == EntityType.SKILL
        assert entity.name == "Python"
        assert entity.aliases == ["Python3", "py"]
        assert entity.attributes == {"category": "programming"}
        assert entity.active is True

    def test_create_entity_duplicate_raises(self, db_session):
        """Test creating duplicate entity_id raises HTTP 409."""
        create_entity(db_session, user_id=1, payload=KnowledgeEntityCreate(
            entity_id="skill-python",
            entity_type=EntityType.SKILL,
            name="Python",
        ))

        with pytest.raises(HTTPException, match="already exists"):
            create_entity(db_session, user_id=1, payload=KnowledgeEntityCreate(
                entity_id="skill-python",
                entity_type=EntityType.SKILL,
                name="Python Duplicate",
            ))

    def test_get_entity(self, db_session):
        """Test retrieving entity by ID."""
        created = create_entity(db_session, user_id=1, payload=KnowledgeEntityCreate(
            entity_id="skill-python",
            entity_type=EntityType.SKILL,
            name="Python",
        ))

        result = get_entity(db_session, entity_id=created.id, user_id=1)
        assert result.id == created.id
        assert result.name == "Python"

    def test_get_entity_by_entity_id(self, db_session):
        """Test retrieving entity by entity_id string."""
        created = create_entity(db_session, user_id=1, payload=KnowledgeEntityCreate(
            entity_id="skill-python",
            entity_type=EntityType.SKILL,
            name="Python",
        ))

        result = get_entity_by_entity_id(db_session, entity_id="skill-python", user_id=1)
        assert result is not None
        assert result.id == created.id

    def test_list_entities(self, db_session):
        """Test listing entities with filters."""
        create_entity(db_session, user_id=1, payload=KnowledgeEntityCreate(
            entity_id="skill-python", entity_type=EntityType.SKILL, name="Python"))
        create_entity(db_session, user_id=1, payload=KnowledgeEntityCreate(
            entity_id="skill-java", entity_type=EntityType.SKILL, name="Java"))
        create_entity(db_session, user_id=1, payload=KnowledgeEntityCreate(
            entity_id="role-engineer", entity_type=EntityType.ROLE, name="Software Engineer"))

        entities = list_entities(db_session, user_id=1)
        assert len(entities) == 3

        skills = list_entities(db_session, user_id=1, entity_type=EntityType.SKILL)
        assert len(skills) == 2

        search_results = list_entities(db_session, user_id=1, search="Python")
        assert len(search_results) == 1
        assert search_results[0].name == "Python"

    def test_update_entity(self, db_session):
        """Test updating an entity."""
        created = create_entity(db_session, user_id=1, payload=KnowledgeEntityCreate(
            entity_id="skill-python",
            entity_type=EntityType.SKILL,
            name="Python",
            description="Old",
        ))

        updated = update_entity(
            db_session,
            entity_id=created.id,
            user_id=1,
            payload=KnowledgeEntityUpdate(name="Python 3", description="New description"),
        )
        assert updated.name == "Python 3"
        assert updated.description == "New description"

    def test_delete_entity_soft(self, db_session):
        """Test soft deleting an entity (deactivates it)."""
        created = create_entity(db_session, user_id=1, payload=KnowledgeEntityCreate(
            entity_id="skill-python",
            entity_type=EntityType.SKILL,
            name="Python",
        ))

        delete_entity(db_session, entity_id=created.id, user_id=1, soft=True)

        result = get_entity(db_session, entity_id=created.id, user_id=1)
        assert result is not None
        assert result.active is False

    def test_delete_entity_hard(self, db_session):
        """Test hard deleting an entity (and its relationships)."""
        skill = create_entity(db_session, user_id=1, payload=KnowledgeEntityCreate(
            entity_id="skill-python", entity_type=EntityType.SKILL, name="Python"))
        role = create_entity(db_session, user_id=1, payload=KnowledgeEntityCreate(
            entity_id="role-engineer", entity_type=EntityType.ROLE, name="Engineer"))
        create_relationship(db_session, payload=KnowledgeRelationshipCreate(
            source_entity_id=skill.id,
            target_entity_id=role.id,
            relationship_type=RelationshipType.REQUIRES,
        ))

        delete_entity(db_session, entity_id=skill.id, user_id=1, soft=False)

        # Entity is gone
        with pytest.raises(HTTPException, match="not found"):
            get_entity(db_session, entity_id=skill.id, user_id=1)

        # Relationship should also be deleted
        rels = list_relationships(db_session, source_entity_id=skill.id)
        assert len(rels) == 0

    def test_search_entities(self, db_session):
        """Test fuzzy search on entities."""
        create_entity(db_session, user_id=1, payload=KnowledgeEntityCreate(
            entity_id="skill-python",
            entity_type=EntityType.SKILL,
            name="Python",
            description="Popular programming language",
        ))
        create_entity(db_session, user_id=1, payload=KnowledgeEntityCreate(
            entity_id="skill-javascript",
            entity_type=EntityType.SKILL,
            name="JavaScript",
            description="Web programming language",
        ))

        results = search_entities(db_session, "programming", user_id=1, limit=10)
        assert len(results) == 2

        results = search_entities(db_session, "Python", user_id=1, limit=10)
        assert len(results) == 1
        assert results[0].name == "Python"

    def test_merge_entities(self, db_session):
        """Test merging two entities (deduplication)."""
        primary = create_entity(db_session, user_id=1, payload=KnowledgeEntityCreate(
            entity_id="skill-py",
            entity_type=EntityType.SKILL,
            name="Python",
            aliases=["py"],
        ))
        secondary = create_entity(db_session, user_id=1, payload=KnowledgeEntityCreate(
            entity_id="skill-python3",
            entity_type=EntityType.SKILL,
            name="Python 3",
            aliases=["python3"],
        ))

        role = create_entity(db_session, user_id=1, payload=KnowledgeEntityCreate(
            entity_id="role-engineer", entity_type=EntityType.ROLE, name="Engineer"))
        create_relationship(db_session, payload=KnowledgeRelationshipCreate(
            source_entity_id=secondary.id,
            target_entity_id=role.id,
            relationship_type=RelationshipType.REQUIRES,
        ))

        merged = merge_entities(
            db_session,
            primary_id=primary.id,
            secondary_id=secondary.id,
            user_id=1,
            reason="Same skill",
        )

        assert merged.id == primary.id
        assert "python3" in (merged.aliases or [])

        # Secondary should be deactivated
        secondary_result = get_entity(db_session, entity_id=secondary.id, user_id=1)
        assert secondary_result.active is False

        # Relationship should be moved to primary
        rels = get_outgoing_relationships(db_session, entity_id=primary.id)
        assert len(rels) == 1
        assert rels[0].target_entity_id == role.id


class TestRelationship:
    """Tests for knowledge relationship CRUD operations."""

    def test_create_relationship(self, db_session):
        """Test creating a relationship."""
        skill = create_entity(db_session, user_id=1, payload=KnowledgeEntityCreate(
            entity_id="skill-python", entity_type=EntityType.SKILL, name="Python"))
        role = create_entity(db_session, user_id=1, payload=KnowledgeEntityCreate(
            entity_id="role-engineer", entity_type=EntityType.ROLE, name="Engineer"))

        rel = create_relationship(db_session, payload=KnowledgeRelationshipCreate(
            source_entity_id=skill.id,
            target_entity_id=role.id,
            relationship_type=RelationshipType.REQUIRES,
            weight=0.9,
            properties={"years_required": 3},
        ))

        assert rel.source_entity_id == skill.id
        assert rel.target_entity_id == role.id
        assert rel.relationship_type == RelationshipType.REQUIRES
        assert rel.weight == pytest.approx(0.9)

    def test_create_relationship_invalid_entities(self, db_session):
        """Test creating relationship with non-existent entities raises 404."""
        with pytest.raises(HTTPException, match="not found"):
            create_relationship(db_session, payload=KnowledgeRelationshipCreate(
                source_entity_id=999,
                target_entity_id=1,
                relationship_type=RelationshipType.REQUIRES,
            ))

    def test_get_relationship(self, db_session):
        """Test retrieving a relationship."""
        skill = create_entity(db_session, user_id=1, payload=KnowledgeEntityCreate(
            entity_id="skill-python", entity_type=EntityType.SKILL, name="Python"))
        role = create_entity(db_session, user_id=1, payload=KnowledgeEntityCreate(
            entity_id="role-engineer", entity_type=EntityType.ROLE, name="Engineer"))

        created = create_relationship(db_session, payload=KnowledgeRelationshipCreate(
            source_entity_id=skill.id,
            target_entity_id=role.id,
            relationship_type=RelationshipType.REQUIRES,
        ))

        result = get_relationship(db_session, relationship_id=created.id)
        assert result.id == created.id

    def test_list_relationships(self, db_session):
        """Test listing relationships with filters."""
        skill1 = create_entity(db_session, user_id=1, payload=KnowledgeEntityCreate(
            entity_id="skill-python", entity_type=EntityType.SKILL, name="Python"))
        skill2 = create_entity(db_session, user_id=1, payload=KnowledgeEntityCreate(
            entity_id="skill-java", entity_type=EntityType.SKILL, name="Java"))
        role = create_entity(db_session, user_id=1, payload=KnowledgeEntityCreate(
            entity_id="role-engineer", entity_type=EntityType.ROLE, name="Engineer"))

        create_relationship(db_session, payload=KnowledgeRelationshipCreate(
            source_entity_id=skill1.id,
            target_entity_id=role.id,
            relationship_type=RelationshipType.REQUIRES,
        ))
        create_relationship(db_session, payload=KnowledgeRelationshipCreate(
            source_entity_id=skill2.id,
            target_entity_id=role.id,
            relationship_type=RelationshipType.REQUIRES,
        ))

        rels = list_relationships(db_session, source_entity_id=skill1.id)
        assert len(rels) == 1

        rels = list_relationships(db_session, target_entity_id=role.id)
        assert len(rels) == 2

        rels = list_relationships(db_session, relationship_type=RelationshipType.REQUIRES)
        assert len(rels) == 2

    def test_update_relationship(self, db_session):
        """Test updating a relationship."""
        skill = create_entity(db_session, user_id=1, payload=KnowledgeEntityCreate(
            entity_id="skill-python", entity_type=EntityType.SKILL, name="Python"))
        role = create_entity(db_session, user_id=1, payload=KnowledgeEntityCreate(
            entity_id="role-engineer", entity_type=EntityType.ROLE, name="Engineer"))

        created = create_relationship(db_session, payload=KnowledgeRelationshipCreate(
            source_entity_id=skill.id,
            target_entity_id=role.id,
            relationship_type=RelationshipType.REQUIRES,
            weight=0.5,
        ))

        updated = update_relationship(
            db_session,
            relationship_id=created.id,
            payload=KnowledgeRelationshipUpdate(weight=0.9, properties={"updated": True}),
        )
        assert updated.weight == pytest.approx(0.9)
        assert updated.properties == {"updated": True}

    def test_delete_relationship(self, db_session):
        """Test deleting a relationship raises 404 on subsequent get."""
        skill = create_entity(db_session, user_id=1, payload=KnowledgeEntityCreate(
            entity_id="skill-python", entity_type=EntityType.SKILL, name="Python"))
        role = create_entity(db_session, user_id=1, payload=KnowledgeEntityCreate(
            entity_id="role-engineer", entity_type=EntityType.ROLE, name="Engineer"))

        created = create_relationship(db_session, payload=KnowledgeRelationshipCreate(
            source_entity_id=skill.id,
            target_entity_id=role.id,
            relationship_type=RelationshipType.REQUIRES,
        ))

        delete_relationship(db_session, relationship_id=created.id)

        with pytest.raises(HTTPException, match="not found"):
            get_relationship(db_session, relationship_id=created.id)

    def test_get_outgoing_relationships(self, db_session):
        """Test getting outgoing relationships."""
        skill = create_entity(db_session, user_id=1, payload=KnowledgeEntityCreate(
            entity_id="skill-python", entity_type=EntityType.SKILL, name="Python"))
        role1 = create_entity(db_session, user_id=1, payload=KnowledgeEntityCreate(
            entity_id="role-engineer", entity_type=EntityType.ROLE, name="Engineer"))
        role2 = create_entity(db_session, user_id=1, payload=KnowledgeEntityCreate(
            entity_id="role-data", entity_type=EntityType.ROLE, name="Data Scientist"))

        create_relationship(db_session, payload=KnowledgeRelationshipCreate(
            source_entity_id=skill.id,
            target_entity_id=role1.id,
            relationship_type=RelationshipType.REQUIRES,
        ))
        create_relationship(db_session, payload=KnowledgeRelationshipCreate(
            source_entity_id=skill.id,
            target_entity_id=role2.id,
            relationship_type=RelationshipType.RELATED_TO,
        ))

        outgoing = get_outgoing_relationships(db_session, entity_id=skill.id)
        assert len(outgoing) == 2

        outgoing_req = get_outgoing_relationships(
            db_session, entity_id=skill.id, relationship_type=RelationshipType.REQUIRES)
        assert len(outgoing_req) == 1

    def test_get_incoming_relationships(self, db_session):
        """Test getting incoming relationships."""
        skill1 = create_entity(db_session, user_id=1, payload=KnowledgeEntityCreate(
            entity_id="skill-python", entity_type=EntityType.SKILL, name="Python"))
        skill2 = create_entity(db_session, user_id=1, payload=KnowledgeEntityCreate(
            entity_id="skill-sql", entity_type=EntityType.SKILL, name="SQL"))
        role = create_entity(db_session, user_id=1, payload=KnowledgeEntityCreate(
            entity_id="role-engineer", entity_type=EntityType.ROLE, name="Engineer"))

        create_relationship(db_session, payload=KnowledgeRelationshipCreate(
            source_entity_id=skill1.id,
            target_entity_id=role.id,
            relationship_type=RelationshipType.REQUIRES,
        ))
        create_relationship(db_session, payload=KnowledgeRelationshipCreate(
            source_entity_id=skill2.id,
            target_entity_id=role.id,
            relationship_type=RelationshipType.REQUIRES,
        ))

        incoming = get_incoming_relationships(db_session, entity_id=role.id)
        assert len(incoming) == 2

    def test_traverse_graph(self, db_session):
        """Test graph traversal returns nodes and edges."""
        a = create_entity(db_session, user_id=1, payload=KnowledgeEntityCreate(
            entity_id="a", entity_type=EntityType.SKILL, name="A"))
        b = create_entity(db_session, user_id=1, payload=KnowledgeEntityCreate(
            entity_id="b", entity_type=EntityType.SKILL, name="B"))
        c = create_entity(db_session, user_id=1, payload=KnowledgeEntityCreate(
            entity_id="c", entity_type=EntityType.SKILL, name="C"))

        create_relationship(db_session, payload=KnowledgeRelationshipCreate(
            source_entity_id=a.id, target_entity_id=b.id,
            relationship_type=RelationshipType.RELATED_TO,
        ))
        create_relationship(db_session, payload=KnowledgeRelationshipCreate(
            source_entity_id=b.id, target_entity_id=c.id,
            relationship_type=RelationshipType.RELATED_TO,
        ))

        # Traverse forward
        result = traverse_graph(db_session, start_entity_id=a.id, max_depth=2, direction="outgoing")
        node_ids = {n["id"] for n in result["nodes"]}
        assert a.id in node_ids
        assert b.id in node_ids
        assert c.id in node_ids
        assert len(result["edges"]) >= 2

        # Traverse backward from c
        result = traverse_graph(db_session, start_entity_id=c.id, max_depth=2, direction="incoming")
        node_ids = {n["id"] for n in result["nodes"]}
        assert c.id in node_ids
        assert b.id in node_ids
        assert a.id in node_ids

    def test_find_path(self, db_session):
        """Test finding path between entities (returns list of edge dicts)."""
        a = create_entity(db_session, user_id=1, payload=KnowledgeEntityCreate(
            entity_id="a", entity_type=EntityType.SKILL, name="A"))
        b = create_entity(db_session, user_id=1, payload=KnowledgeEntityCreate(
            entity_id="b", entity_type=EntityType.SKILL, name="B"))
        c = create_entity(db_session, user_id=1, payload=KnowledgeEntityCreate(
            entity_id="c", entity_type=EntityType.SKILL, name="C"))
        d = create_entity(db_session, user_id=1, payload=KnowledgeEntityCreate(
            entity_id="d", entity_type=EntityType.SKILL, name="D"))

        create_relationship(db_session, payload=KnowledgeRelationshipCreate(
            source_entity_id=a.id, target_entity_id=b.id,
            relationship_type=RelationshipType.RELATED_TO,
        ))
        create_relationship(db_session, payload=KnowledgeRelationshipCreate(
            source_entity_id=b.id, target_entity_id=c.id,
            relationship_type=RelationshipType.RELATED_TO,
        ))
        create_relationship(db_session, payload=KnowledgeRelationshipCreate(
            source_entity_id=a.id, target_entity_id=d.id,
            relationship_type=RelationshipType.RELATED_TO,
        ))

        # a -> b -> c (2 edges, forward direction)
        path = find_path(db_session, from_entity_id=a.id, to_entity_id=c.id, max_depth=5)
        assert path is not None
        assert len(path) == 2

        # Path from c to d exists via bidirectional search: c <- b <- a -> d
        path = find_path(db_session, from_entity_id=c.id, to_entity_id=d.id, max_depth=5)
        assert path is not None
        # Path should be c <- b <- a -> d (3 edges in the returned path)
        assert len(path) == 3


class TestSkillGap:
    """Tests for skill gap analysis."""

    def test_create_skill_gap(self, db_session):
        """Test creating a skill gap."""
        target_role = create_entity(db_session, user_id=1, payload=KnowledgeEntityCreate(
            entity_id="role-engineer", entity_type=EntityType.ROLE, name="Engineer"))
        missing_skill = create_entity(db_session, user_id=1, payload=KnowledgeEntityCreate(
            entity_id="skill-k8s", entity_type=EntityType.SKILL, name="Kubernetes"))

        gap = create_skill_gap(db_session, user_id=1, payload=SkillGapCreate(
            target_entity_id=target_role.id,
            target_type="role",
            missing_skills=[{
                "skill_id": missing_skill.id,
                "skill_name": missing_skill.name,
                "importance": 1.0,
                "current_level": "none",
                "required_level": "proficient",
            }],
            overall_match_score=50.0,
            status="identified",
        ))

        assert gap.user_id == 1
        assert gap.target_entity_id == target_role.id
        assert gap.status == "identified"

    def test_get_skill_gap(self, db_session):
        """Test retrieving a skill gap."""
        target_role = create_entity(db_session, user_id=1, payload=KnowledgeEntityCreate(
            entity_id="role-engineer", entity_type=EntityType.ROLE, name="Engineer"))
        created = create_skill_gap(db_session, user_id=1, payload=SkillGapCreate(
            target_entity_id=target_role.id,
            target_type="role",
            missing_skills=[],
            overall_match_score=100.0,
        ))

        result = get_skill_gap(db_session, gap_id=created.id, user_id=1)
        assert result.id == created.id

    def test_list_skill_gaps(self, db_session):
        """Test listing skill gaps with filters."""
        target1 = create_entity(db_session, user_id=1, payload=KnowledgeEntityCreate(
            entity_id="role-engineer", entity_type=EntityType.ROLE, name="Engineer"))
        target2 = create_entity(db_session, user_id=1, payload=KnowledgeEntityCreate(
            entity_id="role-manager", entity_type=EntityType.ROLE, name="Manager"))

        create_skill_gap(db_session, user_id=1, payload=SkillGapCreate(
            target_entity_id=target1.id,
            target_type="role",
            missing_skills=[],
            overall_match_score=100.0,
            status="identified",
        ))
        create_skill_gap(db_session, user_id=1, payload=SkillGapCreate(
            target_entity_id=target2.id,
            target_type="role",
            missing_skills=[],
            overall_match_score=50.0,
            status="in_progress",
        ))

        gaps = list_skill_gaps(db_session, user_id=1)
        assert len(gaps) == 2

        in_progress_gaps = list_skill_gaps(db_session, user_id=1, status="in_progress")
        assert len(in_progress_gaps) == 1

    def test_update_skill_gap(self, db_session):
        """Test updating a skill gap (sets acknowledged_at on in_progress)."""
        target = create_entity(db_session, user_id=1, payload=KnowledgeEntityCreate(
            entity_id="role-engineer", entity_type=EntityType.ROLE, name="Engineer"))
        created = create_skill_gap(db_session, user_id=1, payload=SkillGapCreate(
            target_entity_id=target.id,
            target_type="role",
            missing_skills=[],
            overall_match_score=100.0,
            status="identified",
        ))

        updated = update_skill_gap(
            db_session,
            gap_id=created.id,
            user_id=1,
            payload=SkillGapUpdate(status="in_progress"),
        )
        assert updated.status == "in_progress"
        assert updated.acknowledged_at is not None

    def test_delete_skill_gap(self, db_session):
        """Test deleting a skill gap raises 404 on subsequent get."""
        target = create_entity(db_session, user_id=1, payload=KnowledgeEntityCreate(
            entity_id="role-engineer", entity_type=EntityType.ROLE, name="Engineer"))
        created = create_skill_gap(db_session, user_id=1, payload=SkillGapCreate(
            target_entity_id=target.id,
            target_type="role",
            missing_skills=[],
            overall_match_score=100.0,
        ))

        delete_skill_gap(db_session, gap_id=created.id, user_id=1)

        with pytest.raises(HTTPException, match="not found"):
            get_skill_gap(db_session, gap_id=created.id, user_id=1)

    def test_analyze_skill_gap(self, db_session):
        """Test analyzing skill gap: identifies missing and matching skills."""
        # Set up user profile with two skills
        create_or_update_user_profile(db_session, user_id=1, payload=UserKnowledgeProfileCreate())

        python = create_entity(db_session, user_id=1, payload=KnowledgeEntityCreate(
            entity_id="skill-python", entity_type=EntityType.SKILL, name="Python"))
        sql = create_entity(db_session, user_id=1, payload=KnowledgeEntityCreate(
            entity_id="skill-sql", entity_type=EntityType.SKILL, name="SQL"))
        add_skill_to_profile(db_session, user_id=1, skill_entity_id=python.id)
        add_skill_to_profile(db_session, user_id=1, skill_entity_id=sql.id)

        # Target role requires Python, SQL, and Kubernetes
        target_role = create_entity(db_session, user_id=1, payload=KnowledgeEntityCreate(
            entity_id="role-engineer", entity_type=EntityType.ROLE, name="Engineer"))
        k8s = create_entity(db_session, user_id=1, payload=KnowledgeEntityCreate(
            entity_id="skill-k8s", entity_type=EntityType.SKILL, name="Kubernetes"))

        # analyze_skill_gap looks for REQUIRES_SKILL relationships with target=role
        create_relationship(db_session, payload=KnowledgeRelationshipCreate(
            source_entity_id=python.id,
            target_entity_id=target_role.id,
            relationship_type=RelationshipType.REQUIRES_SKILL,
            weight=0.9,
        ))
        create_relationship(db_session, payload=KnowledgeRelationshipCreate(
            source_entity_id=sql.id,
            target_entity_id=target_role.id,
            relationship_type=RelationshipType.REQUIRES_SKILL,
            weight=0.8,
        ))
        create_relationship(db_session, payload=KnowledgeRelationshipCreate(
            source_entity_id=k8s.id,
            target_entity_id=target_role.id,
            relationship_type=RelationshipType.REQUIRES_SKILL,
            weight=0.7,
        ))

        # target_type must be a string, not an enum
        analysis = analyze_skill_gap(
            db_session,
            user_id=1,
            target_entity_id=target_role.id,
            target_type="role",
        )

        assert analysis.target_entity_id == target_role.id
        assert analysis.target_type == "role"
        assert len(analysis.matching_skills) == 2
        assert len(analysis.missing_skills) == 1
        assert analysis.missing_skills[0]["skill_id"] == k8s.id
        assert analysis.overall_match_score < 100
        assert analysis.overall_match_score == pytest.approx(66.67, abs=0.1)


class TestCareerPath:
    """Tests for career path operations."""

    def test_create_career_path(self, db_session):
        """Test creating a career path."""
        role1 = create_entity(db_session, user_id=1, payload=KnowledgeEntityCreate(
            entity_id="role-junior", entity_type=EntityType.ROLE, name="Junior Engineer"))
        role2 = create_entity(db_session, user_id=1, payload=KnowledgeEntityCreate(
            entity_id="role-senior", entity_type=EntityType.ROLE, name="Senior Engineer"))

        path = create_career_path(db_session, payload=CareerPathCreate(
            from_role_id=role1.id,
            to_role_id=role2.id,
            typical_duration_months=24,
            difficulty="moderate",
        ))

        assert path.from_role_id == role1.id
        assert path.to_role_id == role2.id
        assert path.typical_duration_months == 24

    def test_create_career_path_invalid_roles(self, db_session):
        """Test creating career path with non-ROLE entities raises 400."""
        skill = create_entity(db_session, user_id=1, payload=KnowledgeEntityCreate(
            entity_id="skill-python", entity_type=EntityType.SKILL, name="Python"))
        role = create_entity(db_session, user_id=1, payload=KnowledgeEntityCreate(
            entity_id="role-engineer", entity_type=EntityType.ROLE, name="Engineer"))

        with pytest.raises(HTTPException, match="ROLE"):
            create_career_path(db_session, payload=CareerPathCreate(
                from_role_id=skill.id,
                to_role_id=role.id,
            ))

    def test_get_career_path(self, db_session):
        """Test retrieving a career path."""
        role1 = create_entity(db_session, user_id=1, payload=KnowledgeEntityCreate(
            entity_id="role-junior", entity_type=EntityType.ROLE, name="Junior"))
        role2 = create_entity(db_session, user_id=1, payload=KnowledgeEntityCreate(
            entity_id="role-senior", entity_type=EntityType.ROLE, name="Senior"))
        created = create_career_path(db_session, payload=CareerPathCreate(
            from_role_id=role1.id, to_role_id=role2.id))

        result = get_career_path(db_session, path_id=created.id)
        assert result.id == created.id

    def test_list_career_paths(self, db_session):
        """Test listing career paths."""
        role1 = create_entity(db_session, user_id=1, payload=KnowledgeEntityCreate(
            entity_id="role-a", entity_type=EntityType.ROLE, name="A"))
        role2 = create_entity(db_session, user_id=1, payload=KnowledgeEntityCreate(
            entity_id="role-b", entity_type=EntityType.ROLE, name="B"))
        role3 = create_entity(db_session, user_id=1, payload=KnowledgeEntityCreate(
            entity_id="role-c", entity_type=EntityType.ROLE, name="C"))

        create_career_path(db_session, payload=CareerPathCreate(
            from_role_id=role1.id, to_role_id=role2.id))
        create_career_path(db_session, payload=CareerPathCreate(
            from_role_id=role2.id, to_role_id=role3.id))

        paths = list_career_paths(db_session)
        assert len(paths) == 2

    def test_recommend_career_paths(self, db_session):
        """Test recommending career paths for a user."""
        role1 = create_entity(db_session, user_id=1, payload=KnowledgeEntityCreate(
            entity_id="role-junior", entity_type=EntityType.ROLE, name="Junior"))
        role2 = create_entity(db_session, user_id=1, payload=KnowledgeEntityCreate(
            entity_id="role-senior", entity_type=EntityType.ROLE, name="Senior"))
        role3 = create_entity(db_session, user_id=1, payload=KnowledgeEntityCreate(
            entity_id="role-lead", entity_type=EntityType.ROLE, name="Lead"))

        create_career_path(db_session, payload=CareerPathCreate(
            from_role_id=role1.id, to_role_id=role2.id, commonality=0.8))
        create_career_path(db_session, payload=CareerPathCreate(
            from_role_id=role1.id, to_role_id=role3.id, commonality=0.5))

        # Set user's current role in profile
        create_or_update_user_profile(db_session, user_id=1, payload=UserKnowledgeProfileCreate(
            role_entity_ids=[role1.id]))

        recommendations = recommend_career_paths(
            db_session,
            user_id=1,
            current_role_id=role1.id,
            target_role_id=role3.id,
            limit=5,
        )
        assert len(recommendations) == 1
        assert recommendations[0].from_role_id == role1.id
        assert recommendations[0].to_role_id == role3.id

    def test_find_career_progression(self, db_session):
        """Test finding career progression via BFS (returns list of CareerPath objects)."""
        role1 = create_entity(db_session, user_id=1, payload=KnowledgeEntityCreate(
            entity_id="role-junior", entity_type=EntityType.ROLE, name="Junior"))
        role2 = create_entity(db_session, user_id=1, payload=KnowledgeEntityCreate(
            entity_id="role-mid", entity_type=EntityType.ROLE, name="Mid"))
        role3 = create_entity(db_session, user_id=1, payload=KnowledgeEntityCreate(
            entity_id="role-senior", entity_type=EntityType.ROLE, name="Senior"))
        role4 = create_entity(db_session, user_id=1, payload=KnowledgeEntityCreate(
            entity_id="role-lead", entity_type=EntityType.ROLE, name="Lead"))

        create_career_path(db_session, payload=CareerPathCreate(
            from_role_id=role1.id, to_role_id=role2.id))
        create_career_path(db_session, payload=CareerPathCreate(
            from_role_id=role2.id, to_role_id=role3.id))
        create_career_path(db_session, payload=CareerPathCreate(
            from_role_id=role3.id, to_role_id=role4.id))

        progression = find_career_progression(
            db_session,
            from_role_id=role1.id,
            to_role_id=role4.id,
            max_steps=5,
        )
        assert progression is not None
        assert len(progression) == 3


class TestLearningResource:
    """Tests for learning resource operations."""

    def test_create_learning_resource(self, db_session):
        """Test creating a learning resource."""
        skill = create_entity(db_session, user_id=1, payload=KnowledgeEntityCreate(
            entity_id="skill-python", entity_type=EntityType.SKILL, name="Python"))

        resource = create_learning_resource(db_session, payload=LearningResourceCreate(
            resource_id=str(uuid.uuid4()),
            title="Python for Beginners",
            description="Learn Python basics",
            url="https://example.com/python",
            provider="Example Academy",
            difficulty="beginner",
            duration_hours=20.0,
            skill_ids=[skill.id],
            cost=0.0,
            rating=4.5,
            is_active=True,
        ))

        assert resource.title == "Python for Beginners"
        assert resource.difficulty == "beginner"
        assert resource.skill_ids == [skill.id]

    def test_recommend_learning_resources(self, db_session):
        """Test recommending learning resources for skills."""
        skill1 = create_entity(db_session, user_id=1, payload=KnowledgeEntityCreate(
            entity_id="skill-python", entity_type=EntityType.SKILL, name="Python"))
        skill2 = create_entity(db_session, user_id=1, payload=KnowledgeEntityCreate(
            entity_id="skill-sql", entity_type=EntityType.SKILL, name="SQL"))

        create_learning_resource(db_session, payload=LearningResourceCreate(
            resource_id=str(uuid.uuid4()),
            title="Python Course",
            url="https://example.com/python-course",
            difficulty="beginner",
            rating=4.5,
            is_active=True,
            skill_ids=[skill1.id],
        ))
        create_learning_resource(db_session, payload=LearningResourceCreate(
            resource_id=str(uuid.uuid4()),
            title="Advanced Python",
            url="https://example.com/advanced-python",
            difficulty="advanced",
            rating=4.8,
            is_active=True,
            skill_ids=[skill1.id],
        ))
        create_learning_resource(db_session, payload=LearningResourceCreate(
            resource_id=str(uuid.uuid4()),
            title="SQL Basics",
            url="https://example.com/sql-basics",
            difficulty="beginner",
            rating=4.2,
            is_active=True,
            skill_ids=[skill2.id],
        ))

        recommendations = recommend_learning_resources(
            db_session,
            skill_ids=[skill1.id, skill2.id],
            user_id=1,
        )
        assert skill1.id in recommendations
        assert skill2.id in recommendations
        assert len(recommendations[skill1.id]) == 2
        assert len(recommendations[skill2.id]) == 1


class TestGraphAnalytics:
    """Tests for graph analytics."""

    def test_upsert_graph_analytics(self, db_session):
        """Test upserting graph analytics (inserts then updates)."""
        skill = create_entity(db_session, user_id=1, payload=KnowledgeEntityCreate(
            entity_id="skill-python", entity_type=EntityType.SKILL, name="Python"))

        # Insert
        analytics = upsert_graph_analytics(db_session, GraphAnalyticsBase(
            entity_id=skill.id,
            metric_name="pagerank",
            metric_value=0.15,
        ))
        assert analytics.entity_id == skill.id
        assert analytics.metric_name == "pagerank"
        assert analytics.metric_value == pytest.approx(0.15)

        # Upsert (update existing)
        updated = upsert_graph_analytics(db_session, GraphAnalyticsBase(
            entity_id=skill.id,
            metric_name="pagerank",
            metric_value=0.25,
        ))
        assert updated.metric_value == pytest.approx(0.25)

    def test_get_graph_analytics(self, db_session):
        """Test retrieving graph analytics (returns list)."""
        skill = create_entity(db_session, user_id=1, payload=KnowledgeEntityCreate(
            entity_id="skill-python", entity_type=EntityType.SKILL, name="Python"))

        upsert_graph_analytics(db_session, GraphAnalyticsBase(
            entity_id=skill.id,
            metric_name="pagerank",
            metric_value=0.15,
        ))
        upsert_graph_analytics(db_session, GraphAnalyticsBase(
            entity_id=skill.id,
            metric_name="degree_centrality",
            metric_value=0.5,
        ))

        all_metrics = get_graph_analytics(db_session, entity_id=skill.id)
        assert isinstance(all_metrics, list)
        assert len(all_metrics) == 2

        pr_metrics = get_graph_analytics(db_session, entity_id=skill.id, metric_name="pagerank")
        assert len(pr_metrics) == 1
        assert pr_metrics[0].metric_value == pytest.approx(0.15)

    def test_get_top_entities_by_metric(self, db_session):
        """Test getting top entities by metric (returns list of (entity, value) tuples)."""
        skill1 = create_entity(db_session, user_id=1, payload=KnowledgeEntityCreate(
            entity_id="skill-1", entity_type=EntityType.SKILL, name="Skill 1"))
        skill2 = create_entity(db_session, user_id=1, payload=KnowledgeEntityCreate(
            entity_id="skill-2", entity_type=EntityType.SKILL, name="Skill 2"))
        skill3 = create_entity(db_session, user_id=1, payload=KnowledgeEntityCreate(
            entity_id="skill-3", entity_type=EntityType.SKILL, name="Skill 3"))

        upsert_graph_analytics(db_session, GraphAnalyticsBase(
            entity_id=skill1.id, metric_name="pagerank", metric_value=0.1))
        upsert_graph_analytics(db_session, GraphAnalyticsBase(
            entity_id=skill2.id, metric_name="pagerank", metric_value=0.5))
        upsert_graph_analytics(db_session, GraphAnalyticsBase(
            entity_id=skill3.id, metric_name="pagerank", metric_value=0.3))

        top = get_top_entities_by_metric(
            db_session, metric_name="pagerank", limit=2, entity_type=EntityType.SKILL)

        assert len(top) == 2
        # Each item is (entity, metric_value)
        assert top[0][0].id == skill2.id
        assert top[0][1] == pytest.approx(0.5)
        assert top[1][0].id == skill3.id
        assert top[1][1] == pytest.approx(0.3)


class TestUserProfile:
    """Tests for user knowledge profile operations."""

    def test_get_user_profile_not_found(self, db_session):
        """Test getting user profile when none exists returns None."""
        result = get_user_profile(db_session, user_id=1)
        assert result is None

    def test_create_or_update_user_profile(self, db_session):
        """Test creating and updating user profile."""
        profile = create_or_update_user_profile(
            db_session, user_id=1,
            payload=UserKnowledgeProfileCreate(skill_entity_ids=[1, 2, 3]),
        )
        assert profile.user_id == 1
        assert len(profile.skill_entity_ids) == 3

        updated = create_or_update_user_profile(
            db_session, user_id=1,
            payload=UserKnowledgeProfileUpdate(skill_entity_ids=[1, 2, 3, 4]),
        )
        assert len(updated.skill_entity_ids) == 4

    def test_add_skill_to_profile(self, db_session):
        """Test adding a skill to user profile (creates profile if needed)."""
        skill = create_entity(db_session, user_id=1, payload=KnowledgeEntityCreate(
            entity_id="skill-python", entity_type=EntityType.SKILL, name="Python"))

        profile = add_skill_to_profile(db_session, user_id=1, skill_entity_id=skill.id)
        assert skill.id in profile.skill_entity_ids

    def test_remove_skill_from_profile(self, db_session):
        """Test removing a skill from user profile."""
        skill = create_entity(db_session, user_id=1, payload=KnowledgeEntityCreate(
            entity_id="skill-python", entity_type=EntityType.SKILL, name="Python"))
        add_skill_to_profile(db_session, user_id=1, skill_entity_id=skill.id)

        profile = remove_skill_from_profile(db_session, user_id=1, skill_entity_id=skill.id)
        assert skill.id not in (profile.skill_entity_ids or [])

    def test_add_target_role(self, db_session):
        """Test adding a target role to user profile."""
        role = create_entity(db_session, user_id=1, payload=KnowledgeEntityCreate(
            entity_id="role-senior", entity_type=EntityType.ROLE, name="Senior Engineer"))

        profile = add_target_role(db_session, user_id=1, role_entity_id=role.id)
        assert role.id in (profile.target_role_entity_ids or [])

    def test_add_learning_goal(self, db_session):
        """Test adding a learning goal to user profile."""
        skill = create_entity(db_session, user_id=1, payload=KnowledgeEntityCreate(
            entity_id="skill-k8s", entity_type=EntityType.SKILL, name="Kubernetes"))

        profile = add_learning_goal(db_session, user_id=1, skill_entity_id=skill.id)
        assert skill.id in (profile.learning_skill_entity_ids or [])


class TestGraphAlgorithms:
    """Tests for graph algorithms (PageRank, centrality, communities)."""

    def test_compute_pagerank(self, db_session):
        """Test PageRank computation (sum should be ~1.0)."""
        a = create_entity(db_session, user_id=1, payload=KnowledgeEntityCreate(
            entity_id="a", entity_type=EntityType.SKILL, name="A"))
        b = create_entity(db_session, user_id=1, payload=KnowledgeEntityCreate(
            entity_id="b", entity_type=EntityType.SKILL, name="B"))
        c = create_entity(db_session, user_id=1, payload=KnowledgeEntityCreate(
            entity_id="c", entity_type=EntityType.SKILL, name="C"))

        create_relationship(db_session, payload=KnowledgeRelationshipCreate(
            source_entity_id=a.id, target_entity_id=b.id,
            relationship_type=RelationshipType.RELATED_TO,
        ))
        create_relationship(db_session, payload=KnowledgeRelationshipCreate(
            source_entity_id=b.id, target_entity_id=c.id,
            relationship_type=RelationshipType.RELATED_TO,
        ))
        create_relationship(db_session, payload=KnowledgeRelationshipCreate(
            source_entity_id=c.id, target_entity_id=a.id,
            relationship_type=RelationshipType.RELATED_TO,
        ))

        results = compute_pagerank(db_session, damping=0.85, iterations=100)

        assert a.id in results
        assert b.id in results
        assert c.id in results

        # All should have non-zero PageRank
        assert all(v > 0 for v in results.values())

        # Sum should be close to 1.0
        total = sum(results.values())
        assert 0.99 <= total <= 1.01

    def test_compute_degree_centrality(self, db_session):
        """Test degree centrality: each relationship adds to both source and target."""
        a = create_entity(db_session, user_id=1, payload=KnowledgeEntityCreate(
            entity_id="a", entity_type=EntityType.SKILL, name="A"))
        b = create_entity(db_session, user_id=1, payload=KnowledgeEntityCreate(
            entity_id="b", entity_type=EntityType.SKILL, name="B"))
        c = create_entity(db_session, user_id=1, payload=KnowledgeEntityCreate(
            entity_id="c", entity_type=EntityType.SKILL, name="C"))

        # A connects to B and C; B connects to C
        create_relationship(db_session, payload=KnowledgeRelationshipCreate(
            source_entity_id=a.id, target_entity_id=b.id,
            relationship_type=RelationshipType.RELATED_TO,
        ))
        create_relationship(db_session, payload=KnowledgeRelationshipCreate(
            source_entity_id=a.id, target_entity_id=c.id,
            relationship_type=RelationshipType.RELATED_TO,
        ))
        create_relationship(db_session, payload=KnowledgeRelationshipCreate(
            source_entity_id=b.id, target_entity_id=c.id,
            relationship_type=RelationshipType.RELATED_TO,
        ))

        results = compute_degree_centrality(db_session)

        # n=3, max_degree=2
        # A: out to B, out to C → degree 2
        # B: in from A, out to C → degree 2
        # C: in from A, in from B → degree 2
        assert results[a.id] == pytest.approx(2 / 2)
        assert results[b.id] == pytest.approx(2 / 2)
        assert results[c.id] == pytest.approx(2 / 2)

    def test_compute_betweenness_centrality(self, db_session):
        """Test betweenness centrality: middle node in a chain has highest value."""
        a = create_entity(db_session, user_id=1, payload=KnowledgeEntityCreate(
            entity_id="a", entity_type=EntityType.SKILL, name="A"))
        b = create_entity(db_session, user_id=1, payload=KnowledgeEntityCreate(
            entity_id="b", entity_type=EntityType.SKILL, name="B"))
        c = create_entity(db_session, user_id=1, payload=KnowledgeEntityCreate(
            entity_id="c", entity_type=EntityType.SKILL, name="C"))

        create_relationship(db_session, payload=KnowledgeRelationshipCreate(
            source_entity_id=a.id, target_entity_id=b.id,
            relationship_type=RelationshipType.RELATED_TO,
        ))
        create_relationship(db_session, payload=KnowledgeRelationshipCreate(
            source_entity_id=b.id, target_entity_id=c.id,
            relationship_type=RelationshipType.RELATED_TO,
        ))

        results = compute_betweenness_centrality(db_session, sample_size=10)

        # B is on the only path between A and C, so B has highest betweenness
        assert results[b.id] > results[a.id]
        assert results[b.id] > results[c.id]

    def test_detect_communities(self, db_session):
        """Test community detection returns dict mapping entity_id → community_id."""
        skill1 = create_entity(db_session, user_id=1, payload=KnowledgeEntityCreate(
            entity_id="skill-1", entity_type=EntityType.SKILL, name="Skill 1"))
        skill2 = create_entity(db_session, user_id=1, payload=KnowledgeEntityCreate(
            entity_id="skill-2", entity_type=EntityType.SKILL, name="Skill 2"))
        role1 = create_entity(db_session, user_id=1, payload=KnowledgeEntityCreate(
            entity_id="role-1", entity_type=EntityType.ROLE, name="Role 1"))

        communities = detect_communities(db_session, resolution=1.0)

        # Returns dict[int, int]
        assert isinstance(communities, dict)
        assert skill1.id in communities
        assert skill2.id in communities
        assert role1.id in communities

        # Skills should be in the same community as each other
        assert communities[skill1.id] == communities[skill2.id]
        # Roles should be in a different community
        assert communities[skill1.id] != communities[role1.id]

    def test_update_all_graph_metrics(self, db_session):
        """Test updating all graph metrics persists analytics to DB."""
        a = create_entity(db_session, user_id=1, payload=KnowledgeEntityCreate(
            entity_id="a", entity_type=EntityType.SKILL, name="A"))
        b = create_entity(db_session, user_id=1, payload=KnowledgeEntityCreate(
            entity_id="b", entity_type=EntityType.SKILL, name="B"))
        create_relationship(db_session, payload=KnowledgeRelationshipCreate(
            source_entity_id=a.id, target_entity_id=b.id,
            relationship_type=RelationshipType.RELATED_TO,
        ))

        results = update_all_graph_metrics(db_session)

        assert "pagerank" in results
        assert "degree_centrality" in results
        assert "betweenness_centrality" in results
        assert "communities" in results
        assert results["pagerank"] >= 2

        # Check analytics were persisted (returns a list)
        analytics_a = get_graph_analytics(db_session, entity_id=a.id, metric_name="pagerank")
        assert len(analytics_a) == 1
        assert analytics_a[0].metric_value is not None
        assert analytics_a[0].metric_value > 0
