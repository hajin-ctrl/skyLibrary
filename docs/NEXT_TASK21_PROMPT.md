# TASK-21 실제 개발 및 중앙 서버 환경 확보

TASK-21 진행해줘. SkyLibrary_New_TASK20.zip을 기준으로 TASK20_REPORT.md, docs/completion/VALIDATION_TASK20.json, REMAINING_TASK20.md, REQUIREMENTS_MATRIX.csv 및 TASK-19 NO_GO 조건을 확인하고 실제 실행 환경을 구축·검증해줘.

실제 접근 가능한 개발 환경에서 Python 3.12 전용 venv와 후보 의존성 clean 설치·호환성·CVE 검증, Ubuntu/Docker Compose, PostgreSQL 16·pgvector 0006_privacy_runtime, 서비스별 DB 권한, Redis·Celery·APScheduler·Ollama Qwen2.5:7B/BGE-M3·LangGraph를 준비하고 실행 검증해줘. 실제 원격 서버·도메인·공인 인증서가 없다면 로컬 비공개 개발 환경으로 구분해줘. 인증키·실제 계정·서명키는 제공받지 않은 상태에서 만들거나 출력하지 마.

JDK 17·Gradle 8.9·Android SDK 35 및 Build Tools, ADB를 공식 설치 경로로 확보하고 실제 Debug APK 전체 컴파일과 수정, 설치·통신·Room·WorkManager·Media3·임베드·지도·동기화·관리자 화면 검증을 가능한 범위에서 수행해줘. 실패나 SDK/기기 부재는 명확히 기록하고 실제 생성된 APK만 제공해줘. Release variant는 활성화하지 마.

TASK-20의 합성 관리자 복구·인계, 개인정보 내보내기/삭제, FCM validate_only, 재색인 및 APK 회수 기능의 실제 PG 동시성 및 권한 검증을 진행해줘. 실제 사용자 개인정보나 실제 FCM 발송은 허용하지 마. 실제 공식 원문·이용허가·독립 전문가 검수 없이 상세 긴급 대응이나 콘텐츠를 공개하지 마.

135개 REST API·119개 요구사항·12개 도구 계약 및 비로그인·오프라인 긴급 도움을 유지하고 과거 프로젝트를 재사용하지 마. 실환경 설치·실행 성공, 코드 수정, 미검증·외부 차단을 분리하여 SkyLibrary_New_TASK21.zip, 실행 가이드, 실제 로그·검증 결과, 갱신 상태표를 제공해줘. 답변 마지막에 TASK-22 공식 콘텐츠 확보 및 전문가 검수용 프롬프트도 자동 생성해줘.
