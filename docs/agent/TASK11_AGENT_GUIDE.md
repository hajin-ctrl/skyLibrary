# TASK-11 개발 전용 AI 에이전트 실행 가이드

## 제한과 실행 전제
- 실제 학생, 미성년자, 응급 환자의 정보나 실제 위치를 테스트에 입력하지 않는다. 테스트 계정은 TASK-07의 허용 목록에 있는 성인/합성 계정만 사용한다. `APP_ENV=development`, `ENABLE_ACCOUNT_REGISTRATION=false`, `ENABLE_AI_CHAT=false`, `ENABLE_PUBLIC_CONTENT=false`, `ENABLE_CONTENT_SCHEDULE=false`는 그대로 둔다.
- 기본 `ENABLE_AI_TEST=false`, `ENABLE_EMERGENCY_TEST=false`. 공개용 Nginx는 기존대로 health 이외의 경로를 차단한다. 실제 긴급 상황용 서비스가 아니다. 승인된 실제 자료가 없으므로 상세 긴급 안내와 실제 RAG 답변은 제공되지 않는다.
- 기존 DB 85개 테이블 및 Alembic `0004_learning_runtime` 유지. Docker, DB, Redis, Ollama 모델 실행과 LangGraph 설치는 개발자 환경에서 별도로 검증해야 한다. LangGraph 1.3.3은 PyPI 배포본 존재를 확인한 초기 후보 pin이며 전체 의존성·보안 검증은 아직 아니다. API 참고: https://docs.ollama.com/api/chat, https://reference.langchain.com/python/langgraph/graph/state/StateGraph, https://pypi.org/project/langgraph/1.3.3/.

## Windows PowerShell (프로젝트 루트, 신규 일회용 개발 DB)
```powershell
py -3.12 scripts/init_env.py
docker compose up -d --build
docker compose --profile ai up -d ollama
docker compose exec -T ollama ollama pull qwen2.5:7b
docker compose exec -T ollama ollama pull bge-m3
docker compose exec -T api python -c "import httpx; print([(x['name'],x['digest']) for x in httpx.get('http://ollama:11434/api/tags',timeout=10).json()['models']])"
```
`.env`에 실제 조회한 전체 digest를 `AI_LLM_DIGEST`, `RAG_EMBEDDING_DIGEST`로 설정한다. 임의 digest를 넣지 않는다. 기존 `.env`에 `ENABLE_AI_TEST=false`, `ENABLE_EMERGENCY_TEST=false`가 없으면 추가한다. 설정 변경 후 컨테이너를 재생성한다. 서버 모델이 정확히 `qwen2.5:7b`로 보고되어야 한다.

```powershell
docker compose --profile ai up -d --build --force-recreate api ai-worker
docker compose exec -T api python -m scripts.task11_agent probe-state
docker compose exec -T api python -m scripts.task11_agent probe-model
docker compose exec -T api python -m scripts.task10_rag probe-model
```
`probe-state`는 실제 Redis 암호화/CAS/TTL과 삭제를, `probe-model`은 실제 Qwen 도구 호출과 JSON 구조화 출력 및 digest를 검사한다. 실제 공식 자료 질의응답의 안전성/정확도를 입증하지 않는다. 실패시 코드 성공으로 간주하지 않는다.

격리된 인증 테스트 절차는 `docs/development/TASK07_AUTH.md`를 따른다. `.env`에 `ENABLE_AUTH_TEST=true`, `ENABLE_AI_TEST=true`를 **개발 환경에서만** 설정하고 허용된 테스트 정책/메일 계정을 준비한다. AI 대화 기록을 쓰려면 별도 `ai_history` 유형의 현재 유효 정책 버전에 대한 동의가 필요하다. 실제 개인정보를 넣지 않는다. `ENABLE_EMERGENCY_TEST`는 검수된 프로토콜과 출판 처리 구현 전까지 false로 둔다. 테스트 전용 로컬 API 접속은 기존 `docker-compose.auth-test.yml` overlay로 가능하다. 외부 방화벽 개방 금지.

```powershell
docker compose -f docker-compose.yml -f docker-compose.auth-test.yml --profile ai up -d --build --force-recreate api ai-worker
```
API는 `127.0.0.1:8001`에서만 테스트한다. 기존 인증 가이드에 따라 JWT를 발급받아 사용한다. 기본 플래그가 꺼진 상태에서도 직접 API의 `/api/v1/emergency/analyze`와 `/api/v1/emergency/respond`는 고정된 신고/도움 UI action만 반환한다. 앱 및 실제 신고 연결은 TASK-13/15에서 구현할 예정이다. 실제 응급 상황에 이 실험 앱을 의존하지 않는다.

