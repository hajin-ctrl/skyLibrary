"""TASK-04 Pydantic v2 transport contracts. No persistence or runtime handlers.
JSON input is validated strictly (UUID/datetime JSON strings accepted).
Never serialize ORM models directly into public responses.
"""
from __future__ import annotations
from datetime import date
from typing import Annotated, Literal
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field, AwareDatetime, StringConstraints, model_validator, field_validator
import re

class DTO(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True, str_strip_whitespace=False)

Text = Annotated[str, StringConstraints(min_length=1,max_length=500)]
LongText = Annotated[str, StringConstraints(min_length=1,max_length=8000)]
Message = Annotated[str, StringConstraints(min_length=1,max_length=2000)]
Email = Annotated[str, StringConstraints(min_length=3,max_length=254,pattern=r'^[^\s@]+@[^\s@]+\.[^\s@]+$')]
Username = Annotated[str, StringConstraints(min_length=3,max_length=64,pattern=r'^[a-zA-Z0-9_.-]+$')]
Name = Annotated[str, StringConstraints(min_length=1,max_length=100)]
Password = Annotated[str, StringConstraints(min_length=8,max_length=128)]
Secret = Annotated[str, StringConstraints(min_length=1,max_length=4096)]
Code = Annotated[str, StringConstraints(min_length=1,max_length=64)]
Hash = Annotated[str, StringConstraints(pattern=r'^[0-9a-f]{64}$')]
URL = Annotated[str, StringConstraints(min_length=9,max_length=2048,pattern=r'^https://[^\s]+$')]
Grade = Literal['E12','E34','E56','M','H']
Role = Literal['USER','CONTENT_EDITOR','CONTENT_REVIEWER','ADMIN','SUPER_ADMIN']
Kind = Literal['video','quiz','rag_document','emergency','simulation','card_news']
Revision = Annotated[int, Field(ge=0,le=2147483647)]
Positive = Annotated[int, Field(gt=0,le=2147483647)]
Count = Annotated[int, Field(ge=0,le=2147483647)]
Seconds = Annotated[float, Field(ge=0,le=86400)]
Percent = Annotated[float, Field(ge=0,le=100)]
Limit = Annotated[int, Field(ge=1,le=100)]
Lat = Annotated[float, Field(ge=-90,le=90)]
Lon = Annotated[float, Field(ge=-180,le=180)]
Status = Literal['queued','running','succeeded','failed','cancelled','expired']
Freshness = Literal['fresh','stale','unavailable']
Action = Literal['dial_119','dial_112','seek_adult','request_location','open_aed_map','open_shelter_map']

class Empty(DTO): pass
class Meta(DTO):
    request_id: UUID
    updated_at: AwareDatetime | None = None
class ErrorDetail(DTO):
    code: Code
    message: Text
    retryable: bool = False
    fields: list[Code] = Field(default_factory=list,max_length=20)
class ErrorResponse(DTO):
    success: Literal[False]
    error: ErrorDetail
    meta: Meta
class PageQuery(DTO):
    cursor: Annotated[str,StringConstraints(max_length=512)] | None = None
    limit: Limit = 20
class PageInfo(DTO):
    next_cursor: str | None
class Ack(DTO):
    accepted: Literal[True] = True
class Policy(DTO):
    id: UUID
    policy_type: Code
    version: Code
    document_url: URL
    effective_at: AwareDatetime
class ConsentInput(DTO):
    policy_version_id: UUID
    decision: Literal['accepted','withdrawn']
class RegisterIn(DTO):
    username: Username
    display_name: Name
    email: Email
    password: Password
    password_confirmation: Password
    verification_grant: Secret
    consents: list[ConsentInput] = Field(min_length=1,max_length=10)
    @model_validator(mode='after')
    def check_password(self):
        if self.password != self.password_confirmation: raise ValueError('password mismatch')
        validate_password(self.password)
        return self

