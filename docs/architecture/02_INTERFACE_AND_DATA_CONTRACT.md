# 기술별 인터페이스 및 데이터 계약 (TASK-04 선행 기준)

## 1. 공통 규약
`/api/v1` 버전 prefix. UTF-8 JSON, UUID 기반 서버 식별자, UTC ISO-8601 시간 저장/전송, KST 표시 및 일일 배치. 공개 데이터는 출처/버전/발행일/수집일/유효성 상태. cursor 기반 목록(초기 20, 최대 100 제안). 인증은 Authorization Bearer; 갱신 토큰은 별도 요청. 모든 변경은 서버에서 권한·객체 소유권을 검사. 재전송 가능 쓰기(진도, 퀴즈, 훈련, AI 요청)는 Idempotency-Key 및 본문 해시, 동일 키/상이한 본문 409. 정확한 보존기간은 TASK-03/04. 모든 샘플은 계약 예시이며 실제 응답 아님.

```json
{"success":true,"data":{},"meta":{"request_id":"uuid","updated_at":"2026-12-12T08:00:00Z"}}
```
```json
{"success":false,"error":{"code":"UPSTREAM_UNAVAILABLE","message":"현재 정보를 확인할 수 없습니다.","retryable":true},"meta":{"request_id":"uuid"}}
```
200 조회/갱신, 201 생성, 202 작업 등록, 204 본문 없는 삭제 성공(사용 여부 TASK-04), 400 잘못된 요청, 401 인증, 403 권한, 404 미존재/다른 사용자 객체, 409 충돌, 422 스키마 오류, 429 제한(Retry-After), 503 일시 장애. 민감 내부 메시지/trace 노출 금지.

## 2. 서비스 API 경계
| 그룹 | API 계약 후보(상세 TASK-04) | 접근 | 처리 |
|---|---|---|---|
| 인증 | /auth/register, /auth/login, /auth/refresh, /auth/logout, /auth/check-id, /auth/check-email, /auth/email/send, /auth/email/verify, /auth/password/forgot, /auth/password/reset, /auth/password/change | 인증 전/후 구분 | 동기, 메일은 큐 |
| 사용자 | /users/me, /users/me/settings | 본인 | 조회/수정/삭제, 정책 적용 |
| 교육 | /education/grades, /education/categories, /education/videos, /education/videos/{id}, /education/progress, /education/history | 공개 읽기, 서버 기록 인증 | 동기 |
| 퀴즈 | /quizzes, /quizzes/{id}, /quizzes/submit, /quizzes/history, /quizzes/wrong-answers | 승인된 읽기, 기록 인증 | 서버 채점 |
| 훈련 | /simulations, /simulations/{id}, /simulations/start, /simulations/answer, /simulations/complete, /simulations/sessions/{id}, /simulations/history | 공개 시나리오, 인증 저장 | 상태/버전 확인 |
| AI | /ai/chat, /ai/jobs/{id}, /ai/conversations, /ai/conversations/{id} | 기본 인증(법적 정책 확정), 게스트 익명 임시 모드 별도 승인 | 비긴급 작업 202 + polling, 취소 지원 |
| 긴급 | /emergency/analyze, /emergency/respond, /emergency/scenarios, /emergency/scenarios/{id}, /emergency/offline-version, /emergency/offline-bundle | 비로그인 | 기본 안내 동기, AI 보조 선택적 |
| 공공 | /locations/aed, /locations/shelters, /disasters, /air-quality, /infections, /card-news, /card-news/{id} | 비로그인 읽기 | 동기 캐시/제한된 upstream |
| 관리자 | /admin/users, /admin/videos, /admin/quizzes, /admin/simulations, /admin/rag/documents, /admin/rag/reindex, /admin/rag/jobs/{id}, /admin/content/review, /admin/card-news, /admin/audit-logs, /admin/integrations/status, /admin/system/status | 역할 및 기능별 scope | CRUD/검수/큐 |
| 앱 | /app/version, /app/config, /content/reports | 공개 설정, 신고 제한 | 동기 |
| 상태 | /health, /ready | 내부 상세, 외부 최소 응답 | 생존/준비 구분 |

정밀 위치를 포함하는 AED/대피 조회는 URL·접근 로그 노출을 피하기 위해 POST search 요청으로 설계하는 것을 권장하며 원본 GET 경로와의 최종 계약은 TASK-04에서 확정한다. 일반 지역 조회는 GET 가능. raw 좌표 쿼리 로깅 금지. 콘텐츠 검수는 version_id, review_id 및 예상 버전으로 충돌 확인. ADMIN 권한만으로 검수 생략 불가.

## 3. 내부 메시지 및 객체
| 계약 | 필수 정보 | 검증 |
|---|---|---|
| JobEnvelope | job_id, kind, request_id, actor_ref, scoped_resource_id, idempotency_key, deadline, schema_version | payload 최소, 권한 재검사, 작업 큐 private |
| JobResult | job_id, status, result_ref, error_code, finished_at | queued/running/succeeded/failed/cancelled/expired; 소유자만 조회 |
| ContentRef | content_id, version_id, source_id, source_url, page/section, publication_state | 서버 발급 ID, 승인 버전 검사 |
| LiveData | source_id, observed_at, fetched_at, expires_at, availability, items | fresh/stale/unavailable; unknown 값은 null |
| EmergencyResult | protocol_version, scenario_id, step_id, approved_text, action_ids, question_id, choices, mode | 공개 허용 지침만 렌더, 임의 text/action 금지 |
| OfflineManifest | bundle_id, schema_version, issued_at, expires_at, min_app_version, content_hash, signing_key_id, signature | 서명·해시·버전·만료 검사, 원자적 교체 |

## 4. DB 상세 설계 인계
TASK-03는 사용자/권한/동의/토큰, 학년 및 분류 트리, 영상 다대다 매핑, 진도/퀴즈/훈련 시도, 문서 및 청크/임베딩 버전, 검수·발행·회수, 긴급 프로토콜 및 단계/질문/선택/분기, 공공 캐시, 카드뉴스, 작업/outbox/감사, 앱 버전을 포함한다. 콘텐츠 ID와 버전 ID 분리; 세션/퀴즈 결과에 사용 버전 고정; 승인 레코드는 불변. 사용자의 서버 학습 데이터와 운영 자료 분리, FK 삭제 정책 지정, 고유성/동시성 검사. 벡터는 dense BGE-M3 1024 차원 예상, 실제 모델 응답 차원 검증 후 migration 확정. PostGIS는 부하 평가 결과 필요할 때만 도입. SQLAlchemy 모델과 Alembic migration이 스키마 기준.

## 5. Android 데이터 동기화
Room은 승인 번들/학습 임시기록/동기화 outbox를 보관. 일반 오프라인 로그와 계정 기록을 분리하고 로그인 이후 사용자의 명시적 동의 없이 게스트 기록을 서버에 합치지 않는다. 계정 전환·탈퇴 시 계정별 캐시와 토큰 제거. WorkManager는 네트워크 연결 조건 및 backoff 사용; 위치/긴급 대화의 자동 재전송 금지. 진도는 시청 위치와 누적 확인된 재생 시간을 구분, 완료율 기준 TASK-04에서 확정. 서버 기록은 user+content version 기준 멱등 upsert, 퀴즈/훈련은 시도 ID와 단계 revision 사용. 마지막 서버 승인 revision으로 충돌 검출.
