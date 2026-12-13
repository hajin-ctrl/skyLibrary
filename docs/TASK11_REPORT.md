# TASK-11 AI 에이전트 개발 보고서

기준: SkyLibrary_New_TASK10.zip, 신규 프로젝트만 사용. 2026-12-13 KST.

## 결론: PARTIAL
실제 실행 가능한 서비스 코드와 개발자용 실연동 검증 명령을 통합했다. 실제 모델 추론, LangGraph 라이브러리 실행, Redis/Celery 및 PostgreSQL 연동, 공식 자료 승인과 안전성 검증은 완료하지 않았다. 학생 또는 실제 응급 환자 대상 공개 사용은 금지한다.

## 구현 및 변경
- `backend/app/agent/ollama.py`: Qwen2.5:7B 로컬 HTTP `/api/chat`, `/api/tags`, digest 전후 확인, 구조화 JSON 및 tool_calls, 응답 크기 제한, 외부 호스트/redirect 차단.
- `graph.py`: LangGraph StateGraph 위험 게이트/조건부 전이, 교육·실시간·긴급 redirect/응답 보류. 이전 임시 사용자 턴을 참고하되 서버 모드·학년·입력을 고정. 교육은 TASK-10 승인 검색 및 정확한 발췌/인용만 허용. 모델이 생성한 임의 문장/URL은 응답하지 않는다. 새로운 입력이 위험하거나 모호하면 모델 이전에 redirect. 정규식 기반으로 임상적 분류 성능은 미검증이다.
- `tools.py`: 기존 12개 계약을 재사용하고 mode, 권한, 입력/출력, 길이/호출 횟수, 타임아웃, 위치 동의 검증. RAG, 교육·모의훈련·카드뉴스 DB 조회 adapter, 긴급 프로토콜 참조, 위치/전화 UI action을 구현. AED·대피시설·재난·대기질·감염병 도구는 실제 제공기관 연동 전 명시적 unavailable만 반환. 교육 카탈로그 및 카드 결과의 채팅 표시와 최신 데이터 렌더링 미완료.
- `emergency.py`: 검수 기반 공통 상태 머신, 정확히 승인된 별칭/상황 ID, 우선순위·확인 사실·질문 이력·승인 옵션·unknown·revision, 최대 2질문. 정정은 이전 경로 폐기 및 새 평가 필요. 일반 LLM과 독립. 해시·공개·최신 검수·출처·금지행동이 포함된 seal이 일치하지 않으면 상세 지침 반환 금지. 실제 상세 지침 0, 운영 기본 공개 차단. TASK-14 발행 코드와 canonical seal 연계 필요.
- `state.py`, `runtime.py`: Redis WATCH/MULTI, AES-GCM 암호화, HMAC scope, 최대 15분, user/family/auth_version별 임시 job/대화, idempotency, 취소·늦은 결과 폐기, 30초 작업 마감, 명시적 ai_history 정책 동의, 학년/대화 revision 일치, 승인 인용 재검증. Celery broker에는 원문·위치가 아닌 식별자만 전달. 영구 DB outbox/작업·대화·checkpointer, 전역 큐 제한은 구현하지 않았으며 기존 DB 계약과 완전 일치하지 않는다.
- `agent_router.py`: 신규 등록 9개(전체 59개), 기존 계약 method/path/status 대조. AI 개발용 gate와 JWT/RBAC, 비회원 긴급 fallback은 별도. Nginx 기존 health-only, 실제 공개 플래그 false 유지.
- Dockerfile/CI/환경변수 설정 갱신, 실제 모델/Redis probe 추가. 기존 85개 테이블/Alembic head `0004_learning_runtime` 유지.

## 실제 검증
- Python 3.13.5: pytest 기존 69개 + 신규 37개 = 106 PASS, 신규 LangGraph 라이브러리 의존 테스트 1 SKIP (패키지 설치 실패). 모의 HTTP/합성 프로토콜/메모리 상태 대역 및 기존 SQLite 검증 포함. 실제 AI/Redis/PostgreSQL을 검증한 것이 아니다.
- API 계약 검사 18/18. 실제 등록 API 59개 method/path/기본 success status 일치. 정적 계약의 전체 REST 135개와 도구 12개 유지.
- 실제 Uvicorn HTTP: GET health 200, ready 503, POST ai/chat 403 (기본 gate), emergency/analyze 200 및 emergency/respond 200 (상세 지침 없는 고정 fallback). TestClient로 입력 오류 422도 확인.
- 신규 후보 데이터 검증: source 26, draft 22, emergency research candidate 15, publications 0, DB write false.
- Alembic head 조회: 0004_learning_runtime. Python compile 확인.

## 미검증/미완료
1. 실제 Ollama Qwen2.5:7B/BGE-M3 실행·tool calling·structured output·digest 실연동, LangGraph 설치·native graph 실행, 모델/패키지 버전 호환성/취약점 검사. 후보 버전 pin 1.3.3. 설치 시도 실패(환경에서 배포본 미확보).
2. Redis WATCH 실제 동시성·TTL, Celery job 전달·worker·timeout·복구, PostgreSQL 실제 schema/approved views/pgvector/citation 쿼리, DB 권한 분리. 실제 모델과 worker의 성능 및 전역 큐/부하 검증 필요.
3. 공식 원본/권리/학년별 전체 분류 및 승인 자료 0, 실제 RAG 검색 성능/관련성/쉬운 표현/안전성 평가 미수행. 승인된 원문 발췌만 허용하므로 자유 생성/연령별 표현 미완료.
4. 다양한 자연어·동의어·정정 이해는 초기 exact label/alias, unknown, 새 평가 경로 수준. 긴급 분류 재현율·위험 행동 차단·전문가 임상 검증·실기기 UI/ACTION_DIAL/오프라인 번들 미완료. 직접 게스트 API fallback과 Android 사용 가능은 별개.
5. TASK-12 5개 외부 provider 미연동, TASK-14 승인/회수와 원자적 seal·응답 최종 검증, 영구 기록·DB outbox·데이터 파기 및 법적 검토, 운영 배포 미완료. 타임아웃된 읽기 스레드가 잠시 지속될 수 있고 실제 최악 지연 미측정.

## 상태표 갱신
119개 ID 보존, AI-01~10 및 EMG-02/03/04/05/06/09/10, SEC-02 총 18개 MISSING→PARTIAL. MISSING 39, PARTIAL 76, IMPLEMENTED 4, VERIFIED 0; 전체 요구사항 검증 NOT_TESTED 119. 공개 상태 모두 비공개 유지. 실제 운영 데이터가 아닌 후보/시험 코드만 포함.

## 다음 단계
TASK-12: 외부 공공 API 공식 문서 확인 및 실연동 adapter, 캐시/상태/지도·지역/위치 동의, 실시간 결과 렌더링. TASK-09~11 미완료 검증 병행. [프롬프트](NEXT_TASK12_PROMPT.md).