def validate_password(value):
    if not (re.search(r'[A-Z]',value) and re.search(r'[a-z]',value) and re.search(r'[^a-zA-Z0-9\s]',value)): raise ValueError('password complexity')
    return value
class UsernameIn(DTO): username: Username
class EmailIn(DTO): email: Email
class Availability(DTO): available: bool
class EmailSendIn(DTO):
    email: Email
    purpose: Literal['register','change_email']
class Challenge(DTO):
    challenge_id: UUID
    expires_in: Positive
class EmailVerifyIn(DTO):
    challenge_id: UUID
    code: Annotated[str,StringConstraints(pattern=r'^[0-9]{6}$')]
class VerificationGrant(DTO):
    verification_grant: Secret
    expires_in: Positive
class LoginIn(DTO):
    username: Username
    password: Secret
class MFAIn(DTO):
    challenge_id: UUID
    code: Annotated[str,StringConstraints(pattern=r'^[0-9]{6}$')]
class TokenPair(DTO):
    access_token: Secret
    refresh_token: Secret
    token_type: Literal['Bearer'] = 'Bearer'
    expires_in: Positive
class LoginResult(DTO):
    tokens: TokenPair | None = None
    mfa_challenge: Challenge | None = None
    @model_validator(mode='after')
    def exactly_one(self):
        if (self.tokens is None)==(self.mfa_challenge is None): raise ValueError('one login outcome required')
        return self
class RefreshIn(DTO): refresh_token: Secret
class PasswordResetIn(DTO):
    reset_token: Secret
    new_password: Password
    @field_validator('new_password')
    @classmethod
    def complexity(cls,v): return validate_password(v)
class PasswordChangeIn(DTO):
    current_password: Secret
    new_password: Password
    @field_validator('new_password')
    @classmethod
    def complexity(cls,v): return validate_password(v)
class User(DTO):
    id: UUID
    username: Username
    display_name: Name
    email: Email
    roles: list[Role]
    status: Literal['pending','active','disabled','deleting']
    created_at: AwareDatetime
class UserPatch(DTO):
    display_name: Name | None = None
    email: Email | None = None
    verification_grant: Secret | None = None
    @model_validator(mode='after')
    def email_grant(self):
        if (self.email is None)!=(self.verification_grant is None): raise ValueError('email and grant required together')
        if self.display_name is None and self.email is None: raise ValueError('empty patch')
        return self
class Settings(DTO):
    grade_code: Grade | None = None
    notifications_enabled: bool = False
    save_ai_history: bool = False
class SettingsPatch(DTO):
    grade_code: Grade | None = None
    notifications_enabled: bool | None = None
    save_ai_history: bool | None = None
class ReauthIn(DTO):
    password: Secret
    action: Literal['delete_account','export_data','mfa_setup','change_roles','create_invite']
    mfa_code: Annotated[str,StringConstraints(pattern=r'^[0-9]{6}$')] | None = None
class ReauthGrant(DTO):
    reauth_token: Secret
    action: Code
    expires_in: Positive
class DeleteIn(DTO): reauth_token: Secret
class DeletionStatus(DTO):
    id: UUID
    status: Literal['pending','running','completed','failed']
    completed_at: AwareDatetime | None = None
class GradeItem(DTO):
    code: Grade
    label: Text
    sort_order: Count
class Category(DTO):
    id: UUID
    grade_code: Grade
    parent_id: UUID | None
    depth: Annotated[int,Field(ge=1,le=3)]
    code: Code
    label: Text
    sort_order: Count
class CatalogQuery(PageQuery):
    grade_code: Grade | None = None
    category_id: UUID | None = None
    q: Text | None = None
class CategoryQuery(PageQuery):
    grade_code: Grade
    parent_id: UUID | None = None
class Source(DTO):
    source_id: UUID
    agency: Text
    title: Text
    source_url: URL
    published_on: date | None
    fetched_at: AwareDatetime
    locator: Text | None = None
