# TASK-07 DB 확장 및 인증 구조
TASK-03의 원본 79개 업무 테이블과 576개 컬럼은 변경하지 않았다. 0003_auth_runtime이 4개 보조 테이블을 추가(총 83개). `backend/app/models/auth_runtime.py`는 별도 SQLAlchemy Core metadata로 관리하고 Alembic이 두 metadata를 참조한다. 기존 ORM 매핑 79개 유지.

| 테이블 | PK | 주요 필드 | 보관 |
|---|---|---|---|
| auth_challenges | id UUID | kind, user_id FK, email_challenge_id FK, digest BYTEA UNIQUE, encrypted_payload BYTEA, auth_version, attempts, expires_at, used_at | 5분, 만료 정리 |
| auth_rate_limits | key_digest + bucket | count, expires_at | 2개 bucket 길이, 만료 정리 |
| auth_mfa_counters | credential_id FK | last_counter | MFA credential 유지 기간, cascade |
| auth_sessions | family_id UUID | user_id FK, auth_version, mfa_verified, expires_at | 절대 14일 최대, 폐기 시 즉시 제거 |

PK 및 FK는 마이그레이션과 metadata에 함께 정의. FK cascade, CHECK attempts 0~5, count>0, last_counter>=0. 만료 및 사용자 세션 인덱스 추가. JWT 서명 HS256 allowlist, iss/aud/typ/sub/sid/iat/nbf/exp/jti/ver/mfa 확인. Access 15분, Refresh는 고엔트로피 opaque token이며 DB에는 목적별 HMAC digest만 저장. 가족 단위 절대 14일 만료; 회전 중 사용된 refresh 재사용이 확인되면 가족 전체 폐기하고 access도 DB 세션 조회에서 거절. 변경/탈퇴/권한 부여 시 auth_version 증가와 세션/임시 challenge 폐기. 관리자 MFA는 6자리 TOTP, 30초, ±1 window 및 사용 counter 증가 조건. AES-GCM으로 secret 암호화, UUID AAD 바인딩. 비밀번호 Argon2id t=3, m=65536KiB, p=2. 실제 자원 부하 테스트 필요.

사용자 행 잠금을 먼저 획득한 후 세션/토큰/챌린지 잠금, 전역 SUPER_ADMIN 변경은 advisory lock. 요청 제한 PostgreSQL atomic upsert, 실패 시에도 별도 트랜잭션 커밋. 서버 측 주체 검증을 거쳐야 하며 역할이나 UUID를 헤더/본문에서 받아 권한으로 사용하지 않는다. 관리자 MFA 등록 전 USER 범위만 부여. 실제 PG 행 잠금/경쟁 요청/교착 상태/트랜잭션 검증은 아직 미수행. 기존 DB의 비즈니스 테이블과 미검수 공개 뷰는 수정하지 않았다.

정책: 인증 테스트만 별도 opt-in, 이메일 allowlist 및 테스트 정책 ID 필수; 사용자 지정 권한 및 AI 저장 설정 차단. 법적 검토 전 가입 공개 금지. 실제 운영 접근 권한/DB 역할 분리/RLS, HTTPS, 로그·백업 암호화, 서비스별 보안 감사 및 키 회전은 후속 단계.
