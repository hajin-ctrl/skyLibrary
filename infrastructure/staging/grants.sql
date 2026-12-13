-- After migration. Staging only; table-granular worker ACL, not RLS.
BEGIN;
REVOKE ALL ON SCHEMA skylibrary FROM PUBLIC;
REVOKE ALL ON ALL TABLES IN SCHEMA skylibrary FROM PUBLIC,sky_api,sky_ai,sky_content,sky_live,sky_scheduler;
GRANT USAGE ON SCHEMA skylibrary TO sky_api,sky_ai,sky_content,sky_live,sky_scheduler;
GRANT SELECT ON ALL TABLES IN SCHEMA skylibrary TO sky_api;
GRANT SELECT ON public.alembic_version TO sky_api;
-- API is existing monolith; narrow service-specific grants are for workers.
-- Exclude immutable reference rows, release rows and append-only audit log mutation.
SELECT format('GRANT INSERT,UPDATE,DELETE ON skylibrary.%I TO sky_api',tablename) FROM pg_tables WHERE schemaname='skylibrary' AND tablename NOT IN ('roles','education_grades','audit_logs','app_versions') \gexec
GRANT INSERT ON skylibrary.audit_logs,skylibrary.app_versions TO sky_api;
GRANT INSERT ON skylibrary.audit_logs TO sky_api;
-- AI worker only reads approved catalog and checks user session row; UPDATE(id) allows row lock.
GRANT SELECT ON skylibrary.users,skylibrary.user_roles,skylibrary.auth_sessions,skylibrary.user_consents,skylibrary.policy_versions,skylibrary.education_grades,skylibrary.education_categories,skylibrary.content_sources,skylibrary.contents,skylibrary.content_versions,skylibrary.content_version_sources,skylibrary.content_grade_mappings,skylibrary.content_category_mappings,skylibrary.content_publications,skylibrary.content_reviews,skylibrary.admin_source_evidence,skylibrary.education_videos,skylibrary.video_validation_logs,skylibrary.quizzes,skylibrary.quiz_questions,skylibrary.quiz_choices,skylibrary.simulation_scenarios,skylibrary.simulation_steps,skylibrary.simulation_choices,skylibrary.emergency_protocol_versions,skylibrary.emergency_steps,skylibrary.emergency_questions,skylibrary.emergency_question_options,skylibrary.emergency_branches,skylibrary.emergency_prohibitions,skylibrary.rag_documents,skylibrary.rag_chunks,skylibrary.embedding_models,skylibrary.rag_embeddings,skylibrary.rag_index_versions,skylibrary.rag_index_members,skylibrary.rag_evaluation_runs,skylibrary.card_news,skylibrary.daily_card_slots,skylibrary.api_cache,skylibrary.integration_status,skylibrary.published_content,skylibrary.public_rag_candidates,skylibrary.public_emergency_protocols TO sky_ai;
GRANT UPDATE(id) ON skylibrary.users TO sky_ai;
GRANT SELECT ON skylibrary.users,skylibrary.user_roles,skylibrary.auth_sessions,skylibrary.roles,skylibrary.education_grades,skylibrary.education_categories,skylibrary.content_sources,skylibrary.admin_source_evidence,skylibrary.education_videos,skylibrary.video_validation_logs,skylibrary.content_publications,skylibrary.content_reviews,skylibrary.rag_documents,skylibrary.rag_chunks,skylibrary.rag_embeddings,skylibrary.embedding_models,skylibrary.rag_evaluation_runs,skylibrary.published_content TO sky_content;
GRANT UPDATE(id) ON skylibrary.users TO sky_content;
GRANT SELECT,INSERT,UPDATE,DELETE ON skylibrary.jobs,skylibrary.outbox_events,skylibrary.admin_job_requests,skylibrary.contents,skylibrary.content_versions,skylibrary.content_version_sources,skylibrary.content_grade_mappings,skylibrary.content_category_mappings,skylibrary.card_news,skylibrary.daily_card_slots,skylibrary.quizzes,skylibrary.quiz_questions,skylibrary.quiz_choices,skylibrary.rag_index_versions,skylibrary.rag_index_members TO sky_content;
GRANT INSERT ON skylibrary.audit_logs TO sky_content;
GRANT SELECT,INSERT,UPDATE,DELETE ON skylibrary.api_cache,skylibrary.integration_status TO sky_live;
GRANT SELECT ON skylibrary.users,skylibrary.user_roles,skylibrary.outbox_events TO sky_scheduler;
GRANT UPDATE(id) ON skylibrary.users TO sky_scheduler;
GRANT SELECT (id,model_name,model_digest,dimension) ON skylibrary.embedding_models TO sky_scheduler;
GRANT INSERT ON skylibrary.jobs,skylibrary.outbox_events,skylibrary.admin_job_requests,skylibrary.audit_logs TO sky_scheduler;
COMMIT;
