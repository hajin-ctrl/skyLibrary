# TASK-17 통합 점검 및 실행

**개발 전용. 실제 학생 정보·실제 푸시 토큰·공개 콘텐츠·Release APK 활성화 금지.** TASK-16의 비공개 스테이징 설정을 그대로 유지한다. 서버·모델·Android SDK·인증키는 제공되지 않았다. 이 문서는 실제 환경에서 재현할 절차이며 실행 성공을 보증하지 않는다.

## 1. 기존 서버 갱신
1. TASK-16의 별도 스테이징 DB/데이터 백업을 먼저 확인하고 새 소스 디렉터리에서 TASK-16 배포 가이드에 따라 `stage.sh`를 사용한다. 기존 `.env` 및 비밀값은 ZIP에 넣지 않는다. 기존 데이터가 있는 환경에 검증용 합성 데이터를 넣지 않는다.
2. 스테이징 설정의 `STAGE_RELEASE`를 신규 이미지 식별자로 바꾸고 `infrastructure/staging/stage.sh up -d --build --wait --wait-timeout 240`을 실행한다. 마이그레이션과 grants 컨테이너가 실제 성공했는지 확인한다.
3. 신규 head는 `0006_privacy_runtime`이며 기존 `0005_admin_runtime`을 보존한다. 총 88개 테이블. `infrastructure/staging/verify_db.sh`로 DB 계정·뷰·벡터·마이그레이션을 확인한다. 실제 원격 서버에서 아직 실행하지 않았다.
4. 신규 기능 플래그 `ENABLE_PRIVACY_TEST=false`, `ENABLE_RELEASE_TEST=false`를 유지한다. `ENABLE_ACCOUNT_REGISTRATION`, `ENABLE_PUBLIC_CONTENT`, `ENABLE_AI_CHAT`, `ENABLE_CONTENT_SCHEDULE`은 항상 false. production 설정은 시작 단계에서 거부된다.

## 2. 로컬 검증
```bash
python -m pytest -q backend/tests
python -m scripts.validate_api_contract
python -m scripts.task09_content validate
python -m alembic -c backend/alembic.ini heads
python -m scripts.verify_task16_tls
python -m scripts.verify_task16_backup
python -m scripts.verify_task13_jvm
python -m scripts.verify_task15_jvm
python -m scripts.verify_task17_jvm
python -m scripts.check_task15_syntax
```
실제 DB 검사: 별도 빈 개발 Compose 프로젝트에서만 `docker compose exec -T api python -m scripts.verify_task17_pg --disposable` (일반 개발 DB 계정; 스테이징 API 계정에는 reference UPDATE 권한이 없어 row lock 시험은 소유자 권한이 있는 폐기용 개발 DB에서만 수행한다). 기존 verify_task06~10도 순서대로 실행한다. TASK-08 fixture는 0005 이후의 강화된 published_content 뷰 조건에 맞게 독립 작성자·검수자·공개자 및 증빙을 롤백 전용 시험 데이터에 한해 보완했다. 실제 PG 동시 모델·회수 업무 시험은 별도 필요하다. `verify_task17_pg`는 두 연결에서 advisory/row lock 기본 동작만 검사한다.

## 3. 개인정보 시험 API
기본 차단(403). 격리된 합성 계정만 허용: `@example.invalid`, 기존 인증 허용 목록, `ENABLE_AUTH_TEST=true`, `ENABLE_PRIVACY_TEST=true`, `PRIVACY_TEST_POLICY_ID`에 실제로 생성한 개발 전용 정책 UUID를 지정. `policy_versions.policy_type=development_privacy_test` 및 유효한 최신 accepted 동의 필요. 합성 정책도 기존 인증의 허용 정책 목록에 포함해야 한다. SMTP가 없는 경우 기존 테스트 대역은 자동 테스트에만 사용하고 실제 회원가입 성공을 가정하지 않는다.

