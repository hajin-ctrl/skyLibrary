# TASK-21 실제 개발 환경 확보 및 검증 보고서

**PARTIAL / NO_GO.** TASK-20 ZIP의 494개 파일을 새 작업 폴더에 압축 해제하여 TASK20_REPORT.md, VALIDATION_TASK20.json, REMAINING_TASK20.md, 119행 REQUIREMENTS_MATRIX.csv 및 TASK-19 RELEASE_GATE_TASK19.md를 확인했다. 이전 프로젝트 자료 미사용. 이번 세션은 Debian 13/Linux x86_64, Python 3.13.5, Java 21 환경이다. 원격 Ubuntu/도메인/공인 인증서/실기기 및 실제 공공 API·SMTP·FCM 키는 제공되지 않았다.

## 실제 설치/실행
- Python 3.12 venv 명령 exit 127(인터프리터 없음). 3.13.5의 별도 diagnostic venv는 생성 성공(기존 패키지 미상속, pip만 설치). 전체 `requirements-dev.txt` 및 후보 3개 개별 설치 모두 exit 1. 공식 PyPI에 후보 버전 등록 확인했으나 DNS 해석 실패, 새 후보로 회귀 테스트 미실행. 기존 Python 설치판 `pip check`는 MoviePy/Pillow 전역 환경 충돌. 신규 Python/Gradle/SDK/Docker 공식 다운로드 HEAD 및 Gradle checksum 다운로드 시도 실패. 시스템 패키지 강제 설치나 권한 변경하지 않음.
- Docker/Compose, PG/pgvector/psycopg, Redis, Celery, APScheduler, Ollama, LangGraph, JDK17/Gradle8.9/SDK35/ADB/apksigner/aapt2 미확보. 실제 `gradle assembleDebug` 명령 exit127. 실제 APK 0개. CVE 전체 감사 도구/컨테이너 SBOM 미실행. 기존 후보 보안 권고 검토는 기존 보고서 참조; PyPI 등록 확인을 CVE 통과로 취급하지 않음.
- 첫 pytest 236 pass/1 fail/1 skip. `test_emergency_canonical_seal_and_aliases`에서 SQLite 선언형 UUID가 NUMERIC affinity로 REAL 변환되어 값 훼손. SQLite 전용 test conftest에서 UUID DDL을 CHAR(32)로 지정해 문자열 affinity 유지; PostgreSQL DDL/운영 스키마 변경 없음. 숫자 전용 및 지수형 UUID 결정적 roundtrip와 PG 타입 보존 테스트 추가. 전체 최종 pytest 241 pass/0 fail/1 skip, 신규 4개 포함. 실제 PG 결함이라고 주장하지 않음.
- 순수 JVM 20+27+8+12=67개 통과, PSI Kotlin 21개 파일 syntax 오류 0. 첫 동시 JVM 실행 timeout 이후 누락된 3개 명령을 개별 재실행하여 exit 0 확인. Android 전체 빌드/Room/WorkManager/Media3/지도/UI 미검증.
- 실제 Nginx+Uvicorn loopback TLS 12개 통과, 8 동시 작업자 120건 기본 HTTP 성공(median 6.26ms, P95 13.61ms); DB·AI 없는 로컬 지표. GPG 합성 파일 암호화/복호화 및 SHA·추출 검사 성공; PG dump/restore 아님. Alembic PostgreSQL offline upgrade head SQL 생성 성공, 실제 마이그레이션 아님. API 정적 검사 18개 및 기존 135개 기본 접근 제한/등록 대조 테스트 통과. 12 도구 계약 유지.

## 수정 및 재현 도구
- Dockerfile에 누락된 TASK18 refresh probe 및 TASK20 operator/retention/FCM validation CLI 복사 추가. 신규 read-only 환경 inventory와 PG rollback-only synthetic probe 포함. PG probe는 실제 PG에서만 계정 복구/인계·개인정보 export/purge 시험; DB 환경이 없어 help/import 및 정적 검사만 실행했다. 별도 동시성 probe 및 staging workflow에 연결했지만 실제 workflow 실행하지 않음. API의 release row 권한을 확대하지 않았다. 다중 RAG 문서·APK 회수·FCM 실제 연동은 계속 차단.
- 수동 GitHub Actions `task21-environment.yml`: 사용자 비공개 저장소에서 실제 Python 3.12 clean install, pip check, pytest, pip-audit 및 Debug 빌드, lint, 서명/패키지/hash 확인 후 실제 생성된 Debug만 artifact 가능. 현재 CI 실행/업로드/설치 없음. 기존 스테이징 안내의 마이그레이션 표기를 0006으로 정정.
- 실제 사용자가 재현 가능한 Windows/Ubuntu 가이드, 신규 환경 상태 및 로그, 최종 배포까지의 차단을 첨부했다.

## 최종 판정
119행: MISSING 4, PARTIAL 111, IMPLEMENTED 4, VERIFIED 0; 모두 운영 비공개. 기존 요구사항 상태를 임의 상향하지 않았다. 착수율 96.6%, 전체 구현 완료율 3.4%, 전체 검증 완료율 0%, REST 등록률 100%. 135개 REST/12개 도구/88개 DB 코드/0006_privacy_runtime 유지. 운영 공개 및 Release variant 비활성. 실제 승인 원문/전문가 검수·배포 승인·APK 없음. 코드 개발 자체도 남아 있어 검수만 남은 상태가 아니다. 상세 [잔여 목록](environment/REMAINING_TASK21.md), [가이드](environment/TASK21_RUN_GUIDE.md), [실제 결과](environment/VALIDATION_TASK21.json), [다음 프롬프트](NEXT_TASK22_PROMPT.md).
