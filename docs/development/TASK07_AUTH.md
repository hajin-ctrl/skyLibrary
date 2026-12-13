# TASK-07 인증 개발환경 및 검증 방법

## 안전한 사용 범위
이 코드는 공개 서비스가 아니다. APP_ENV=development, ENABLE_ACCOUNT_REGISTRATION=false, ENABLE_AUTH_TEST=false 기본값 유지. 운영 모드 및 공개 등록/AI/콘텐츠 플래그는 여전히 시작 단계에서 거부한다. 테스트 인증은 **격리된 DB, 성인 개발자 소유 테스트 이메일 또는 합성 계정**으로만 실행한다. 학생/미성년자의 실제 이름, 이메일, 비밀번호, 위치, 대화를 입력하지 않는다. 나이 인증 및 보호자 화면은 추가하지 않았다. 실제 미성년자 개인정보 처리 및 필요한 법적 동의 조건은 별도 검토 후 공개 여부를 결정한다.

## Windows 개발용 실행
프로젝트 루트에서 Docker Desktop을 실행하고 PowerShell에서 아래를 실행한다. 기존 TASK-06 데이터가 있으면 먼저 별도 백업하고, 전용 신규 테스트 DB를 사용한다. `.env`가 있으면 스크립트는 덮어쓰지 않는다. 기존 `.env`의 빈 SMTP_PORT는 587로 설정한다.

```powershell
python scripts/init_env.py
docker compose up -d --build
# 마이그레이션 상태 확인
docker compose exec -T api python -m alembic -c backend/alembic.ini current
# 테스트 정책 생성(공개 정책이 아닌 합성 정책)
docker compose exec -T api python -m scripts.auth_test_admin --confirm-test-only seed-policy
```

예상 head `0003_auth_runtime`. 기본 상태에서는 인증 API가 차단되고 Nginx는 health 외 요청을 거부한다. 개발 테스트가 필요할 때만 `.env`에 아래 항목을 직접 편집한다. 기존 JWT 키 및 AUTH_CRYPTO_KEY는 각각 독립 난수 32바이트를 64자리 hex로 유지한다. 새 키가 필요하면 로컬 Python에서 `python -c "import secrets; print(secrets.token_hex(32))"`를 각각 실행해 비밀값을 생성한다. 기존 데이터가 있는 DB에서 키를 바꾸면 기존 토큰/해시와 MFA 복호화에 영향을 주므로 키 교체 정책 없이 바꾸지 않는다.

```dotenv
APP_ENV=development
ENABLE_ACCOUNT_REGISTRATION=false
ENABLE_AUTH_TEST=true
AUTH_TEST_EMAIL_ALLOWLIST=성인개발자_소유_테스트메일주소
AUTH_TEST_POLICY_IDS=seed-policy_출력_UUID
AUTH_CRYPTO_KEY=별도_64자리_hex_비밀키
SMTP_HOST=메일서비스호스트
SMTP_PORT=587
SMTP_USERNAME=테스트메일계정
SMTP_PASSWORD=메일서비스앱비밀번호
SMTP_FROM=허용된발신자주소
SMTP_TLS_MODE=starttls
```

실제 비밀번호·키를 GitHub, APK, 채팅 또는 캡처에 올리지 않는다. SMTP implicit TLS가 필요한 경우 제공자 지침에 맞춰 `SMTP_TLS_MODE=ssl`과 포트를 설정한다. 메일 서버가 없으면 실제 메일 발송은 실패한다. 인증번호/재설정 토큰은 콘솔이나 HTTP 응답에 반환하지 않는다.

```powershell
docker compose -f docker-compose.yml -f docker-compose.auth-test.yml up -d --build --force-recreate api
```

테스트 API는 `http://127.0.0.1:8001/api/v1`에서만 접근한다. 이 overlay는 SMTP 아웃바운드와 loopback 포트만 허용한다. 외부 공유/포트포워딩 금지. 기본 Nginx 공개 경로는 변경하지 않았다. 로컬 HTTP는 개발 테스트 전용이며 실제 계정·운영 데이터에는 HTTPS가 필수다. API 문서는 `docs/api/openapi.json` 또는 `openapi.yaml` (TASK-04 전체 설계 계약); 실행 `/docs`는 차단 상태 유지.

