# REST API 전체 명세 (설계)

공통 prefix `/api/v1`. 상세 JSON schema는 openapi.json/yaml, Pydantic DTO는 backend/contracts/models.py.

| Method | Path | 접근 | 성공 | Request / Query | Response data | DB | 규칙 |
|---|---|---|---:|---|---|---|---|
| POST | `/admin/app/versions` | S | 201 | AppVersionIn | AppVersion | app_versions,audit_logs | verified signed artifact, SHA256, release approval required |
| GET | `/admin/audit-logs` | A | 200 | PageQuery | page:AuditItem | audit_logs | MFA; no secrets; audit read |
| GET | `/admin/card-news` | ER | 200 | AdminQuery | page:DraftRef | contents,content_versions,content_version_sources,card_news | draft catalog; MFA; not public |
| POST | `/admin/card-news` | E | 201 | CardDraft | DraftRef | contents,content_versions,content_version_sources,card_news | new draft only; source verification pending |
| POST | `/admin/card-news/generate` | E | 202 | GenerateCardIn | Job | jobs,outbox_events,daily_card_slots | draft; date/slot dedupe; review required |
| POST | `/admin/content/publish` | A | 201 | PublishIn | Publication | content_publications,content_reviews,content_versions,outbox_events | lock content; current approval/hash/source/validation; atomic replace and cache invalidation |
| GET | `/admin/content/reports` | ER | 200 | PageQuery | page:ContentReportDetail | content_reports | redacted reports |
| PATCH | `/admin/content/review` | R | 201 | ReviewIn | Review | content_reviews,content_versions | append immutable review; reviewer != author; emergency professional verification; rejection triggers revocation |
| POST | `/admin/content/revoke` | RA | 204 | RevokeIn | — | content_publications,offline_bundles,outbox_events | revoke immediately; invalidate cache/index/bundle |
| GET | `/admin/content/versions` | ER | 200 | ContentStatusQuery | page:DraftRef | contents,content_versions | filter kinds, private |
| POST | `/admin/emergency/bundles` | A | 202 | BundleIn | Job | offline_bundles,offline_bundle_members,jobs,outbox_events | approved protocol versions only; sign with separate server key; expiry <= member expiry |
| GET | `/admin/emergency/protocols` | ER | 200 | AdminQuery | page:DraftRef | contents,content_versions,content_version_sources,emergency_protocol_versions,emergency_steps,emergency_questions,emergency_question_options,emergency_branches,emergency_prohibitions | draft catalog; MFA; not public |
| POST | `/admin/emergency/protocols` | E | 201 | EmergencyDraft | DraftRef | contents,content_versions,content_version_sources,emergency_protocol_versions,emergency_steps,emergency_questions,emergency_question_options,emergency_branches,emergency_prohibitions | new draft only; source verification pending |
| GET | `/admin/integrations/status` | A | 200 | — | list:IntegrationItem | integration_status | redacted status only |
| POST | `/admin/invites` | S | 201 | InviteIn | Invite | admin_invites,audit_logs | one-time secret shown once; cannot create superadmin via generic invite |
| GET | `/admin/quizzes` | ER | 200 | AdminQuery | page:DraftRef | contents,content_versions,content_version_sources,quizzes,quiz_questions,quiz_choices | draft catalog; MFA; not public |
| POST | `/admin/quizzes` | E | 201 | QuizDraft | DraftRef | contents,content_versions,content_version_sources,quizzes,quiz_questions,quiz_choices | new draft only; source verification pending |
| POST | `/admin/quizzes/generate` | E | 202 | GenerateQuizIn | Job | jobs,outbox_events,quizzes | approved sources only; generated draft not public |
| GET | `/admin/rag/documents` | ER | 200 | AdminQuery | page:DraftRef | contents,content_versions,content_version_sources,rag_documents | draft catalog; MFA; not public |
| POST | `/admin/rag/documents` | E | 201 | RagDraft | DraftRef | contents,content_versions,content_version_sources,rag_documents | new draft only; source verification pending |
| GET | `/admin/rag/indexes` | ER | 200 | PageQuery | page:IndexInfo | rag_index_versions | private release catalog |
| POST | `/admin/rag/reindex` | E | 202 | ReindexIn | Job | rag_index_versions,rag_index_members,jobs,outbox_events | new staging index only; build and evaluate |
| POST | `/admin/rag/uploads` | E | 201 | UploadIn | UploadReceipt | rag_documents | quarantine base64 bytes; verify hash/MIME/size; isolated parser; transient upload token |
| GET | `/admin/simulations` | ER | 200 | AdminQuery | page:DraftRef | contents,content_versions,content_version_sources,simulation_scenarios,simulation_steps,simulation_choices | draft catalog; MFA; not public |
| POST | `/admin/simulations` | E | 201 | SimulationDraft | DraftRef | contents,content_versions,content_version_sources,simulation_scenarios,simulation_steps,simulation_choices | new draft only; source verification pending |
| GET | `/admin/system/status` | A | 200 | — | SystemStatus | system_events,integration_status | no credentials/internal addresses |
| GET | `/admin/users` | A | 200 | AdminQuery | page:User | users,user_roles | MFA; minimized list; audit access |
| GET | `/admin/videos` | ER | 200 | AdminQuery | page:DraftRef | contents,content_versions,content_version_sources,education_videos | draft catalog; MFA; not public |
| POST | `/admin/videos` | E | 201 | VideoDraft | DraftRef | contents,content_versions,content_version_sources,education_videos | new draft only; source verification pending |
| POST | `/admin/videos/validate` | R | 201 | ValidateVideoIn | Ack | video_validation_logs | record actual check evidence; not publication |
| POST | `/ai/chat` | U | 202 | ChatIn | AIJob | jobs,outbox_events,ai_conversations,ai_messages,ai_checkpoints | privacy gate; synchronous risk gate before queue; emergency_redirect immediate 200 response (no job created), no raw emergency persistence; transient protected payload ref |
| GET | `/ai/conversations` | U | 200 | PageQuery | page:Conversation | ai_conversations | owner; unexpired |
| POST | `/ai/conversations` | U | 201 | ConversationCreate | Conversation | ai_conversations | history consent and policy required |
| GET | `/air-quality` | G | 200 | AirQuery | AirQuality | air_quality_records,air_quality_stations,air_quality_alerts | measurement and official alert independently fresh/stale/unavailable |
| GET | `/app/config` | G | 200 | — | AppConfig | — | feature gates default false; emergency local always available |
| GET | `/app/version` | G | 200 | — | AppVersion | app_versions | latest released only; 404 if none |
| POST | `/auth/admin-invites/accept` | U | 204 | InviteAccept | — | admin_invites,user_roles,users | single-use invite; MFA enrollment required before admin access; role revalidation |
| POST | `/auth/check-email` | G | 200 | EmailIn | Ack | users | generic accepted regardless of existence; email owner verification required |
| POST | `/auth/check-id` | G | 200 | UsernameIn | Availability | users | rate limit; normalized lowercase uniqueness; enumeration policy gate |
| POST | `/auth/email/send` | G | 202 | EmailSendIn | Challenge | email_verifications,jobs,outbox_events | generic response; 5 minute challenge; purpose and actor binding for change_email; no code in response |
| POST | `/auth/email/verify` | G | 200 | EmailVerifyIn | VerificationGrant | email_verifications | max 5 attempts; opaque grant bound to challenge/email/purpose; consume once at account write |
| POST | `/auth/login` | G | 200 | LoginIn | LoginResult | users,user_roles,refresh_tokens,admin_mfa_credentials | generic invalid credentials; admin MFA before issuing tokens |
| POST | `/auth/logout` | U | 204 | RefreshIn | — | refresh_tokens | revoke matching own family; client wipes cache |
| POST | `/auth/mfa/confirm` | U | 204 | MFAIn | — | admin_mfa_credentials,users | verify pending enrollment; recovery by controlled admin process |
| POST | `/auth/mfa/setup` | U | 200 | — | MFASetup | admin_mfa_credentials | eligible invited admin only; reauth; provisional enrollment; never log secret |
| POST | `/auth/mfa/verify` | G | 200 | MFAIn | TokenPair | admin_mfa_credentials,refresh_tokens | short-lived single-use login challenge; TOTP replay prevention |
| POST | `/auth/password/change` | U | 204 | PasswordChangeIn | — | users,refresh_tokens | verify current password; revoke sessions |
| POST | `/auth/password/forgot` | G | 202 | EmailIn | Ack | password_reset_tokens,jobs,outbox_events | generic response; verified email only; no reset token returned |
| POST | `/auth/password/reset` | G | 204 | PasswordResetIn | — | password_reset_tokens,users,refresh_tokens | 15 minute single-use token; revoke sessions |
| POST | `/auth/reauth` | U | 200 | ReauthIn | ReauthGrant | users | short-lived single-use action-bound grant; admin MFA if required |
| POST | `/auth/refresh` | G | 200 | RefreshIn | TokenPair | refresh_tokens,users | token rotation; reuse revokes family; no public access token required |
| POST | `/auth/register` | G | 201 | RegisterIn | User | users,user_roles,user_consents,email_verifications | privacy gate; required current policy acceptance; server assigns USER only; transaction |
| GET | `/card-news` | G | 200 | DateQuery | page:CardNews | published_content,card_news,daily_card_slots | KST date, max 3/day; no fake filler |
| POST | `/content/reports` | G | 201 | ReportIn | Report | content_reports | redact note; rate limit; no personal data required |
| GET | `/disasters` | G | 200 | LiveQuery | LiveDisaster | disaster_alerts,api_cache | freshness; no data not equal no alerts |
| GET | `/education/categories` | G | 200 | CategoryQuery | page:Category | education_categories | grade-specific hierarchy |
| GET | `/education/grades` | G | 200 | — | list:GradeItem | education_grades | reference data only |
| GET | `/education/history` | U | 200 | PageQuery | page:History | learning_history | subject only |
| GET | `/education/progress` | U | 200 | PageQuery | page:Progress | learning_progress | subject only; withdrawn content metadata restricted |
| POST | `/education/progress` | U | 200 | ProgressIn | Progress | learning_progress,learning_history,idempotency_keys | own version/revision; server bounded watch credit; untrackable never auto complete |
| GET | `/education/videos` | G | 200 | CatalogQuery | page:Video | published_content,education_videos,content_grade_mappings,content_category_mappings | published and current only |
| POST | `/emergency/analyze` | G | 200 | EmergencyAnalyzeIn | EmergencyResult | public_emergency_protocols,emergency_steps,emergency_questions | never queue; bounded deterministic gate; fallback without DB/model; no permanent raw input |
| GET | `/emergency/offline-bundle` | G | 200 | — | OfflineBundle | offline_bundles,offline_bundle_members | current valid signed bundle only; otherwise 404 or 503 |
| GET | `/emergency/offline-version` | G | 200 | — | OfflineVersion | offline_bundles,offline_bundle_members | signed manifest; no unpublished members |
| POST | `/emergency/respond` | G | 200 | EmergencyRespondIn | EmergencyResult | public_emergency_protocols,emergency_branches,emergency_question_options | opaque short TTL session + revision; approved transitions only; fallback on expiry/revocation |
| GET | `/emergency/scenarios` | G | 200 | PageQuery | page:EmergencyScenario | public_emergency_protocols | approved unexpired only |
| GET | `/health` | G | 200 | — | Health | — | minimal liveness; no dependency details |
| GET | `/infections` | G | 200 | InfectionQuery | LiveInfection | infection_news,api_cache | official priority; news not diagnosis |
| GET | `/locations/aed` | G | 200 | RegionFacilityQuery | LiveAED | aed_locations,regions | coarse region only; distance null without coordinates |
| POST | `/locations/aed/search` | G | 200 | LocationSearch | LiveAED | aed_locations,regions,api_cache | coordinates only in body; no raw location persisted/logged; straight-line distance |
| GET | `/locations/shelters` | G | 200 | RegionShelterQuery | LiveShelter | shelter_locations,regions | coarse region only; distance null without coordinates |
| POST | `/locations/shelters/search` | G | 200 | ShelterSearch | LiveShelter | shelter_locations,regions,api_cache | filter disaster type; no raw location persisted |
| GET | `/policies` | G | 200 | — | list:Policy | policy_versions | effective policies only |
| GET | `/quizzes` | G | 200 | CatalogQuery | page:QuizSummary | published_content,quizzes | published only |
| GET | `/quizzes/history` | U | 200 | PageQuery | page:QuizResult | quiz_results,quiz_answers | owner; omit withdrawn text/answer keys |
| POST | `/quizzes/start` | U | 201 | QuizStartIn | QuizAttempt | quiz_results,quizzes | published version; pin attempt |
| POST | `/quizzes/submit` | U | 200 | QuizSubmitIn | QuizResult | quiz_results,quiz_answers,quiz_questions,quiz_choices | owner; revision; all question IDs from pinned version; server scores atomically; revoked denied |
| GET | `/quizzes/wrong-answers` | U | 200 | PageQuery | page:GradedAnswer | quiz_results,quiz_answers | owner; submitted only; revoked text omitted |
| GET | `/ready` | I | 200 | — | Health | — | internal ingress only; essential DB readiness; optional AI degradation does not block emergency UI |
| GET | `/regions` | G | 200 | RegionQuery | page:Region | regions | manual lookup |
| POST | `/regions/resolve` | G | 200 | Coordinates | Region | regions | transient reverse geocode, no raw coords logged |
| GET | `/simulations` | G | 200 | CatalogQuery | page:SimulationSummary | published_content,simulation_scenarios | approved public catalog |
| POST | `/simulations/answer` | U | 200 | SimulationAnswerIn | SimulationSession | simulation_sessions,simulation_answers,simulation_choices | owner/current step/revision; free text maps to reviewed choice or ask again; no raw message stored |
| POST | `/simulations/complete` | U | 200 | SimulationCompleteIn | SimulationResult | simulation_sessions,simulation_results | terminal only; server score; once |
| GET | `/simulations/history` | U | 200 | PageQuery | page:SimulationResult | simulation_sessions,simulation_results | owner; score only for revoked |
| POST | `/simulations/start` | U | 201 | SimulationStartIn | SimulationSession | simulation_sessions,simulation_steps | pin approved version and entry step |
| POST | `/users/deletion-status` | G | 200 | DeleteStatusIn | DeletionStatus | deletion_requests | opaque receipt token only; expiry and rate limit |
| DELETE | `/users/me` | U | 202 | DeleteIn | DeletionReceipt | users,deletion_requests,refresh_tokens,jobs,outbox_events | reauth; disable account immediately; revoke sessions; receipt for status only |
| GET | `/users/me` | U | 200 | — | User | users,user_roles | subject only |
| PATCH | `/users/me` | U | 200 | UserPatch | User | users,email_verifications | verified change grant, normalized uniqueness; no roles accepted |
| POST | `/users/me/consents` | U | 204 | ConsentInput | — | user_consents,policy_versions | append event; withdrawal disables affected processing and triggers deletion |
| POST | `/users/me/export` | U | 202 | DeleteIn | ExportStatus | jobs,outbox_events,users | reauth; own data only; encrypted short-lived artifact |
| POST | `/users/me/export/download` | U | 200 | ExportDownloadIn | ExportData | jobs | owner; single-use token; redacted bounded export |
| DELETE | `/users/me/notifications` | U | 204 | NotificationIn | — | notification_tokens | revoke own device token |
| POST | `/users/me/notifications` | U | 204 | NotificationIn | — | notification_tokens | optional FCM; encryption and explicit opt-in |
| GET | `/users/me/settings` | U | 200 | — | Settings | user_settings | subject only |
| PATCH | `/users/me/settings` | U | 200 | SettingsPatch | Settings | user_settings | history and notifications gated by approved policy; absent fields unchanged |
| DELETE | `/admin/card-news/{id}` | A | 204 | — | — | contents,content_versions,content_version_sources,card_news,content_publications,audit_logs | logical archive and revoke; preserve required history; audit |
| GET | `/admin/card-news/{id}` | ER | 200 | — | CardDraftDetail | contents,content_versions,content_version_sources,card_news | logical id; latest draft including full review material; read DTO includes version metadata; RAG upload token excluded |
| PATCH | `/admin/card-news/{id}` | E | 201 | CardDraft | DraftRef | contents,content_versions,content_version_sources,card_news | full replacement into new version; expected_version_id required; no mutate sealed version |
| PATCH | `/admin/content/reports/{id}` | R | 200 | ReportResolveIn | Report | content_reports | review and resolve/dismiss; audit |
| POST | `/admin/content/versions/{id}/seal` | E | 200 | — | DraftRef | content_versions,content_version_sources | version id; canonical hash; all children immutable after sealing |
| DELETE | `/admin/emergency/bundles/{id}` | RA | 204 | — | — | offline_bundles | revoke bundle and publish revocation list; offline limitation |
| DELETE | `/admin/emergency/protocols/{id}` | A | 204 | — | — | contents,content_versions,content_version_sources,emergency_protocol_versions,emergency_steps,emergency_questions,emergency_question_options,emergency_branches,emergency_prohibitions,content_publications,audit_logs | logical archive and revoke; preserve required history; audit |
| GET | `/admin/emergency/protocols/{id}` | ER | 200 | — | EmergencyDraftDetail | contents,content_versions,content_version_sources,emergency_protocol_versions,emergency_steps,emergency_questions,emergency_question_options,emergency_branches,emergency_prohibitions | logical id; latest draft including full review material; read DTO includes version metadata; RAG upload token excluded |
| PATCH | `/admin/emergency/protocols/{id}` | E | 201 | EmergencyDraft | DraftRef | contents,content_versions,content_version_sources,emergency_protocol_versions,emergency_steps,emergency_questions,emergency_question_options,emergency_branches,emergency_prohibitions | full replacement into new version; expected_version_id required; no mutate sealed version |
| GET | `/admin/jobs/{id}` | ER | 200 | — | Job | jobs | authorized job kind and scope; no payload |
| DELETE | `/admin/quizzes/{id}` | A | 204 | — | — | contents,content_versions,content_version_sources,quizzes,quiz_questions,quiz_choices,content_publications,audit_logs | logical archive and revoke; preserve required history; audit |
| GET | `/admin/quizzes/{id}` | ER | 200 | — | QuizDraftDetail | contents,content_versions,content_version_sources,quizzes,quiz_questions,quiz_choices | logical id; latest draft including full review material; read DTO includes version metadata; RAG upload token excluded |
| PATCH | `/admin/quizzes/{id}` | E | 201 | QuizDraft | DraftRef | contents,content_versions,content_version_sources,quizzes,quiz_questions,quiz_choices | full replacement into new version; expected_version_id required; no mutate sealed version |
| DELETE | `/admin/rag/documents/{id}` | A | 204 | — | — | contents,content_versions,content_version_sources,rag_documents,content_publications,audit_logs | logical archive and revoke; preserve required history; audit |
| GET | `/admin/rag/documents/{id}` | ER | 200 | — | RagDraftDetail | contents,content_versions,content_version_sources,rag_documents | logical id; latest draft including full review material; read DTO includes version metadata; RAG upload token excluded |
| PATCH | `/admin/rag/documents/{id}` | E | 201 | RagDraft | DraftRef | contents,content_versions,content_version_sources,rag_documents | full replacement into new version; expected_version_id required; no mutate sealed version |
| POST | `/admin/rag/indexes/{id}/activate` | A | 200 | — | IndexInfo | rag_index_versions,rag_index_members | approved release only; atomic active swap; no revoked members |
| POST | `/admin/rag/indexes/{id}/approve` | R | 200 | IndexReviewIn | IndexInfo | rag_index_versions,rag_evaluation_runs | evaluation verified; immutable release |
| GET | `/admin/rag/jobs/{id}` | ER | 200 | — | Job | jobs | RAG kind only; scoped admin |
| DELETE | `/admin/simulations/{id}` | A | 204 | — | — | contents,content_versions,content_version_sources,simulation_scenarios,simulation_steps,simulation_choices,content_publications,audit_logs | logical archive and revoke; preserve required history; audit |
| GET | `/admin/simulations/{id}` | ER | 200 | — | SimulationDraftDetail | contents,content_versions,content_version_sources,simulation_scenarios,simulation_steps,simulation_choices | logical id; latest draft including full review material; read DTO includes version metadata; RAG upload token excluded |
| PATCH | `/admin/simulations/{id}` | E | 201 | SimulationDraft | DraftRef | contents,content_versions,content_version_sources,simulation_scenarios,simulation_steps,simulation_choices | full replacement into new version; expected_version_id required; no mutate sealed version |
| PATCH | `/admin/users/{id}` | A | 200 | AdminUserPatch | User | users,refresh_tokens,audit_logs | disable/activate only; cannot modify peer/higher admins; audit |
| PUT | `/admin/users/{id}/roles` | S | 200 | RolesIn | User | user_roles,users,refresh_tokens,audit_logs | MFA+reauth; no self elevation or last superadmin removal |
| DELETE | `/admin/videos/{id}` | A | 204 | — | — | contents,content_versions,content_version_sources,education_videos,content_publications,audit_logs | logical archive and revoke; preserve required history; audit |
| GET | `/admin/videos/{id}` | ER | 200 | — | VideoDraftDetail | contents,content_versions,content_version_sources,education_videos | logical id; latest draft including full review material; read DTO includes version metadata; RAG upload token excluded |
| PATCH | `/admin/videos/{id}` | E | 201 | VideoDraft | DraftRef | contents,content_versions,content_version_sources,education_videos | full replacement into new version; expected_version_id required; no mutate sealed version |
| DELETE | `/ai/conversations/{id}` | U | 204 | — | — | ai_conversations,ai_messages,ai_checkpoints,jobs | owner; cancel pending jobs; erase history |
| GET | `/ai/conversations/{id}` | U | 200 | PageQuery | ConversationDetail | ai_conversations,ai_messages,ai_citations | owner; suppress revoked sources and content |
| DELETE | `/ai/jobs/{id}` | U | 204 | — | — | jobs | owner; cancel queued/running; discard late result |
| GET | `/ai/jobs/{id}` | U | 200 | — | AIJob | jobs | owner; recheck citation publication before delivery |
| GET | `/card-news/{id}` | G | 200 | — | CardNews | published_content,card_news | logical id; approved current only |
| GET | `/education/videos/{id}` | G | 200 | — | Video | published_content,education_videos | id=logical content_id; resolve active version |
| GET | `/emergency/scenarios/{id}` | G | 200 | — | EmergencyScenarioDetail | public_emergency_protocols | logical id; current approved version |
| GET | `/quizzes/{id}` | G | 200 | — | Quiz | published_content,quiz_questions,quiz_choices | logical id; omit correct flags and explanations |
| GET | `/simulations/sessions/{id}` | U | 200 | — | SimulationSession | simulation_sessions,simulation_steps | owner; no revoked procedure |
| GET | `/simulations/{id}` | G | 200 | — | SimulationSummary | published_content,simulation_scenarios | logical id; no future answers |
| GET | `/users/me/export/{id}` | U | 200 | — | ExportStatus | jobs | owner; short-lived download token only on success |