class ContentRef(DTO):
    content_id: UUID
    version_id: UUID
    version_no: Positive
    title: Text
    sources: list[Source] = Field(min_length=1,max_length=100)
    publication_state: Literal['published'] = 'published'
class Video(ContentRef):
    playback_type: Literal['mp4','hls','embed','external']
    playback_url: URL
    duration_seconds: Positive | None
    tracking_supported: bool
class ProgressIn(DTO):
    video_version_id: UUID
    position_seconds: Seconds
    watched_delta_seconds: Annotated[float,Field(ge=0,le=120)]
    revision: Revision
    event_type: Literal['heartbeat','pause','seek','end']
class Progress(DTO):
    video_version_id: UUID
    position_seconds: Seconds
    verified_watch_seconds: Seconds
    progress_percent: Percent | None
    status: Literal['not_started','in_progress','completed','untrackable']
    revision: Revision
    completed_at: AwareDatetime | None
    updated_at: AwareDatetime
class History(DTO):
    id: UUID
    video_version_id: UUID
    event_type: Literal['start','resume','pause','complete']
    position_seconds: Seconds | None
    created_at: AwareDatetime
class Choice(DTO):
    id: UUID
    label: Text
class Question(DTO):
    id: UUID
    question_type: Literal['single','ox','scenario']
    prompt: LongText
    points: Positive
    choices: list[Choice] = Field(min_length=2,max_length=10)
class QuizSummary(ContentRef): pass
class Quiz(ContentRef):
    questions: list[Question] = Field(min_length=1,max_length=100)
class QuizStartIn(DTO): quiz_version_id: UUID
class QuizAttempt(DTO):
    result_id: UUID
    quiz_version_id: UUID
    revision: Revision
    status: Literal['started','submitted','abandoned']
class QuizAnswerIn(DTO):
    question_id: UUID
    choice_id: UUID
class QuizSubmitIn(DTO):
    result_id: UUID
    revision: Revision
    answers: list[QuizAnswerIn] = Field(min_length=1,max_length=100)
    @model_validator(mode='after')
    def unique_questions(self):
        if len({x.question_id for x in self.answers})!=len(self.answers): raise ValueError('duplicate question')
        return self
class GradedAnswer(DTO):
    question_id: UUID
    selected_choice_id: UUID
    correct_choice_id: UUID | None
    awarded_points: Count
    explanation: LongText | None
class QuizResult(QuizAttempt):
    score: Count | None
    max_score: Positive | None
    submitted_at: AwareDatetime | None
    feedback: list[GradedAnswer] = Field(default_factory=list)
class SimulationSummary(ContentRef):
    mode: Literal['choice','dialogue','mixed']
    difficulty: Code
class SimulationStep(DTO):
    id: UUID
    prompt: LongText
    choices: list[Choice]
    is_terminal: bool
class SimulationStartIn(DTO): scenario_version_id: UUID
class SimulationSession(DTO):
    id: UUID
    scenario_version_id: UUID
    revision: Revision
    status: Literal['started','completed','abandoned']
    step: SimulationStep | None
    feedback: Text | None = None
class SimulationAnswerIn(DTO):
    session_id: UUID
    step_id: UUID
    revision: Revision
    choice_id: UUID | None = None
    message: Message | None = None
    @model_validator(mode='after')
    def exactly_one(self):
        if (self.choice_id is None)==(self.message is None): raise ValueError('one answer required')
        return self
class SimulationCompleteIn(DTO):
    session_id: UUID
    revision: Revision
class SimulationResult(DTO):
    session_id: UUID
    score: Count
    max_score: Positive
    completed_at: AwareDatetime
class ChatIn(DTO):
    message: Message
    grade_code: Grade | None = None
    conversation_id: UUID | None = None
    context_token: Secret | None = None
    revision: Revision = 0
    @model_validator(mode='after')
    def mutually_exclusive_context(self):
        if self.conversation_id is not None and self.context_token is not None: raise ValueError('one context only')
        return self