## API 동작
- POST `/api/v1/ai/chat`: Bearer JWT, Idempotency-Key 필수(8~128 ASCII), 일반 교육은 `grade_code` 필수. 명백한/모호한 위험은 200 `emergency_redirect`로 반환하고 작업 생성하지 않는다. 일반 유효 입력은 202, 이후 GET `/ai/jobs/{id}`로 결과 확인. 허용되지 않은 입력은 422. 다른 계정/다른 인증 세션은 조회 불가. 동일 세션에는 진행 중인 작업 1개만 허용한다. DELETE `/ai/jobs/{id}`는 queued/running 취소 및 늦은 결과 폐기.
- `context_token` 또는 `conversation_id` 중 하나만 사용. 반환된 `revision`을 다음 요청에 사용하고 `409 REVISION_CONFLICT` 시 다시 조회한다. 별도 동의한 대화만 `/ai/conversations` POST/GET, `/ai/conversations/{id}` GET/DELETE 사용. 개발용 임시 저장은 최대 15분, 세션 전체 키 만료에 따라 더 일찍 사라질 수 있다. 영구 대화 기록은 구현하지 않았다.
- POST `/emergency/analyze`: 비로그인. 직접 선택 또는 승인된 정확 일치 별칭만 상세 후보로 선택한다. 다중/불명확/미검수/실패는 고정 fallback. `/emergency/respond`는 승인 질문 ID·선택지 ID 또는 정확 일치 승인 라벨과 revision을 요구한다. 모름/불일치는 승인된 unknown 분기, 이전 사실 정정은 세션 종료 후 새 평가(기존 경로 재사용 금지). 최대 2개 질문 초기 정책. 자동 전화 없음. 실제 의료 표현/분류 및 전문가 검수는 별도 필수.

## 구현 제한과 후속 작업
- LangGraph 그래프는 일반 경로의 상태 전이를 담당하며 영구 checkpoint는 아직 없다. Redis의 암호화 상태 및 CAS는 별도 서비스가 관리한다. Redis-only 임시 작업/대화는 TASK-04의 `jobs/outbox_events/ai_conversations/ai_messages/ai_checkpoints` 영구 저장 계약을 대체하지 않는다. DB outbox, 영구 동의·삭제·보관 및 원자적 발행은 후속 구현이 필요하다. 브로커에 원문 대신 사용자/세션 식별자와 job ID만 전달. UUID 등 가명 식별자에 대한 운영 로그 보안도 필요하다.
- 교육 답변은 LLM 자유 생성이 아니라 검수 원문의 완전 일치 발췌 1개와 실제 DB 인용을 사용한다. 발췌의 관련성/안전성/연령별 쉬운 표현은 아직 전문가 평가 필요. 사용자나 문서의 명령은 실행하지 않는다. RAG 검색·최종 반환 전 재조회에도 불구하고 회수와 응답 사이의 완전한 원자성은 TASK-14 통합에서 해결해야 한다.
- 학습/모의훈련/카드 조회 도구는 승인 DB 조회 adapter가 있으나 채팅 화면의 목록 표시 계약은 후속 연결. AED·대피소·재난·대기질·감염병 5개 도구는 TASK-12 실연동 전 typed unavailable만 반환한다. 임의로 위치나 값, 최신 정보 없음으로 바꾸지 않는다. 위치 UI 요청은 좌표를 읽거나 전송하지 않는다.
- 긴급 DB adapter는 승인·최신 검수·공식 출처 및 정규화된 전체 그래프 SHA-256 seal을 요구한다. `load_protocol`의 canonical payload와 TASK-14 검수/발행 코드가 일치해야 실제 상세 안내가 가능하다. 금지 행동 포함, 모든 분기/라벨/질문 우선순위 검수 필요. 초기 프로토콜 수, 응답의 임상적 정확도, 자연어 정정/동의어 이해 및 긴급성 탐지 재현율은 미확보. regex/정확 일치 별칭은 보수적 초기 구현이며 진단/안전 보장이 아니다. 서버 DB 경로 장애·지연 시 상세 정보 없이 기본 UI로 복귀하지만 DB 장애의 실제 최악 지연은 측정하지 않았다.
- 도구당 timeout이 적용되며 타임아웃된 읽기 전용 스레드는 강제 중단되지 않을 수 있다. 풀 동시성 4, 호출 한도 2, Worker soft/hard limit 25/30초, job deadline 30초 설정. 전역 큐 용량 및 처리량/실시간 동시성, Docker/Windows/CI 실연동·보안 검증은 후속.
- 공식 원본, RAG 활용 권리, 승인 데이터, 실제 모델/DB/Redis 실행, 법적 개인정보 처리 요건은 아직 확보/확인되지 않았다. 운영 플래그는 해제하지 않는다.
