# Career Development Features Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Enhance the Career service at `app/services/career/service.py` with comprehensive career development features including goal management, skill gap analysis, personalized roadmap generation, learning resource and project recommendations, progress tracking, and goal templates using deterministic algorithms and existing models (`CareerPath`, `SkillGap`, `LearningResource`, `CandidateProfile`, `Resume`).

**Architecture:** Extend `app/services/career/service.py` (and potentially add helper modules or schemas if needed) to provide robust CRUD and analytic methods for career planning. The service will integrate `CandidateProfile`, `Resume` parsed skills, and Knowledge Graph models (`CareerPath`, `SkillGap`, `LearningResource`, `KnowledgeEntity`) to compute skill gaps, generate step-by-step roadmaps, recommend courses and portfolio projects, track progress/velocity, and seed/apply pre-defined career templates (e.g., "Senior Engineer", "Engineering Manager").

**Tech Stack:** Python, FastAPI, SQLAlchemy, Pydantic, SQLite/PostgreSQL.

**Spec:** User prompt requirements for career development enhancement.

## Global Constraints
- Follow existing service patterns (dependency injection with SQLAlchemy `Session`, returning Pydantic models or SQLAlchemy objects with HTTPException for 404/400).
- Use deterministic algorithms (no mandatory LLM dependency).
- Integrate with existing models: `CareerPath`, `SkillGap`, `LearningResource` from `app.models.knowledge_graph`, `CandidateProfile` from `app.models.models`, and `Resume` from `app.models.resume`.

## Review Focus
1. **Empty Resume/Profile handling:** What happens when a user has no resume or candidate profile yet when performing skill gap analysis or roadmap generation? (Handled gracefully with fallback default empty skill sets or informative exceptions/responses).
2. **Missing Knowledge Graph Entities:** What happens if the target role entity does not exist in `KnowledgeEntity`? (Deterministic fallback creates or matches dynamically, or returns a structured structural gap analysis based on strings).
3. **Circular or Invalid Roadmaps:** Ensuring step-by-step roadmaps handle loops or missing prerequisites cleanly.
4. **Progress Calculation Accuracy:** Ensuring completion rates and velocity metrics handle zero-total milestones without division-by-zero errors.

---

### Task 1: Goal Management & Goal Templates Service Methods

**Files:**
- Modify: `/home/ubuntu/ai-career-agent/backend/app/services/career/service.py`
- Test: `/home/ubuntu/ai-career-agent/backend/tests/services/test_career_development.py`

**Interfaces:**
- Consumes: `Session`, `User`, `CandidateProfile`, `KnowledgeEntity`
- Produces: `create_career_goal`, `update_career_goal`, `list_career_goals`, `get_goal_templates`, `apply_goal_template`

- [ ] **Step 1: Write the failing test for goal management and templates**

```python
def test_goal_templates_and_management():
    # Test will be implemented in test file
    pass
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest /home/ubuntu/ai-career-agent/backend/tests/services/test_career_development.py -v`
Expected: FAIL (module or functions not defined)

- [ ] **Step 3: Implement goal management and templates in `/home/ubuntu/ai-career-agent/backend/app/services/career/service.py`**

Add functions for managing career goals (using `UserKnowledgeProfile` or custom goal tables / attributes) and pre-defined goal templates ("Senior Software Engineer", "Engineering Manager", "Principal Architect", "Staff Engineer").

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest /home/ubuntu/ai-career-agent/backend/tests/services/test_career_development.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add /home/ubuntu/ai-career-agent/backend/app/services/career/service.py /home/ubuntu/ai-career-agent/backend/tests/services/test_career_development.py
git commit -m "feat(career): add goal management and goal templates"
Co-Authored-By: Claude Code <noreply@anthropic.com>
```

---

### Task 2: Skill Gap Analysis Engine

**Files:**
- Modify: `/home/ubuntu/ai-career-agent/backend/app/services/career/service.py`
- Test: `/home/ubuntu/ai-career-agent/backend/tests/services/test_career_development.py`

**Interfaces:**
- Consumes: `CandidateProfile`, `Resume.parsed_skills`, `KnowledgeEntity`, `SkillGap`
- Produces: `analyze_skill_gap(db, user_id, target_role_id_or_name)` returning `SkillGap`

- [ ] **Step 1: Write failing test for skill gap analysis**
- [ ] **Step 2: Run test to verify it fails**
- [ ] **Step 3: Implement `analyze_skill_gap` in `/home/ubuntu/ai-career-agent/backend/app/services/career/service.py`**
  - Extract user skills from `CandidateProfile.skills` and active `Resume.parsed_skills`.
  - Fetch target role requirements from `KnowledgeEntity` attributes or `CareerPath`.
  - Compute missing skills, partial skills, matching skills, and overall match score (0-100).
  - Save/update `SkillGap` record in database.
- [ ] **Step 4: Run test to verify it passes**
- [ ] **Step 5: Commit**

```bash
git add /home/ubuntu/ai-career-agent/backend/app/services/career/service.py /home/ubuntu/ai-career-agent/backend/tests/services/test_career_development.py
git commit -m "feat(career): implement deterministic skill gap analysis engine"
Co-Authored-By: Claude Code <noreply@anthropic.com>
```

---

### Task 3: Personalized Roadmap & Recommendation Generation

**Files:**
- Modify: `/home/ubuntu/ai-career-agent/backend/app/services/career/service.py`
- Test: `/home/ubuntu/ai-career-agent/backend/tests/services/test_career_development.py`

**Interfaces:**
- Consumes: `SkillGap`, `CareerPath`, `LearningResource`
- Produces: `generate_roadmap`, `recommend_learning_resources`, `recommend_projects`, `track_progress`

- [ ] **Step 1: Write failing test for roadmap and recommendations**
- [ ] **Step 2: Run test to verify it fails**
- [ ] **Step 3: Implement roadmap and recommendations in `/home/ubuntu/ai-career-agent/backend/app/services/career/service.py`**
  - `generate_roadmap`: Creates a sequential milestone plan based on skill gaps and `CareerPath`.
  - `recommend_learning_resources`: Matches missing skills to `LearningResource` entries.
  - `recommend_projects`: Suggests portfolio projects targeting skill gaps.
  - `track_progress`: Calculates completion rates, milestones achieved, and learning velocity.
- [ ] **Step 4: Run test to verify it passes**
- [ ] **Step 5: Commit**

```bash
git add /home/ubuntu/ai-career-agent/backend/app/services/career/service.py /home/ubuntu/ai-career-agent/backend/tests/services/test_career_development.py
git commit -m "feat(career): add personalized roadmap, learning/project recommendations, and progress tracking"
Co-Authored-By: Claude Code <noreply@anthropic.com>
```
