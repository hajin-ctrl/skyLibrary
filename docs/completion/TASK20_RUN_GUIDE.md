# TASK-20 비공개 보완 기능 실행 가이드

배포 판정 **NO_GO**. 실제 학생/실제 기관 콘텐츠가 아닌 합성 개발 DB 전용. 기존 TASK-19 설치·운영 가이드와 TASK-16 스테이징 구성을 먼저 참조한다. 운영 플래그, release variant, 미검수 콘텐츠 공개는 금지한다. 다음 명령은 실행 환경이 갖춰진 후 운영자가 직접 수행하는 재현 절차이며, 실제 DB/Android 실행 결과가 아니다.

## 회귀 검사
프로젝트 루트의 Python 3.12 전용 venv 및 검증된 의존성에서:
```sh
python -m pytest -q backend/tests
python -m scripts.validate_api_contract
python -m scripts.verify_task16_tls
python -m scripts.verify_task20_jvm
python -m scripts.check_task15_syntax
python -m scripts.task19_preflight --inventory-only
```
새 pin의 설치/호환성/CVE 확인은 여전히 차단되어 있다. pytest는 TASK-20 환경의 기존 설치 버전으로 실제 실행했다. JVM은 Android 전체 빌드가 아니다.

## 관리자 복구·인계·비공개 APK 회수
`ENABLE_AUTH_TEST`, `ENABLE_ADMIN_TEST`, `ENABLE_ADMIN_RECOVERY_TEST`를 격리된 합성 DB에서만 설정. 허용 목록에 테스트 계정만 등록. 실제 복구는 별도의 신원확인·책임자 절차 이후에만 고려. 관리자 복구는 대상 이외의 서로 다른 두 활성 SUPER_ADMIN의 MFA Access Token, 암호 및 새로운 TOTP가 필요하다. 신원 증빙은 이 도구가 검증하지 않는다. 한 명만 존재하거나 두 감독자도 MFA를 잃으면 중단한다. 인계는 기존 ADMIN 후임의 MFA와 명시 동의가 추가로 필요. 감독자 둘 중 한 명이 물러나며 다른 감독자는 유지. 토큰/비밀번호/TOTP는 대화식 비표시 입력만 사용. CLI는 신뢰된 운영자 콘솔에 한정하며 실제 계정 복구를 허용하지 않는다. 실행 예시(자리표시는 실제 테스트 UUID 및 auth_version으로 교체):
```sh
python -m scripts.task20_operator reset-mfa <target_uuid> <expected_auth_version>
python -m scripts.task20_operator handoff <source_uuid> <successor_uuid> <expected_source_auth_version>
python -m scripts.task20_operator withdraw-debug <version_code> <expected_sha256>
```
회수에는 기존 release-test 증빙 설정도 필요하다. `app_versions` UPDATE를 API 서비스에 추가 부여하지 않는다. 해당 작업은 격리된 DB 소유자 환경에서 별도 운영자가 실행한다. 회수는 DB 조회 차단이다. 실제 배포 서버 파일 접근 차단, CDN 회수, 기기 설치/업데이트 확인은 별도 작업. 이전 APK를 다시 공개하지 않는다. 실제 서명키를 생성하거나 포함하지 않는다.

## 개인정보·보관
`ENABLE_PRIVACY_TEST` 및 `ENABLE_SYNTHETIC_PURGE_TEST` 기본 false. 기존 개인정보 API를 통한 합성 계정 export는 v2 JSON으로 확장(범위는 privacy.py). 다운로드는 이전과 같이 재인증/소유자/5분/1회 정책. 법적 전체 내보내기가 아니다. 암호 및 인증 토큰, 원시 긴급 입력/Redis/백업/내부 감사는 포함하지 않으며 제외 범위를 명시한다.
```sh
python -m scripts.task20_retention purge-account <deletion_receipt_uuid> <user_uuid>
python -m scripts.task20_retention expire-auth
# 격리된 합성 DB 소유자가 검토한 뒤 명시적으로 --apply 추가
```
기본 dry-run은 변경 없이 종료(삭제 영향 분석 자체는 수행하지 않음). 정확한 삭제 영수증·사용자 UUID, 허용 합성 이메일, 삭제 대기, USER 전용, 관리자 이력 부재 필수. 삭제 후 영수증은 running으로 유지. 사용자 관계 행의 PG cascade 및 별도 캐시/파일을 실제 검증해야 한다. 관리자 및 법적 보존 대상 파기는 금지. 인증 만료 정리는 유효한 refresh chain을 보존한다.

