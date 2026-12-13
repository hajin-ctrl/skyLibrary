# 데이터 보관 및 삭제 정책 (제안, 공개 전 법적 검토 필요)
TASK-02 보관 기준을 구체화한 설계값이며 법적 의무로 확정된 수치가 아니다. 학년 선택은 나이 확인이 아니다. 미성년자 개인정보 적법 처리 및 필요한 동의 절차 확인 전 회원가입/서버 개인기록/저장형 AI 공개 금지. 비회원도 개인정보 처리 여부 확인. 개인정보 없이 로컬 기능을 우선 제공.

| 데이터 | 초기 보관 제안 | 삭제/접근 기준 |
|---|---|---|
| users, user_settings, user_roles, consent | 계정 유지 기간 | 탈퇴 시 cascade/철회 처리, 별도 적법 보존 필요 여부 검토 |
| email_verifications | 인증 5분, 만료/소비 후 24시간 내 제거 | 코드 HMAC, raw 코드 금지. 이메일 주소는 최소 보존 |
| password_reset_tokens | 15분, 만료 후 24시간 내 삭제 | hash만, 일회성 |
| refresh_tokens | 최대 14일, family 만료 후 24시간 내 삭제 | 재사용 탐지 기간 동안 유지, hash만 |
| admin_invites | 초기 24시간 만료, 종료 후 7일 내 제거 | hash, 일회성, 감사 분리 |
| admin_mfa_credentials | 계정/관리자 권한 유지 기간 | 권한 상실 또는 탈퇴 시 폐기, 암호화 비밀 |
| learning_progress/history, quiz_results/answers, simulation sessions/results | 계정 유지, 학습 이력 사용자 삭제 지원 | 소유자 삭제, cascade; 로컬 캐시도 삭제 |
| ai_conversations/messages/checkpoints/citations | 기본 저장 꺼짐; 허용·동의한 경우 최대 30일 초기값 | expires_at 기준 삭제, 삭제 시 하위 cascade; 민감정보 마스킹 |
| ai_tool_logs | 30일 | 메타데이터만, 원문/좌표 금지 |
| 긴급 대화·정밀 위치 | 영구 저장 0, 처리 중 메모리; 긴급 임시 상태 최대 15분 제안 | Redis persistence/backup 제외, 원문·정밀 좌표 저장/재전송 금지 |
| public sources, content_versions, reviews, publications, protocol, RAG | 현행 및 참조된 버전 유지; 미참조 폐기본 1년 후보 | 법적 이용조건 및 검수 이력, 사용자 기록 참조 있으면 즉시 삭제 대신 회수. 개인정보 혼입 시 별도 제거 처리 |
| 공공 시설 | 현행 데이터 + 마지막 정상본(초기 7일 장애 캐시 한도) | 만료/확인 불가 표시, 이용 가능 단정 금지 |
| 재난문자·대기 측정·경보 | 90일 후보 | 관측/수집/만료 구분, 정책 및 제공자 조건 검토 |
| 감염병 뉴스·카드뉴스 | 1년 후보 | 출처·저작권·회수 정책 우선 |
| api_cache | 제공자별 TTL, 만료 후 최대 7일 후보 | freshness 표시; 사용자 좌표/개인화 payload 금지 |
| jobs/outbox/idempotency/scheduled_jobs | 완료 작업 7일, 멱등 키 24시간, 스케줄 이력 30일 | 진행 중/미발행 보존 후 제한 재시도, 본문/비밀 금지 |
| system_events | 30일 | 요청 ID/코드만, 원문 금지 |
| audit_logs | 180일 후보 | 관리자 변경 이력, 최소 데이터, 별도 접근 통제 |
| content_reports | 처리 완료 후 90일 후보 | 신고 문구 최소화·마스킹, 계정 삭제 시 식별 제거 |
| notification_tokens/history | 사용 중 + 폐기 후 7일; 발송 이력 30일 | 선택 기능, 토큰 암호화 |
| app_versions/offline_bundles | 배포 이력 및 유효 버전 유지 | 서명키 없음, 회수/만료 이력 관리 |
| 백업 | 매일 암호화 백업, 30일 순환 | 복구 RPO 24h/RTO 4h 목표, 접근 제한, 복구 시 삭제 재적용 |
| deletion_requests | 백업 최대 보관보다 길게 초기 45일 후보 | subject_digest HMAC 및 최소 처리 증빙, 별도 삭제 원장/키 통제, 법적 검토 |

## 탈퇴 처리 순서
1. 재인증 및 요청 ID 발급 → 상태 deleting, auth_version 변경, refresh/MFA/알림 회수. 기록 조회 차단. 작업 큐 사용자 참조 취소/폐기, 동시 저장 차단.
2. DB 트랜잭션에서 계정 관련 CASCADE 삭제; 콘텐츠 작성/검수/감사 행의 actor FK는 SET NULL, 검수 권한 이력은 적법한 최소 증빙(별도 정책 확정) 보존. content_reports의 자유 문구 및 운영 로그의 간접 식별자 별도 제거/마스킹. 가입 이메일 인증 기록은 정규화 주소로 제거(계정 FK 없음). 개인 기록 연결 없는 게스트 데이터는 서버에 합치지 않는다. 필요 시 동의 증빙의 적법 별도 보존 여부 확정.
3. Redis/캐시/큐·객체 저장·검색 인덱스·기기 Room/Keystore 캐시를 삭제 또는 무효화, 결과 확인. 외부 서비스 위탁 데이터 삭제 요청(해당 시). 익명 집계만 재식별 위험 검사 후 유지.
4. 삭제 원장에 필요한 최소 HMAC 식별자와 시각만 기록, 백업 복구 시 최신 삭제 원장을 별도 복구한 후 동일 HMAC으로 계정 매칭해 서비스 공개 전에 재삭제. DB 내부 deletion_requests만으로 백업 이후 삭제 원장이 보존되지 않으므로 별도 암호화 원장 및 키 관리 구현 필수. 계정 없는 요청 상태 확인 방식은 TASK-04 확정.
5. 만료 청소는 UTC 기준 배치, 소량 트랜잭션, 재시도/실패 알림, 민감 내용 없는 삭제 수량/오류 코드 기록. 법적 보존 예외는 승인된 별도 저장소 및 최소 기간으로 제한. 원본 데이터/백업 실제 삭제와 검증은 후속 단계.
