"""Pydantic schemas package."""

from app.schemas.user import UserCreate, UserOut, UserLogin
from app.schemas.profile import CandidateProfileIn, CandidateProfileOut
from app.schemas.resume import ResumeOut, ResumeParsedOut, ResumeVersionOut, ResumeVersionCreate
from app.schemas.ai_settings import ProviderSettingIn, RoutingIn
from app.schemas.jd import JDAnalysisOut, MatchIn, MatchOut, MatchScoreOut
from app.schemas.career import TailoredResumeOut, CoverLetterIn, CoverLetterOut, TailorIn
from app.schemas.browser import BrowserSessionIn, ApproveIn, BrowserSessionOut, BrowserSessionCreated, ConfirmIn
from app.schemas.interview import InterviewSessionIn, InterviewQuestion, InterviewSessionOut, AnswerIn, CompleteIn
from app.schemas.application import ApplicationIn, ApplicationOut, StatusOut, BoardOut
from app.schemas.jobs import JobIn, JobOut, IngestIn, IngestResult

from app.schemas.job_discovery import (
    JobSourceBase, JobSourceCreate, JobSourceUpdate, JobSourceResponse,
    DiscoveredJobBase, DiscoveredJobCreate, DiscoveredJobResponse,
    NormalizedJobBase, NormalizedJobCreate, NormalizedJobUpdate, NormalizedJobResponse,
    JobAlertBase, JobAlertCreate, JobAlertUpdate, JobAlertResponse,
    JobMatchBase, JobMatchCreate, JobMatchUpdate, JobMatchResponse,
    ScrapingJobBase, ScrapingJobCreate, ScrapingJobResponse,
    JobMonitorConfigBase, JobMonitorConfigCreate, JobMonitorConfigUpdate, JobMonitorConfigResponse,
)

from app.schemas.cover_letter import (
    CoverLetterBase, CoverLetterCreate, CoverLetterUpdate, CoverLetterResponse,
    CoverLetterTemplateBase, CoverLetterTemplateCreate, CoverLetterTemplateUpdate, CoverLetterTemplateResponse,
    CoverLetterSnippetBase, CoverLetterSnippetCreate, CoverLetterSnippetUpdate, CoverLetterSnippetResponse,
    CoverLetterAnalysisBase, CoverLetterAnalysisCreate, CoverLetterAnalysisResponse,
)

from app.schemas.recruiter_outreach import (
    RecruiterInteractionBase, RecruiterInteractionCreate, RecruiterInteractionUpdate, RecruiterInteractionResponse,
    OutreachSequenceBase, OutreachSequenceCreate, OutreachSequenceUpdate, OutreachSequenceResponse,
    OutreachSequenceStepBase, OutreachSequenceStepCreate, OutreachSequenceStepUpdate, OutreachSequenceStepResponse,
    OutreachTemplateBase, OutreachTemplateCreate, OutreachTemplateUpdate, OutreachTemplateResponse,
    OutreachAnalyticsBase, OutreachAnalyticsResponse,
    ContactRelationshipBase, ContactRelationshipCreate, ContactRelationshipUpdate, ContactRelationshipResponse,
)

from app.schemas.email_intelligence import (
    EmailAccountBase, EmailAccountCreate, EmailAccountUpdate, EmailAccountResponse,
    EmailMessageBase, EmailMessageCreate, EmailMessageUpdate, EmailMessageResponse,
    EmailClassificationRuleBase, EmailClassificationRuleCreate, EmailClassificationRuleUpdate, EmailClassificationRuleResponse,
    EmailSyncLogBase, EmailSyncLogCreate, EmailSyncLogResponse,
    EmailTemplateBase, EmailTemplateCreate, EmailTemplateUpdate, EmailTemplateResponse,
    CalendarEventBase, CalendarEventCreate, CalendarEventUpdate, CalendarEventResponse,
)