class ConversationCreate(DTO):
    mode: Literal['education','live']
    title: Name
class Conversation(DTO):
    id: UUID
    title: Name
    mode: Literal['education','live']
    expires_at: AwareDatetime
    updated_at: AwareDatetime
class Citation(Source):
    chunk_id: UUID
    document_version_id: UUID
class ChatMessage(DTO):
    id: UUID
    role: Literal['user','assistant']
    body: LongText
    ordinal: Count
    citations: list[Citation]
    created_at: AwareDatetime
class ConversationDetail(Conversation):
    messages: list[ChatMessage]
    next_cursor: str | None
class ChatResult(DTO):
    mode: Literal['education','live','abstain','emergency_redirect']
    context_token: Secret | None = None
    answer: LongText | None
    citations: list[Citation] = Field(default_factory=list,max_length=20)
    actions: list[Action] = Field(default_factory=list,max_length=6)
    revision: Revision
    @model_validator(mode='after')
    def safe_shape(self):
        if self.mode=='emergency_redirect' and (self.answer is not None or self.context_token is not None or self.citations or any(a not in ('dial_119','dial_112','seek_adult') for a in self.actions)): raise ValueError('no generated emergency text')
        if self.mode=='education' and (not self.answer or not self.citations): raise ValueError('education needs evidence')
        return self
class Job(DTO):
    id: UUID
    kind: Code
    status: Status
    deadline: AwareDatetime
    error_code: Code | None = None
    finished_at: AwareDatetime | None = None
class AIJob(Job):
    result: ChatResult | None = None
class EmergencyAnalyzeIn(DTO):
    scenario_id: UUID | None = None
    message: Message | None = None
    @model_validator(mode='after')
    def has_input(self):
        if self.scenario_id is None and self.message is None: raise ValueError('scenario or description required')
        return self
class EmergencyRespondIn(DTO):
    session_token: Secret
    revision: Revision
    question_id: UUID
    option_id: UUID | None = None
    message: Message | None = None
    @model_validator(mode='after')
    def exactly_one(self):
        if (self.option_id is None)==(self.message is None): raise ValueError('one answer required')
        return self
class EmergencyOption(DTO):
    id: UUID
    label: Text
class EmergencyQuestion(DTO):
    id: UUID
    approved_text: Text
    choices: list[EmergencyOption] = Field(min_length=1,max_length=12)
class EmergencyResult(DTO):
    mode: Literal['approved_protocol','fallback']
    session_token: Secret | None = None
    scenario_id: UUID | None = None
    protocol_version_id: UUID | None = None
    step_id: UUID | None = None
    approved_text: LongText | None = None
    question: EmergencyQuestion | None = None
    actions: list[Action] = Field(max_length=6)
    sources: list[Source] = Field(default_factory=list,max_length=20)
    revision: Revision = 0
    terminal: bool
    @model_validator(mode='after')
    def approved_shape(self):
        if self.mode=='fallback' and (any(v is not None for v in [self.approved_text,self.protocol_version_id,self.step_id,self.question,self.session_token]) or self.sources or any(a not in ('dial_119','dial_112','seek_adult') for a in self.actions)): raise ValueError('fallback only local fixed UI')
        if self.mode=='approved_protocol' and (not self.protocol_version_id or not self.step_id or not self.approved_text or not self.sources): raise ValueError('approved protocol requires provenance')
        return self
class EmergencyScenario(ContentRef): scenario_code: Code
class OfflineManifest(DTO):
    bundle_id: UUID
    bundle_no: Positive
    schema_version: Positive
    min_app_version: Positive
    content_hash: Hash
    signing_key_id: Code
    signature: Secret
    issued_at: AwareDatetime
    expires_at: AwareDatetime
class OfflineVersion(DTO):
    manifest: OfflineManifest | None
    revoked_bundle_nos: list[Positive]
class OfflineBundle(DTO):
    manifest: OfflineManifest
    payload_base64: Annotated[str,StringConstraints(max_length=14000000)]