## API 시험 순서
1. GET /policies 에서 합성 정책 UUID 확인.
2. POST /auth/check-id, POST /auth/check-email (이메일 존재 여부를 공개하지 않는 Ack).
3. POST /auth/email/send (`purpose=register`) → 받은 메일의 6자리 코드로 /auth/email/verify → verification_grant.
4. POST /auth/register: RegisterIn 형식 + 일회용 grant + 지정 정책 동의.
5. POST /auth/login → Bearer access + opaque refresh. GET /users/me로 확인.
6. POST /auth/refresh: 새 토큰 쌍. 이전 refresh 재사용 시 해당 family 폐기, 새 access도 거부.
7. POST /auth/logout: 해당 family 폐기. 비밀번호 변경·재설정은 모든 세션 폐기.
8. /users/me/settings: 학년 설정만 가능, AI 저장/알림 켜기 차단.
9. /auth/reauth action=delete_account → DELETE /users/me (Idempotency-Key 16~128자, reauth_token) → receipt로 POST /users/deletion-status 확인. 계정 즉시 접근 차단, 상태 pending. 일회용 receipt를 안전하게 보관한다.

### 관리자 초기화 및 MFA
첫 SUPER_ADMIN은 공개 API가 없고, 로컬 운영자가 기존 이메일 검증된 허용 테스트 계정만 승격한다.
```powershell
docker compose -f docker-compose.yml -f docker-compose.auth-test.yml exec -T api python -m scripts.auth_test_admin --confirm-test-only bootstrap TEST_USERNAME
```
승격 후 재로그인 → USER 범위의 등록용 세션 → /auth/reauth action=mfa_setup → X-Reauth-Token으로 /auth/mfa/setup → TOTP 앱에서 생성된 코드를 /auth/mfa/confirm → 다시 로그인 및 새 TOTP 코드로 /auth/mfa/verify. 등록/로그인에서 사용한 같은 30초 TOTP 코드는 재사용할 수 없다. 관리자 중요 작업은 재인증 시 새 TOTP가 필요하다. 관리자 초대는 /auth/reauth action=create_invite, /admin/invites, 대상 계정 /auth/admin-invites/accept; 대상의 세션 폐기 후 재로그인 및 MFA 등록. 초대/일반 역할 변경 API로 SUPER_ADMIN을 생성할 수 없고, 기존 SUPER_ADMIN 변경 및 마지막 SUPER_ADMIN 탈퇴/비활성화는 보수적으로 막는다. 운영자 인계, 복구, 비상 권한 운영 절차는 미구현.

### 삭제 및 만료 정리
테스트에 한해 운영자가 pending 삭제 요청 UUID로 아래 명령을 실행할 수 있다. 합성 콘텐츠가 없는 테스트 DB 및 허용 이메일만 대상으로 한다. FK에 따른 사용자 데이터 삭제와 receipt 완료 상태 갱신을 한 트랜잭션에서 수행한다. 전체 운영 삭제(백업, 외부 시스템, 감사로그 비식별, 법적 보관 예외)는 별도 검수와 작업 큐 구현이 필요하다.
```powershell
docker compose -f docker-compose.yml -f docker-compose.auth-test.yml exec -T api python -m scripts.auth_test_admin --confirm-test-only purge REQUEST_UUID
docker compose -f docker-compose.yml -f docker-compose.auth-test.yml exec -T api python -m scripts.auth_test_admin --confirm-test-only cleanup
```
정리 스케줄 자동화는 아직 없음. SMTP 비동기 outbox는 TASK-04 계약의 후속 과제. TASK-07은 직접 TLS SMTP 발송을 사용한다. 비밀번호 찾기는 generic Ack로 응답하나 실제 이메일 발송의 시간 차이에 따른 계정 열거 위험은 후속 비동기 발송/보안 테스트 필요. 삭제 요청은 일회 재인증 및 상태 변경으로 중복을 막지만 요청 키 영구 기록/같은 receipt 재발급은 미구현. 동의 철회 시 계정 차단 및 삭제 요청은 생성하지만 receipt를 돌려주지 않는 기존 204 계약의 복구·상태 확인 정책은 추가 설계 필요. 개인정보 내보내기 API 3개는 미구현. SMTP/인증서/외부 API 실연동 및 법적 공개 검토는 완료가 아니다.

## 실제 PostgreSQL 통합 검사 (빈 일회용 개발 DB 전용)
`docker compose exec -T api python -m scripts.verify_task06_db` 및 `docker compose exec -T api python -m scripts.verify_task07_db`. TASK-07 검사 스크립트는 합성 계정, 이메일 전송 double을 사용하고 성공 시 해당 테스트 데이터를 정리한다. 실제 SMTP를 호출하지 않는다. 기존 사용자·정책이 있으면 실행을 거부한다. 실제 서비스용 DB에서 실행 금지. 검증 전용 DB가 실패하면 데이터 확인 후 폐기한다. Docker의 실제 실행 및 이 검사 결과는 이번 환경에서 확보되지 않았다.

## 테스트 종료
`.env`의 ENABLE_AUTH_TEST=false로 되돌리고 `docker compose -f docker-compose.yml -f docker-compose.auth-test.yml down` 실행. 필요 시 기본 compose 다시 실행. `down -v`는 모든 DB/모델 볼륨을 삭제하므로 일회용 CI 환경 이외에서는 사용하지 않는다.