from app.schemas.agent_orchestration import (
    RegisteredAgentBase, RegisteredAgentCreate, RegisteredAgentUpdate, RegisteredAgentResponse,
    AgentTaskBase, AgentTaskCreate, AgentTaskUpdate, AgentTaskResponse,
    AgentMessageBase, AgentMessageCreate, AgentMessageResponse,
    SharedContextBase, SharedContextCreate, SharedContextUpdate, SharedContextResponse,
    AgentWorkflowBase, AgentWorkflowCreate, AgentWorkflowUpdate, AgentWorkflowResponse,
    WorkflowExecutionBase, WorkflowExecutionCreate, WorkflowExecutionUpdate, WorkflowExecutionResponse,
    AgentMetricBase, AgentMetricResponse,
)

from app.schemas.knowledge_graph import (
    KnowledgeEntityBase, KnowledgeEntityCreate, KnowledgeEntityUpdate, KnowledgeEntityResponse,
    KnowledgeRelationshipBase, KnowledgeRelationshipCreate, KnowledgeRelationshipUpdate, KnowledgeRelationshipResponse,
    SkillGapBase, SkillGapCreate, SkillGapUpdate, SkillGapResponse,
    CareerPathBase, CareerPathCreate, CareerPathUpdate, CareerPathResponse,
    LearningResourceBase, LearningResourceCreate, LearningResourceUpdate, LearningResourceResponse,
    GraphAnalyticsBase, GraphAnalyticsResponse,
    UserKnowledgeProfileBase, UserKnowledgeProfileCreate, UserKnowledgeProfileUpdate, UserKnowledgeProfileResponse,
)

from app.schemas.autonomous_search import (
    AutonomousSearchConfigBase, AutonomousSearchConfigCreate, AutonomousSearchConfigUpdate, AutonomousSearchConfigResponse,
    SearchJobBase, SearchJobCreate, SearchJobUpdate, SearchJobResponse,
    SearchResultBase, SearchResultCreate, SearchResultUpdate, SearchResultResponse,
    ApplicationWorkflowBase, ApplicationWorkflowCreate, ApplicationWorkflowUpdate, ApplicationWorkflowResponse,
    SearchAnalyticsBase, SearchAnalyticsCreate, SearchAnalyticsResponse,
    SearchScheduleBase, SearchScheduleCreate, SearchScheduleUpdate, SearchScheduleResponse,
    SearchFeedbackBase, SearchFeedbackCreate, SearchFeedbackUpdate, SearchFeedbackResponse,
)

from app.schemas.company_intelligence import (
    CompanyProfileCreate, CompanyProfileOut, CompanyProfileUpdate,
    CompanyContactCreate, CompanyContactOut, CompanyContactUpdate,
    RecruiterProfileCreate, RecruiterProfileOut, RecruiterProfileUpdate,
    ContactSourceOut,
    ContactVerificationHistoryOut,
    OutreachEmailDraftCreate, OutreachEmailDraftOut, OutreachEmailDraftUpdate,
    ContactResearchJobCreate, ContactResearchJobOut, ContactResearchJobUpdate,
    VerificationLevel, VerificationMethod, ContactSourceType, ResearchStatus,
    SeniorityLevel, CompanySize, OutreachTemplateType, DraftStatus,
    EmailVerificationRequest, EmailVerificationResult,
    OutreachGenerationRequest, OutreachGenerationResponse,
    OutreachTemplateInfo,
    CompanyResearchRequest,
)

from app.schemas.integrations import (
    JobProviderBase, JobProviderCreate, JobProviderUpdate, JobProviderResponse,
    IntegrationCredentialBase, IntegrationCredentialCreate, IntegrationCredentialUpdate, IntegrationCredentialResponse,
    JobSyncLogBase, JobSyncLogCreate, JobSyncLogResponse, JobSyncHistoryResponse,
    ProviderHealthResponse, ProviderHealthListResponse,
    ManualSyncRequest, ManualSyncResponse,
)