백업은 자동 삭제하지 않는다. TASK-16 GPG 보관 구조를 유지하며 운영자는 DB/복제본/WAL/캐시/앱 장치/외부 수탁자/백업 목록을 작성하고 법적 보관 및 삭제 예외를 검토해야 한다. 백업 전체의 승인된 만료 정책 및 복구 후 삭제 대상 재적용, 실제 키/백업 파기 증빙을 별도로 확인한다. 기존 백업을 덮어쓰거나 무단 삭제하지 않는다. DB 삭제만으로 완전 파기 처리 금지.

## FCM 검증 전용
공식 FCM HTTP v1 `validate_only` 요청만 허용. `ENABLE_FCM_VALIDATION_TEST=false` 기본, 실제 격리된 Firebase 시험 프로젝트와 본인 시험 기기의 SHA-256 allowlist, 단기 OAuth bearer(외부 신뢰된 ADC 환경에서 발급), 명시 동의가 모두 필요하다. 시험 기기 토큰을 실제 사용자 DB와 연결하지 않는다.
```sh
python -m scripts.task20_fcm_validate
```
모의 HTTP 시험만 수행했다. FCM 발송/수신 SDK, 실제 사용자 동의/철회와 서버 전파, 권한, 스케줄러는 미완료. 기존 합성 토큰 등록/철회만 유지. 외부 토큰·키는 ZIP/Git에 넣지 않는다.

## 영상·지도·동기화·관리자 화면
Debug 전용 `-PskyEmbedTestApproved=true`는 실제 이용허가 및 별도 외부 정보 전송 검토가 완료된 시험 빌드에만 사용. 기본 false, Release false 고정. 서버는 정확한 embed URL, 별도 `source_rights`의 `embedded_playback:true`, `embed_evidence_ref`, 온라인 표시권을 검수/공개/조회 단계에서 확인한다. 실제 본편 재생 및 이용권 검토는 별도. WebView는 사용자의 명시 동의 후에만 표시되며 실제 제3자 네트워크/쿠키 동작은 검증 필요. 임베드와 외부 영상 시청 시간을 자동 학습 완료로 인정하지 않는다.
지도는 fresh 시설 좌표로 사용자 탭에 따른 Google Maps 외부 도보 길찾기 연결만 제공. 사용자 출발 위치는 전달하지 않음. 실제 지도 SDK/인앱 경로/안전 경로 보장은 미완료.
학습 동기화는 기존 서버 발급 세션의 퀴즈 제출, 선택형 모의훈련 응답/완료, 영상 checkpoint 요청을 합성 Debug 계정에서 암호화 재전송. 15분/50개/32KiB 한도; 자유입력 저장 제외, 동일 키, 계정 검사, 서버 충돌 처리. 오프라인 신규 시작/채점/시청 인정/전체 기록 복제는 없음. Room/WorkManager/Keystore 실기기 미검증.
관리자 6종 draft 스키마 기반 구조화 편집(기존 JSON 모드 병행), 서버 권한/검수/공개 정책 유지. 파일 선택/업로드, 전용 검수·전문가 증빙 편집, 지도형 UI 등은 추가 개발. Compose 전체 컴파일은 미수행.

## RAG 다중 문서 재색인
기존 TASK-14 관리자 재색인 요청(`/admin/rag/reindex`) 및 Worker를 이용한다. 검수된 공개 문서와 지정 모델의 기존 완전한 manifest 및 임베딩만 조합하여 staging을 작성한다. 누락/충돌/회수 문서/한도 초과 시 중단. 원문·청크·모델·권한을 다시 검사한다. 이전 평가/승인/활성 상태를 복제하지 않음. 재색인마다 별도 평가·검수 및 독립 활성화 필요. 실제 임베딩 및 pgvector/동시성은 검증 필요. 혼합 인덱스만 남아 개별 유효 manifest가 없으면 보수적으로 자료 부족 처리한다. 자동 스케줄링은 미완료.

공식 연동 참고(기능 규격이며 실제 이용허가 또는 실연동 증빙 아님):
- https://firebase.google.com/docs/reference/fcm/rest/v1/projects.messages/send
- https://developers.google.com/youtube/terms/required-minimum-functionality
- https://developers.google.com/maps/documentation/urls/get-started