class Region(DTO):
    code: Code
    name: Text
    parent_code: Code | None
class RegionQuery(PageQuery):
    q: Text | None = None
    parent_code: Code | None = None
class Coordinates(DTO):
    latitude: Lat
    longitude: Lon
class LocationSearch(DTO):
    coordinates: Coordinates | None = None
    region_code: Code | None = None
    radius_m: Annotated[int,Field(ge=100,le=50000)] = 3000
    limit: Annotated[int,Field(ge=1,le=50)] = 20
    @model_validator(mode='after')
    def exactly_one(self):
        if (self.coordinates is None)==(self.region_code is None): raise ValueError('coordinates or region required')
        return self
class ShelterSearch(LocationSearch): disaster_type: Code | None = None
class LiveQuery(PageQuery):
    region_code: Code | None = None
class AirQuery(DTO):
    region_code: Code | None = None
    station_id: UUID | None = None
    @model_validator(mode='after')
    def one(self):
        if (self.region_code is None)==(self.station_id is None): raise ValueError('region or station required')
        return self
class InfectionQuery(LiveQuery): topic: Text | None = None
class DateQuery(PageQuery): publish_date: date | None = None
class LiveMeta(DTO):
    freshness: Freshness
    fetched_at: AwareDatetime | None
    expires_at: AwareDatetime | None
    observed_at: AwareDatetime | None
    source: Source | None
class Facility(DTO):
    id: UUID
    name: Text
    address: Text | None
    coordinates: Coordinates
    distance_m: Annotated[float,Field(ge=0)] | None
    availability: Literal['available','unavailable','unknown']
    observed_at: AwareDatetime | None
    fetched_at: AwareDatetime
    expires_at: AwareDatetime
    source: Source
class AED(Facility):
    opening_hours: Text | None
    manager_name: Text | None
    access_note: Text | None
class Shelter(Facility):
    shelter_type: Code
    disaster_types: list[Code]
class Disaster(DTO):
    id: UUID
    region_code: Code
    disaster_type: Code
    body: LongText
    issued_at: AwareDatetime
    source: Source
class AirMeasurement(DTO):
    station_id: UUID
    station_name: Text
    measured_at: AwareDatetime
    pm10: Annotated[float,Field(ge=0)] | None
    pm25: Annotated[float,Field(ge=0)] | None
    pm10_grade: Code | None
    pm25_grade: Code | None
class AirAlert(DTO):
    id: UUID
    region_code: Code
    pollutant: Literal['PM10','PM25']
    alert_level: Literal['advisory','warning']
    issued_at: AwareDatetime
    ended_at: AwareDatetime | None
    source: Source
class AirQuality(DTO):
    measurement: AirMeasurement | None
    alerts: list[AirAlert] | None
    measurement_status: LiveMeta
    alert_status: LiveMeta
class Infection(DTO):
    id: UUID
    title: Text
    summary: LongText
    published_at: AwareDatetime | None
    is_official: bool
    source: Source
class CardNews(ContentRef):
    publish_date: date
    slot: Annotated[int,Field(ge=1,le=3)]
    body: LongText
class AppVersion(DTO):
    version_code: Positive
    version_name: Code
    min_supported_code: Positive
    download_url: URL
    sha256: Hash
    released_at: AwareDatetime
class AppConfig(DTO):
    registration_enabled: bool
    personal_records_enabled: bool
    ai_enabled: bool
    history_enabled: bool
    emergency_online_enabled: bool
    notification_enabled: bool
    maintenance: bool
class ReportIn(DTO):
    version_id: UUID
    reason_code: Literal['broken_link','incorrect','unsafe','other']
    note: Annotated[str,StringConstraints(max_length=500)] | None = None
class Report(DTO):
    id: UUID
    status: Code
class NotificationIn(DTO): token: Secret
class Health(DTO): status: Literal['ok','not_ready']