- `POST /api/v1/users/me/export`에는 `/auth/reauth`의 `export_data` 일회용 grant, 인증 토큰 및 Idempotency-Key 필요. 최대 750 KB, 테이블별 1000행. 허용 필드만 포함한 UTF-8 JSON (zip 아님). 동기 스냅샷을 짧은 수명 job으로 기록한다. AES-GCM 암호화, 토큰은 HMAC 기반, 세션 및 auth_version에 바인딩. 5분 만료. 상태 조회 후 다운로드 API는 1회만 허용하며 저장된 암호문을 제거한다. 서버 응답 손실 시 자동 재다운로드하지 않는다. 다른 계정/세션·만료·소비 토큰 차단. 전체 법정 개인정보 내보내기 범위를 충족하지 않는다.
- `GET /users/me/export/{id}`: 본인·동일 세션에 한함. `POST /users/me/export/download`: JSON `download_token` (응답 `archive_base64`, `sha256`). Android 다운로드 UI 및 대용량 export worker는 아직 없다.
- `POST/DELETE /users/me/notifications`: `test_`로 시작하고 뒤에 24~128자의 URL-safe 문자를 가진 합성 토큰만 허용한다. 등록 시 별도 시험 동의 확인, 소유권 검증, 암호화 저장, 철회 시 삭제. 실제 FCM 발송 없음; 기존 notifications_enabled 설정은 false 유지.
- `python -m scripts.task17_privacy_cleanup`은 dry-run, `--apply`는 만료 내보내기 암호문과 disabled/deleting 합성 계정의 시험용 토큰 제거. 아직 스케줄러 자동화 및 전 계정 삭제/보관 예외·백업 파기 미완료. 운영자 제한 작업으로 실행한다.

## 4. 비공개 Debug 버전 등록 (Release 아님)
기본 403/404. 실제 서명된 Debug APK 및 독립 승인 증빙을 준비하기 전 플래그를 켜지 않는다. `ENABLE_RELEASE_TEST=true`는 비공개 스테이징에만 적용하며 배포용 Release variant는 계속 disabled. 별도의 승인 환경에서 ECDSA P-256 개인키를 보관하고 공개키 DER의 Base64만 `RELEASE_TEST_APPROVAL_PUBLIC_KEY`에 입력. `RELEASE_TEST_EVIDENCE_DIR`은 저장소 외부의 읽기전용·운영자 관리 경로. 실제 `RELEASE_TEST_ORIGIN`은 인증서 검증 및 허용 IP 제한된 HTTPS origin. 앱 서버에서 외부 origin으로 요청하지 않는다. 별도 승인된 파일 서버에 `/private-debug/<versionCode>.apk` 경로를 직접 구성해야 하며 이번 ZIP은 그 파일 서버를 개통하지 않는다.

증빙 디렉터리에 `<versionCode>.apk`, `<versionCode>.json`, `<versionCode>.sig`를 준비한다. JSON 필드는 `version_code`, `version_name`, `min_supported_code`, `download_url`, `sha256`, `package`, `certificate_sha256`, `approved_by`, `approved_at`, `expires_at`, `scope`이다. package는 `kr.skylibrary.app.dev`, scope는 `private_debug_only`; 실제 APK는 debuggable, v2/v3 서명, 단일 서명자여야 한다. 승인자 UUID는 등록 요청 SUPER_ADMIN과 다른 활성 SUPER_ADMIN, 승인 시각 및 최대 30일 만료를 기록하고 JSON 원본 바이트에 ECDSA SHA-256 서명한다. 키·실제 서명·승인 기록은 제공하지 않는다. API 프로세스에서 `apksigner`와 `aapt2`를 신뢰된 Android SDK 설치로 확보해야 한다 (기본 컨테이너에는 없음; 별도 검토된 도구 이미지/읽기전용 mount 필요). 누락 시 차단된다.

