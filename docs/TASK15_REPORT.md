# TASK-15 Android 앱 및 FastAPI 연결 구현 보고서

결론: PARTIAL. 실제 Kotlin/Compose 소스와 API 연결 코드, 모바일 백엔드 3개 작업을 추가했다. Android 전체 컴파일 및 설치는 성공하지 않았으며 APK는 제공하지 않는다. 기존 135 REST 설계 및 12개 도구 계약, 87 DB 테이블 코드와 0005 migration, 119개 요구사항, 개인정보 및 미검수 자료 공개 제한을 유지한다. 이전 프로젝트 소스/데이터 재사용 없음.

## 코드 변경
| 영역 | 구현 코드 | 남은 제한 |
|---|---|---|
| UI | MainActivity, Material3, 홈/긴급 고정 접근, 화면 선택 복원, ViewModel/StateFlow, 접근성 48dp 기반 | 실제 갤럭시/회전/TalkBack/전체 타입 컴파일 미검증 |
| 계정 | AccountScreens, Keystore AES-GCM, Retrofit/OkHttp, JWT 회전 직렬화, 이메일 변경/인증, MFA 및 탈퇴 상태 | SMTP/PG/Android Keystore 실제 시험, 법적 공개 조건, 정책 목록 일치, 파기 자동화 필요 |
| 학습 | LearningScreens, VideoScreen, 학년/분류/영상/퀴즈/훈련/기록, Media3 MP4/HLS | 실제 재생 및 진도 저장 실검증, 인앱 임베드 없음, 개인 기록 Room 동기화 미구현 |
| AI | 질문/작업 조회·취소·대화/출처, 임시 상태 | 실제 모델 및 Redis/Celery, 자연어 및 안전성 평가 필요 |
| 긴급 | 기존 5개 TASK-13 긴급 Kotlin 소스 보존; OnlineEmergency 추가 | 실제 지침 없음, 실제 APK 및 Room·WorkManager 시험 미실시 |
| 실시간 | 위치 동의 1회, 수동 지역, 상태·시각, AirPopup, 시설 지도 연결 | 키·API·기기 미확보, 첫 시작 지역 미선택이면 조회 불가, 외부 길찾기, 선택형 Kakao SDK 미빌드 |
| 카드 | 오늘 최대 3개, 부족 상태 | 승인 카드 0 |
| 관리자 | 계약 기반 JSON 작성/검수/회수/조회 폼, RBAC/MFA 서버 연계 | 전용 폼·파일 업로드 UI·서명 도구 연계 및 실제 검증 필요 |
| 백엔드 | app/config, app/version, content/reports | 129/135 등록, app/version는 미승인 404만 반환, export 3/알림 2/배포 등록 1 미등록 |

## 실제 실행 검증
- Python 회귀 pytest: 173 passed, 1 skipped (기존 LangGraph 의존 테스트). 기존 170 + 신규 3. 합성 데이터의 SQLite 콘텐츠 신고/승인 회수/개인정보 최소화, 기본 차단 및 계약 경로 점검 포함.
- API 계약 검사: 18개 통과. 실제 API 등록 경로·메서드·성공 상태 코드 검사는 회귀 테스트 포함. 전체 OpenAPI 적합성 인증은 아님.
- Uvicorn 로컬 HTTP: 9/9 기본 정책 검사 통과(health 200, ready 503, config 200, version 404, report 403, emergency scenarios 및 offline-version 200, videos 및 air-quality 403). 실제 DB 미준비임을 확인했다.
- Kotlin/JVM: 신규 순수 Kotlin 계약 경로·역할·최신성 27개 통과, TASK-13 Python 서명→Kotlin ECDSA 및 합성 상태 검증 20개 통과.
- Kotlin PSI: Android Kotlin 18개 파일 문법 파싱 오류 0. 이는 Android 의존성 기반 타입 검사 및 컴파일과 다르다.
- Gradle assembleDebug 스크립트 실제 실행 실패: gradle command not found. Android SDK/Gradle 부재 및 다운로드 도메인 DNS 접근 실패. Java 21 및 kotlinc 1.9.0은 확인했지만 앱 빌드용 JDK17/Gradle8.9/SDK35 체인은 미검증.
- Alembic head 0005_admin_runtime 확인. 실제 PostgreSQL에 적용하지 않음.

## 안전·개인정보
앱은 개발 전용이며 Release 비활성. 사용자 정밀 위치 영구 저장 및 LLM 전송 없음, 미검수 상세 지침/허위 API 값 없음, 공개 데이터 및 승인 콘텐츠 0. 신고 내용 자유 입력 차단, 승인된 콘텐츠 버전 및 사유 코드만 저장. 앱 화면에서 검수 상태를 표시해도 서버 검증과 전문가 자격/이용허가 실확인을 대체하지 않는다. 관리용 JSON UI 및 서버 통합은 실제 MFA/RBAC와 독립 검수 조건을 유지한다.

## 추적 상태
119개 중 MISSING 16, PARTIAL 99, IMPLEMENTED 4, 전체 기능 VERIFIED 0. APP-03/05/08/09/10만 MISSING→PARTIAL. APP-07 개인 기록 기기 동기화 MISSING 유지. 기존 기능 코드·외부 조건 및 전체 검증 상태를 과장하지 않는다. 다음 TASK-16 중앙 서버 구성·검증 및 남은 문제 보완.