# Administrative inputs are distinct from public DTOs; never include raw secrets.
class AdminQuery(PageQuery):
    q: Text | None = None
class AdminUserPatch(DTO):
    status: Literal['active','disabled']
class RolesIn(DTO):
    roles: list[Role] = Field(min_length=1,max_length=5)
class InviteIn(DTO):
    role: Role
    expires_in: Annotated[int,Field(ge=60,le=86400)]
class Invite(DTO):
    id: UUID
    code: Secret
    expires_at: AwareDatetime
class InviteAccept(DTO): code: Secret
class MFASetup(DTO):
    challenge_id: UUID
    provisioning_uri: Secret
    expires_in: Positive
class SourceInput(DTO):
    agency: Text
    title: Text
    source_url: URL
    published_on: date | None
    license_note: Text
    locator: Text
class ContentDraft(DTO):
    title: Text
    sources: list[SourceInput] = Field(min_length=1,max_length=100)
    grade_codes: list[Grade] = Field(max_length=5)
    category_ids: list[UUID] = Field(max_length=100)
    expected_version_id: UUID | None = None
class VideoDraft(ContentDraft):
    playback_type: Literal['mp4','hls','embed','external']
    playback_url: URL
    duration_seconds: Positive | None = None
    provider_video_id: Code | None = None
class DraftChoice(DTO):
    label: Text
    is_correct: bool
class DraftQuestion(DTO):
    question_type: Literal['single','ox','scenario']
    prompt: LongText
    explanation: LongText
    points: Positive
    choices: list[DraftChoice] = Field(min_length=2,max_length=10)
    @model_validator(mode='after')
    def one_correct(self):
        if sum(c.is_correct for c in self.choices)!=1: raise ValueError('exactly one correct choice')
        if self.question_type=='ox' and len(self.choices)!=2: raise ValueError('ox requires two choices')
        return self
class QuizDraft(ContentDraft):
    video_version_id: UUID | None = None
    pass_percent: Percent
    questions: list[DraftQuestion] = Field(min_length=1,max_length=100)
class DraftSimulationChoice(DTO):
    label: Text
    feedback: Text
    points: Count
    next_step_code: Code | None = None
class DraftSimulationStep(DTO):
    step_code: Code
    prompt: LongText
    is_entry: bool
    is_terminal: bool
    choices: list[DraftSimulationChoice] = Field(max_length=12)
class SimulationDraft(ContentDraft):
    mode: Literal['choice','dialogue','mixed']
    difficulty: Code
    steps: list[DraftSimulationStep] = Field(min_length=1,max_length=100)
class DraftEmergencyOption(DTO):
    answer_code: Code
    approved_label: Text
    next_step_code: Code
class DraftEmergencyQuestion(DTO):
    fact_code: Code
    approved_text: Text
    priority: Count
    options: list[DraftEmergencyOption] = Field(min_length=1,max_length=12)
class DraftEmergencyStep(DTO):
    step_code: Code
    approved_text: LongText
    action_ids: list[Action]
    prohibitions: list[LongText]
    is_entry: bool
    is_terminal: bool
    questions: list[DraftEmergencyQuestion] = Field(max_length=12)
class EmergencyDraft(ContentDraft):
    scenario_code: Code
    schema_version: Positive
    required_facts: list[Code]
    max_questions: Annotated[int,Field(ge=0,le=10)]
    steps: list[DraftEmergencyStep] = Field(min_length=1,max_length=100)
class UploadIn(DTO):
    media_type: Literal['application/pdf','application/x-hwp','application/vnd.hancom.hwp','application/vnd.hancom.hwpx','text/html']
    sha256: Hash
    payload_base64: Annotated[str,StringConstraints(min_length=1,max_length=28000000)]
class UploadReceipt(DTO):
    upload_token: Secret
    sha256: Hash
    expires_in: Positive
class RagDraft(ContentDraft):
    upload_token: Secret
    document_date: date | None = None