`POST /admin/app/versions`의 기존 DTO와 MFA 관리자 세션으로 등록한다. 실제 서명, manifest, 인증서 SHA256, APK hash, origin, 승인 증빙을 검증한 경우에만 private test `app_versions` 행을 기록한다. DB의 `released` 값은 이 시험 경로에서 비공개 Debug 배포 메타데이터를 의미하며 운영 Release를 의미하지 않는다. `/app/version`은 test flag 및 유효한 증빙이 있어야 DB 값을 반환한다. 실제 파일 서버·APK·SDK·승인 키가 없는 현재 기본 응답은 404. 운영 Release 승인·철회·롤백 배포는 별도 단계에서 구현/검증한다.

## 5. RAG 업로드 연결
TASK-14의 검역 업로드→RAG 문서 draft 생성 후 독립 검수자가 `task14_admin verify-source`로 정확한 원본 해시와 권리 증빙 등록. 한 문서 버전당 원본 한 개만 허용. 편집자는 해당 draft의 작성자, 별도 검수자는 source evidence 작성자여야 한다. 기존 TASK-10 권리 JSON 양식을 사용하되 `source_id`는 DB source UUID, `reviewed_by`는 실제 source 검수자 UUID, `evidence`는 등록된 permission_ref와 정확히 일치해야 한다. category mapping도 DB와 동일해야 한다.
```bash
python -m scripts.task17_rag extraction-hash <version-id> <permission-json>
python -m scripts.task17_rag stage <version-id> <permission-json> --apply
```
첫 명령이 출력한 실제 prepared_sha256을 별도 검수 후 기록한다. 모델 digest와 교육 전용 private embedding 권리 증빙 필요. 모델 호출은 DB 트랜잭션 밖, 결과 저장 직전 다시 source/권리/버전/해시/분류 확인. pgvector 실제 환경 필요. 생성 상태는 staging/extraction pending. 기존 `task14_admin extraction-pass`, 봉인·독립 검수·공개·검수된 평가셋 Hit@5 평가·인덱스 승인/활성화는 별도 수동 권한 절차로 남긴다. 모든 자동 공개 금지. 여러 문서 staging index의 자동 병합·재색인 및 정기 수집 자동화는 아직 미완료.

## 6. Android
`cd android; gradle --no-daemon assembleDebug` (Gradle 8.9/JDK 17/SDK35). 실제 빌드 실패(Gradle 없음), SDK/지도/Media3/Room/WorkManager 실기기 미검증. 시험 계정에서 재생 위치 저장 중 IOException 발생 시 암호화 Room에 최대 50개, 15분 TTL의 위치 checkpoint만 저장. WorkManager 네트워크 연결 후 같은 계정 확인, UUID idempotency, revision 검사, watched_delta=0/seek로 전송. 만료·계정 변경·충돌은 폐기, 시청 완료/시간을 소급하지 않는다. 완전한 오프라인 학습·퀴즈·훈련 동기화는 아님. Android 프로세스 내 API singleton으로 refresh 직렬화 공유. 계정 전환 시 큐 삭제; 다른 계정으로 전송 금지. 재생 중 서버 검증 실패 시 영상 중단 유지.

## 7. 보안 및 외부 의존성
환경을 실제 확보한 뒤 clean Python 3.12 설치, `python -m pip check`, 별도 설치한 `pip-audit -r backend/requirements.txt -r backend/requirements-content.txt`, SBOM/이미지 검사(예: 운영자 검증된 Trivy), Android dependency 및 SDK 검사 수행. 여기서는 실제 취약점 도구/DB 미확보로 CVE 검증을 완료하지 않았다. `docs/integration/REQUIREMENT_AUDIT.csv`의 119행을 기준으로 코드 잔여와 외부 차단을 구분한다. 원격 DB·Redis·AI·외부 API·메일·실기기·공식 원본 및 권리·전문가·개인정보 법적 공개 조건은 미확보. TASK-18/19 전 공개 금지.
