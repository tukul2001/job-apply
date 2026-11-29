from app.core.database import Base
from app.models.models import User, CandidateProfile, Job, Application
from app.models.resume import Resume, ResumeStatus, ResumeVersion
from app.models.ai_settings import AIProviderSetting, AITaskRouting
from app.models.jd import JDAnalysis, MatchScore
from app.models.career import CoverLetter
from app.models.browser import BrowserSession
from app.models.interview import InterviewSession, AssistantMessage
from app.models.company_intelligence import (
    CompanyProfile,
    CompanyContact,
    RecruiterProfile,
    JobCompanyRelationship,
    JobContactRelationship,
    ContactSource,
    ContactVerificationHistory,
    OutreachEmailDraft,
    ContactResearchJob,
    VerificationLevel,
    VerificationMethod,
    ContactSourceType,
    ResearchStatus,
    SeniorityLevel,
    CompanySize,
    OutreachTemplateType,
    DraftStatus,
)
from app.models.job_discovery import (
    JobSource,
    JobType,
    JobLevel,
    JobStatus,
    DiscoveredJob,
    NormalizedJob,
    JobAlert,
    JobMatch,
    ScrapingJob,
    JobMonitorConfig,
)
from app.models.cover_letter import (
    CoverLetterV2,
    CoverLetterStatus,
    CoverLetterTone,
    CoverLetterTemplateType,
    CoverLetterTemplate,
    CoverLetterSnippet,
    CoverLetterAnalysis,
)
from app.models.recruiter_outreach import (
    OutreachChannel,
    OutreachDirection,
    OutreachStatus,
    OutreachType,
    RecruiterInteraction,
    OutreachSequence,
    OutreachSequenceStep,
    OutreachTemplate,
    OutreachAnalytics,
    ContactRelationship,
)
from app.models.email_intelligence import (
    EmailProvider,
    EmailFolder,
    EmailClassification,
    EmailSyncStatus,
    EmailAccount,
    EmailMessage,
    EmailClassificationRule,
    EmailSyncLog,
    EmailTemplate,
    CalendarEvent,
)
from app.models.agent_orchestration import (
    RegisteredAgent,
    AgentType,
    AgentStatus,
    AgentCapability,
    AgentTask,
    TaskStatus,
    TaskPriority,
    AgentMessage,
    MessageType,
    SharedContext,
    AgentWorkflow,
    WorkflowExecution,
    AgentMetric,
)
from app.models.knowledge_graph import (
    KnowledgeEntity,
    EntityType,
    EntityConfidence,
    KnowledgeRelationship,
    RelationshipType,
    SkillGap,
    CareerPath,
    LearningResource,
    GraphAnalytics,
    UserKnowledgeProfile,
)
from app.models.autonomous_search import (
    AutonomousSearchConfig,
    SearchStrategy,
    SearchFrequency,
    SearchStatus,
    SearchJob,
    SearchResult,
    ApplicationWorkflow,
    SearchAnalytics,
    SearchSchedule,
    SearchFeedback,
)
from app.models.integrations import (
    ProviderType,
    ProviderStatus,
    JobProvider,
    IntegrationCredential,
    JobSyncLog,
)
from app.models.portal import PortalSkill
from app.models.template import TemplateRegistry
from app.models.sync import NotionSyncConfig, GmailSyncConfig, SyncJob