class CardDraft(ContentDraft):
    publish_date: date
    slot: Annotated[int,Field(ge=1,le=3)]
    body: LongText
class DraftRef(DTO):
    content_id: UUID
    version_id: UUID
    version_no: Positive
    kind: Kind
    title: Text
    body_hash: Hash
    sealed_at: AwareDatetime | None
class ReviewIn(DTO):
    version_id: UUID
    reviewed_hash: Hash
    decision: Literal['approved','rejected']
    review_note: LongText
class Review(DTO):
    id: UUID
    version_id: UUID
    decision: Literal['approved','rejected']
    reviewed_hash: Hash
    created_at: AwareDatetime
class PublishIn(DTO):
    version_id: UUID
    review_id: UUID
    expected_publication_id: UUID | None = None
    expires_at: AwareDatetime | None = None
class Publication(DTO):
    id: UUID
    content_id: UUID
    version_id: UUID
    published_at: AwareDatetime
    expires_at: AwareDatetime | None
    revoked_at: AwareDatetime | None
class RevokeIn(DTO):
    publication_id: UUID
    reason: Text
class ValidateVideoIn(DTO):
    version_id: UUID
    result: Literal['pass','fail','unknown']
    source_ok: bool
    playback_ok: bool
    mapping_ok: bool
    license_ok: bool
    note: Text
class GenerateQuizIn(DTO):
    video_version_id: UUID
    grade_code: Grade
    count: Annotated[int,Field(ge=1,le=20)]
class GenerateCardIn(DTO): publish_date: date
class ReindexIn(DTO): model_id: UUID
class IndexReviewIn(DTO):
    evaluation_run_id: UUID
    expected_status: Literal['staging','approved']
class IndexInfo(DTO):
    id: UUID
    model_id: UUID
    release_no: Positive
    status: Literal['staging','approved','active','retired','failed']
class BundleIn(DTO):
    protocol_version_ids: list[UUID] = Field(min_length=1,max_length=1000)
    min_app_version: Positive
    expires_at: AwareDatetime
class AuditItem(DTO):
    id: UUID
    actor_id: UUID | None
    action: Code
    target_type: Code
    target_id: UUID | None
    outcome: Code
    request_id: UUID
    created_at: AwareDatetime
class IntegrationItem(DTO):
    provider: Code
    status: Code
    last_success_at: AwareDatetime | None
    last_attempt_at: AwareDatetime | None
    error_code: Code | None
class SystemStatus(DTO):
    status: Literal['ok','degraded','unavailable']
    integrations: list[IntegrationItem]
class AppVersionIn(DTO):
    version_code: Positive
    version_name: Code
    min_supported_code: Positive
    download_url: URL
    sha256: Hash
class ExportStatus(DTO):
    job: Job
    download_token: Secret | None = None
class ExportDownloadIn(DTO): download_token: Secret
class ExportData(DTO):
    # bounded, redacted data archive; no password hashes or auth credentials
    archive_base64: Annotated[str,StringConstraints(max_length=28000000)]
    sha256: Hash
class DeleteStatusIn(DTO): receipt_token: Secret
class DeletionReceipt(DeletionStatus): receipt_token: Secret
class ContentStatusQuery(PageQuery): kind: Kind | None = None
class ReportResolveIn(DTO): status: Literal['resolved','dismissed']
class RagDraftRead(ContentDraft):
    document_date: date | None = None
    file_sha256: Hash
    extraction_status: Code
class ContentReportDetail(Report):
    version_id: UUID
    reason_code: Code
    redacted_note: Text | None
class AdminDraftDetail(DraftRef): pass
class RegionFacilityQuery(DTO):
    region_code: Code
    limit: Annotated[int,Field(ge=1,le=50)] = 20
class RegionShelterQuery(RegionFacilityQuery): disaster_type: Code | None = None
class EmergencyScenarioDetail(EmergencyScenario):
    entry: EmergencyResult
