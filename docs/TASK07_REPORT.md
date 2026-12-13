# TASK-07 인증 및 권한 구현 보고서
기준: SkyLibrary_New_TASK06.zip. 기존 TASK-01~06 산출물·119개 기능 ID, 135개 REST 계약과 12개 도구 계약, 79개 업무 테이블/ORM 유지. 인증 보조 테이블 4개와 Alembic 0003 추가. 신규 인증 라우트 28개(기존 3개 포함 실제 등록 31개). 공개용 서비스 아님.

## 구현
- 등록: 허용 테스트 이메일·지정 테스트 정책 ID, 이메일 검증 grant 1회 소비, USER만 부여, 유일성 인덱스, Argon2id 해시. 아이디 중복 조회, 이메일은 계정 열거 방지 generic Ack.
- 이메일: 6자리 OTP, 5분, 최대 5회, 목적과 계정/버전에 결합된 HMAC grant, 실제 SMTP TLS 발송 코드. 비밀번호 찾기 15분 single use, 비밀번호 변경·재설정 시 전 세션 회수.
- 인증: Access JWT 15분, opaque refresh 회전 및 재사용 감지, 절대 14일, DB 세션 재검증, 로그인/로그아웃. 암호화 MFA seed, TOTP replay counter, 운영자 bootstrap, 관리자 초대 및 권한 변경, MFA 전 관리자 권한 없음. 사용자별 접근, 설정 및 계정 삭제 요청/receipt 조회.
- 개인정보: 실제 서비스 플래그 계속 비활성, 개발용 opt-in 및 allowlist. 동의 철회·탈퇴 계정 즉시 차단, 테스트 삭제 처리 CLI와 만료 정리 CLI. 학생 데이터 입력 금지. 나이인증/보호자 화면 추가 없음.
- 보안: 요청 제한, 64KiB auth body, DB row locks 및 별도 rate-limit transaction, 공통 오류, 중요 변경 재인증, 관리자 감사 로그 기본 구현. 로그에서 비밀/SMTP 코드 출력 금지.

## 검증과 한계
실제 `pytest backend/tests -q` 24/24: 기존 15개 + 신규 9개(암호 primitives, 기본 gate, 회원가입/refresh/replay/logout, OTP 5회 제한, 재설정/설정/삭제, MFA 등록/재사용, HTTP roundtrip, 초대 단회성, rate-limit commit). 신규 DB 흐름은 SQLite 기반 제한된 테스트(시간대 변환 및 advisory lock double, SMTP mail double)로 실제 서비스 코드를 검증; PostgreSQL 잠금/동시성 및 SMTP 실전 검증 아님. 기존 API 계약 18/18, 28개 runtime route와 설계 method/path/status 일치, 4개 보조 테이블 및 인덱스 DDL 컴파일, 오프라인 migration SQL 생성, Python AST/YAML 파싱 통과. Docker/PG/psycopg/pgvector/실제 SMTP/Windows/원격 CI 미검증. 실제 운영 환경과 보안 검증 미완료. PostgreSQL 검증 스크립트와 CI 단계 추가.

TASK-04 설계 대비 남은 항목: SMTP 직접 동기 발송으로 비동기 outbox 및 타이밍 계정 열거 방지 추가 필요; 이메일 확인 Ack는 의도적으로 가입 여부 숨김. 탈퇴 요청의 완전한 멱등성 기록과 receipt 분실 복구·동의 철회 상태조회, 삭제 자동화/운영 데이터·백업·외부 시스템 처리, 관리자 복구·인계, 개인정보 내보내기 3개 API, 전체 보안 감사 미구현. 현재 시험에서 실제 운영 데이터 처리 승인·계정 공개가 완료되었다고 판단하지 않음. 보수적으로 SUPER_ADMIN 생성은 최초 로컬 bootstrap으로 제한, 공개 권한 변경/초대는 SUPER_ADMIN 부여 금지.

## 상태 집계
119개: MISSING 86, PARTIAL 29, IMPLEMENTED 4. 전체 기능 검증 NOT_TESTED 119, 공개 0. 이번에 AUTH-04/05/07 코드 구현 완료로 표시(실제 PG 검증 미완료). AUTH-01/02/03/06/08/09, SEC-01/03, ADM-04/06 부분 구현. SEC-04/DB-05는 부분 상태 유지. 상태표는 설계에서 정한 완료 조건의 전체 범위를 기준으로 보수적으로 작성함.

[개발 실행 안내](development/TASK07_AUTH.md) · [인증 DB 확장](development/AUTH_SCHEMA_TASK07.md) · [실행 라우트](development/TASK07_RUNTIME_ROUTES.csv) · [검증 기록](development/VALIDATION_TASK07.json)

다음: TASK-08 교육·퀴즈·모의훈련 백엔드. 공개 콘텐츠 검수 gate, 개인 기록의 정책 gate 유지. 실제 PG 0003 적용과 auth probe는 다음 단계 전 별도 개발 환경에서 수행 권장.
