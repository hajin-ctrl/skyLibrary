# 테이블 상세 목록

총 79개 테이블, 576개 컬럼, 111개 FK 관계. 전체 컬럼 정의는 DATA_DICTIONARY.csv 및 schema_draft.sql.

## identity

| 테이블 | 목적 | 컬럼 수 |
|---|---|---:|
| `users` | 계정 및 인증 상태 | 10 |
| `roles` | 역할 코드 | 2 |
| `user_roles` | 사용자 역할 매핑 | 4 |
| `admin_invites` | 일회용 관리자 초대 | 8 |
| `email_verifications` | 메일 인증 챌린지 | 9 |
| `refresh_tokens` | 회전형 갱신 토큰 해시 | 9 |
| `password_reset_tokens` | 재설정 토큰 해시 | 6 |
| `policy_versions` | 약관·개인정보 방침 버전 | 7 |
| `user_consents` | 정책별 동의 및 철회 이벤트 | 7 |
| `admin_mfa_credentials` | 관리자 MFA 공개키/암호화 비밀 참조 | 8 |

## catalog

| 테이블 | 목적 | 컬럼 수 |
|---|---|---:|
| `education_grades` | 학습 수준(법적 연령 아님) | 3 |
| `education_categories` | 학년별 7대 분류 계층 | 8 |
| `user_settings` | 선택 학년·사용자 설정 | 5 |
| `content_sources` | 공식 출처 등록부 | 9 |
| `contents` | 논리 콘텐츠 ID | 5 |
| `content_versions` | 불변 버전 본체와 내용 해시 | 9 |
| `content_version_sources` | 버전-공식 출처 및 페이지 | 5 |
| `content_grade_mappings` | 버전과 학년 매핑 | 2 |
| `content_category_mappings` | 버전과 학년별 분류 매핑 | 3 |
| `content_reviews` | 검수 이벤트(승인·반려) | 7 |
| `content_publications` | 승인본 공개·회수·만료 이력 | 11 |
| `content_reports` | 콘텐츠 오류 신고(정형 코드 우선) | 8 |

## education

| 테이블 | 목적 | 컬럼 수 |
|---|---|---:|
| `education_videos` | 영상 버전 상세 | 7 |
| `video_validation_logs` | 영상 재생·공식 출처 검증 | 6 |
| `learning_progress` | 사용자·영상 버전 진도 | 9 |
| `learning_history` | 학습 이벤트 | 6 |
| `quizzes` | 퀴즈 버전 | 4 |
| `quiz_questions` | 퀴즈 문항 | 8 |
| `quiz_choices` | 문항 선택지 및 서버 전용 정답 | 6 |
| `quiz_results` | 사용자 퀴즈 시도 및 결과 | 9 |
| `quiz_answers` | 시도별 응답(문항/선택지/버전 일치) | 6 |

## rag

| 테이블 | 목적 | 컬럼 수 |
|---|---|---:|
| `rag_documents` | 공식 원문 버전/원본 보관 참조 | 8 |
| `rag_chunks` | 원문 단위 근거 | 9 |
| `embedding_models` | 모델/차원/설정 버전 | 6 |
| `rag_embeddings` | BGE-M3 dense 1024 후보 | 6 |
| `rag_index_versions` | RAG 인덱스 릴리스 | 10 |
| `rag_index_members` | 릴리스-청크-모델 일치 보장 | 4 |
| `rag_evaluation_runs` | 검색 평가 버전/지표 | 7 |

## emergency

| 테이블 | 목적 | 컬럼 수 |
|---|---|---:|
| `emergency_protocol_versions` | 검수된 대응 프로토콜 버전 | 6 |
| `emergency_steps` | 승인 대응 단계 | 8 |
| `emergency_questions` | 상황 확인 승인 질문 | 7 |
| `emergency_question_options` | 허용 응답 코드/문구 | 5 |
| `emergency_branches` | 같은 프로토콜 내 검수 전이 | 7 |
| `emergency_prohibitions` | 금지 행동의 승인 문구 | 5 |
| `offline_bundles` | 서명된 공개 지침 번들 메타데이터 | 12 |
| `offline_bundle_members` | 번들 포함 프로토콜 버전 | 2 |

## simulation

| 테이블 | 목적 | 컬럼 수 |
|---|---|---:|
| `simulation_scenarios` | 모의훈련 버전 | 4 |
| `simulation_steps` | 훈련 단계 | 7 |
| `simulation_choices` | 훈련 선택지·피드백 및 다음 단계 | 8 |
| `simulation_sessions` | 사용자 훈련 세션 및 revision | 8 |
| `simulation_answers` | 버전 고정 훈련 응답 | 8 |
| `simulation_results` | 완료 결과 | 4 |

## ai

| 테이블 | 목적 | 컬럼 수 |
|---|---|---:|
| `ai_conversations` | 동의한 교육 대화만 저장 | 7 |
| `ai_messages` | 마스킹된 교육 메시지 | 7 |
| `ai_citations` | 메시지 출처/청크 고정 | 6 |
| `ai_tool_logs` | 도구 결과 메타데이터만(원문/위치 금지) | 8 |
| `ai_checkpoints` | 교육 대화 상태(긴급 상태는 Redis/메모리) | 6 |

## public_data

| 테이블 | 목적 | 컬럼 수 |
|---|---|---:|
| `regions` | 공식 행정구역 코드 | 4 |
| `aed_locations` | 공개 AED 시설 | 17 |
| `shelter_locations` | 재난 유형별 공개 대피시설 | 16 |
| `disaster_alerts` | 공식 재난문자 | 12 |
| `air_quality_stations` | 공식 측정소 | 12 |
| `air_quality_records` | 측정 농도·등급(경보와 분리) | 10 |
| `air_quality_alerts` | 공식 주의보/경보 이력 | 13 |
| `infection_news` | 감염병 공식 자료·보조 기사 | 14 |
| `api_cache` | 정규화 공개 데이터 캐시(정밀 사용자 좌표 금지) | 5 |
| `card_news` | 카드뉴스 버전 | 6 |
| `daily_card_slots` | 일자별 최대 3개 논리 카드 할당 | 3 |

## operations

| 테이블 | 목적 | 컬럼 수 |
|---|---|---:|
| `idempotency_keys` | 인증 사용자 멱등성 기록(응답 원문 금지) | 9 |
| `jobs` | 장기 작업 식별·상태(민감 payload 금지) | 12 |
| `outbox_events` | 트랜잭션 작업 발행(참조만) | 8 |
| `scheduled_jobs` | 예약 실행 중복 방지 | 6 |
| `integration_status` | 외부 연동 상태 | 6 |
| `system_events` | 운영 메타데이터 이벤트 | 6 |
| `audit_logs` | 관리자 감사(원문·비밀 금지) | 8 |
| `app_versions` | Android 배포 버전 정보 | 9 |
| `notification_tokens` | 선택적 알림용 암호화 토큰 | 7 |
| `notification_history` | 알림 발송 결과(본문 없음) | 5 |
| `deletion_requests` | 삭제 요청 처리 상태(계정 제거 후 최소 참조) | 7 |