class JobEnvelope(DTO):
    job_id: UUID
    kind: Code
    request_id: UUID
    actor_ref: UUID | None
    scoped_resource_id: UUID | None
    idempotency_key: Hash | None
    deadline: AwareDatetime
    schema_version: Positive
class JobResult(DTO):
    job_id: UUID
    status: Status
    result_ref: UUID | None
    error_code: Code | None
    finished_at: AwareDatetime | None
class LiveAED(DTO):
    items: list[AED] | None
    status: LiveMeta
    @model_validator(mode='after')
    def validate_availability(self):
        if (self.items is None)!=(self.status.freshness=='unavailable'): raise ValueError('unavailable items must be null; available items must be a list')
        return self

class LiveShelter(DTO):
    items: list[Shelter] | None
    status: LiveMeta
    @model_validator(mode='after')
    def validate_availability(self):
        if (self.items is None)!=(self.status.freshness=='unavailable'): raise ValueError('unavailable items must be null; available items must be a list')
        return self

class LiveDisaster(DTO):
    items: list[Disaster] | None
    status: LiveMeta
    next_cursor: str | None = None
    @model_validator(mode='after')
    def validate_availability(self):
        if (self.items is None)!=(self.status.freshness=='unavailable'): raise ValueError('unavailable items must be null; available items must be a list')
        return self

class LiveInfection(DTO):
    items: list[Infection] | None
    status: LiveMeta
    next_cursor: str | None = None
    @model_validator(mode='after')
    def validate_availability(self):
        if (self.items is None)!=(self.status.freshness=='unavailable'): raise ValueError('unavailable items must be null; available items must be a list')
        return self

class EmergencyProtocolQuery(DTO):
    scenario_id: UUID
    protocol_version_id: UUID | None = None
class EducationSearch(DTO):
    query: Message
    grade_code: Grade | None = None
    category_id: UUID | None = None
class Evidence(Citation): excerpt: LongText
class EvidenceList(DTO): items: list[Evidence] = Field(max_length=5)
class LocationAction(DTO): action: Literal['request_location'] = 'request_location'
class CallScreenIn(DTO): service: Literal['119','112']
class CallScreenAction(DTO): action: Literal['dial_119','dial_112']
class ToolContentQuery(DTO):
    grade_code: Grade | None = None
    category_id: UUID | None = None
class ScenarioQuery(DTO): scenario_id: UUID
class CardDate(DTO): publish_date: date | None = None
class ContentList(DTO): items: list[Video] = Field(max_length=20)
class CardList(DTO): items: list[CardNews] = Field(max_length=3)
class ToolRegion(DTO): region_code: Code
class ToolInfection(DTO):
    region_code: Code | None = None
    topic: Text | None = None
class ProtocolReference(DTO):
    scenario_id: UUID
    protocol_version_id: UUID
    entry_step_id: UUID
    source_ids: list[UUID] = Field(min_length=1,max_length=20)

class VideoDraftDetail(DTO):
    version: DraftRef
    draft: VideoDraft
class QuizDraftDetail(DTO):
    version: DraftRef
    draft: QuizDraft
class SimulationDraftDetail(DTO):
    version: DraftRef
    draft: SimulationDraft
class RagDraftDetail(DTO):
    version: DraftRef
    draft: RagDraftRead
class CardDraftDetail(DTO):
    version: DraftRef
    draft: CardDraft
class EmergencyDraftDetail(DTO):
    version: DraftRef
    draft: EmergencyDraft
class ToolLocationSearch(DTO):
    region_code: Code | None = None
    use_consented_location: bool = False
    radius_m: Annotated[int,Field(ge=100,le=50000)] = 3000
    limit: Annotated[int,Field(ge=1,le=50)] = 20
    @model_validator(mode='after')
    def location_choice(self):
        if (self.region_code is not None)==self.use_consented_location: raise ValueError('region or consented location required')
        return self
class ToolShelterSearch(ToolLocationSearch): disaster_type: Code | None = None
