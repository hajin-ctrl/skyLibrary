# TASK-17 통합 및 미구현 기능 보완 — PARTIAL

기준: SkyLibrary_New_TASK16.zip (342개 파일). 이전 구버전 프로젝트 자료 미사용. 실제 소스 인벤토리·정적 검사 및 기능별 점검을 수행했으나 모든 코드의 의미적 결함을 찾아냈다고 보장하지 않는다. 135개 REST 계약과 119개 요구사항 ID·완료 조건 유지. 87개 기존 테이블 + 1개 신규 `privacy_export_artifacts`, head `0006_privacy_runtime`. 운영 Release 및 개인정보·콘텐츠 공개 차단 유지.

## 신규 구현·보완
- 미등록 6개 REST 경로 등록(앱 버전 1, 합성 export 3, 시험 알림 2). 앱 버전은 실제 signed DEBUG 및 별도 ECDSA 승인 증빙, 실제 SDK 검증, 독립 최고 관리자·MFA, 유효기간·해시·전용 HTTPS origin 요구. 운영 Release 아님; 파일 서버 미구축. 기본 조회 404. Android SDK 도구는 기본 이미지에 없다.
- 개인정보 합성 테스트: @example.invalid 허용 계정, 별도 정책 동의, 재인증, 동일 사용자/세션/버전, idempotency, AES-GCM, 5분 만료 및 일회용 다운로드, 제한적 필드와 용량. 시험 알림은 암호화 토큰 등록·철회, 실제 FCM 없음. cleanup CLI는 만료 암호문/비활성 합성 계정 토큰 삭제. 완전한 법정 export/계정 삭제 및 보존 예외·백업 파기는 미완료. 신규 Android 전용 UI 미완료.
- Android: 합성 계정의 IOException 시 마지막 영상 위치만 암호화 Room 큐, WorkManager 네트워크 후 재전송, UUID 멱등, 서버 revision, owner 검증 및 shared API mutex. 만료/충돌/타 계정 차단, 오프라인 시청시간·완료 소급 금지. Room/WorkManager 실기기 및 전체 앱 컴파일 미검증. 완전한 학습/퀴즈/훈련 동기화 아님.
- RAG: 검역 업로드 기존 버전 → 출처 독립 검증 및 정확한 원문·권리·학년 분류 → 추출/청킹/BGE-M3 호출 → DB 재검증 후 private staging index 연결 CLI. 외부 모델 호출 중 DB 트랜잭션 잠금 없음. 자동 공개 금지. 실제 벡터 쓰기·모델 미검증; 별도 extraction-pass·봉인·검수·평가·승인 필요, 다문서 병합/재색인 미완료.
- Outbox 회수 이벤트가 기존 일반 job deadline을 지나도 미확인 invalidation을 계속 재시도하도록 보완. 실제 PostgreSQL/Redis 동시성 미검증. TASK-08의 실DB probe fixture는 0005 강화 공개 뷰에 맞게 독립 작성자/검수자/공개자·증빙을 PostgreSQL 롤백 시험에만 추가. 실제 2연결 lock probe 작성 (아직 미실행, 업무 동시성 검증 아님).
- 입력/파일: 공식 URL 제어문자/백슬래시/fragment 차단, HWPX path traversal/암호화/symlink/압축비·추출량 제한. 악성 PDF/HWP sandbox 및 실취약점/침투 시험 미완료.

## 실제 실행 결과
Python pytest 188 통과/1 skip(LangGraph)/0 실패. TASK-17 신규 7 테스트. SQLite 합성·모의 테스트, 실제 암호화/승인 ECDSA 검사(실제 APK 서명 검사는 대역). API 계약 검사 18/18 및 실제 등록 경로·Method·상태코드 135/135. Kotlin/JVM 신규 8, 기존 47 (합계 55), Kotlin PSI 19개 문법 오류 0. 실제 Nginx TLS loopback+Uvicorn 12개 검사 통과(임시 자체서명 인증서, 운영 아님). GPG 합성 암호화/복호화·파일 무결성 통과. Alembic head 및 PostgreSQL 오프라인 SQL 생성 성공. 공식 후보 validate 결과 source 26, draft 22, emergency 15, publications 0, DB write false. 실제 Android build 명령 실패: gradle 미설치; SDK/Gradle 확보하지 못함. APK 0. 실제 Docker/PG/Redis/Ollama/LangGraph/외부 API/SMTP 실행 없음. 실제 보안 취약점 검사 미수행; 로컬 pip check는 프로젝트 외 moviepy/Pillow 불일치 보고, clean 설치 및 프로젝트 CVE 검증 필요.

## 잔여
공식 원본·이용허가·전문가 검수 및 미성년자 적법 처리, 원격 Ubuntu/TLS/DB/AI/공공 API/SMTP 실연동, PG 모델 호출·회수·Outbox 동시성, Android 전체 Gradle/SDK 및 Media3·지도 SDK·실기기, 인앱 공식 임베드·도보 길찾기, 관리자 세부 편집 UI·MFA 복구, 개인정보 파기/백업·실제 알림, 완전 오프라인 동기화, 자동 다문서 RAG 파이프라인, 운영 보안·부하/실제 Release 빌드 및 서명·배포. 공개 콘텐츠 0, 운영 공개 및 Release 차단. 전 요구사항 세부 잔여는 `integration/REQUIREMENT_AUDIT.csv`에 명시.

## 상태표
119개 중 MISSING 6 (EMG-11, SEC-06, OPS-08, REL-02, REL-03, REL-04), PARTIAL 109, IMPLEMENTED 4, VERIFIED 0. 기존 4개 IMPLEMENTED 유지, 검증 상태는 전체 요구사항 단위 모두 NOT_TESTED. 변경 APP-07/SEC-05/REL-01/REL-05는 PARTIAL로만 변경. 단계 17/19 산출물 작성은 89.5%이나 기능 완성률과 다르다. 실제 전체 기능 코드 구현률 4/119, 개발 착수율 113/119. TASK-18에서 테스트 및 승인 확보 필요.
