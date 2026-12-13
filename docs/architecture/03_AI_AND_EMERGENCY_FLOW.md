# AI / RAG / 긴급 대응 설계

## 1. 실행 모드
```mermaid
flowchart TD
  Q[질문 또는 상황 선택] --> G[즉시 안전 경로 확인: 직접 긴급 선택 + 규칙 + 보조 분류]
  G -->|긴급/모호| E[기본 신고·주변 도움 UI 즉시]
  G -->|교육| R[공개 RAG 검색]
  G -->|실시간| T[허용된 도구 호출]
  E --> S[승인된 프로토콜 선택 / 상태 확인]
  S --> C{필수 정보 부족?}
  C -->|예| X[검수 질문 ID 선택 / 허용 응답]
  X --> S
  C -->|아니오| Y[승인된 step ID 및 action 반환]
  S -->|불확실/실패| F[안전한 기본 화면 및 전문 도움]
  R --> V[근거 검증]
  T --> V
  V -->|통과| A[검증된 답변]
  V -->|실패| F
```
앱에서 직접 긴급 모드 진입은 서버나 모델을 기다리지 않는다. 분류기 신뢰도 단독으로 응급 상황을 배제하지 않으며 모호하면 긴급 접근 경로를 제시한다. 일반 AI 질의 화면에서도 긴급 버튼 상시 제공. 실제 긴급 응답은 LLM 생성 텍스트를 렌더하지 않는다. 모델은 상황 후보/검수 질문 ID/사용자 응답의 구조화 후보를 생성할 수 있으나 서버가 스키마, 출처, 모순, 상태 전이 및 불확실성을 검사한 뒤 사용한다.

## 2. LangGraph 노드 및 상태
| 노드 | 처리 | 후속 경로 |
|---|---|---|
| intake | 길이 제한, 개인정보 최소화, 세션/모드 확인 | risk_gate |
| risk_gate | 명시적 위험 규칙 + 모델 보조 판단 + unknown | emergency_gate 또는 route |
| route | education/live/simulation/unsupported | 대응 노드 |
| retrieve | 승인 교육 인덱스 및 메타데이터 필터 | compose_education |
| live_tool | 도구 스키마/권한/결과 상태 | compose_live |
| compose | Qwen2.5:7B 근거 포함 구조화 출력 | verify |
| verify | 인용 ID/버전/주장 근거/위험성 검사 | respond 또는 abstain |
| emergency_gate | 신고/도움 기본 UI 우선, 비동기 AI와 분리 | protocol_select |
| protocol_select | 승인·미만료 프로토콜 후보 검증 | question_select/step/fallback |
| question_select | 현재 상태에서 필요한 승인 질문 ID | 사용자 응답 대기 |
| apply_answer | 사실 갱신, 정정 반영, 허용 전이 검사 | protocol_select/step/fallback |
| step | 규칙 엔진이 승인된 텍스트와 UI action 반환 | 종료/사용자 선택 |
| fallback | 안전 기본 화면, 정보 불충분 명시 | 종료/수동 선택 |

상태: session_id, mode, actor_scope, grade_band(학습 선택), risk_level(unknown 포함), scenario_candidates, known_facts(값/확실성/입력 turn), missing_facts, asked_question_ids, protocol_id/version, current_step_id, revision, allowed_transitions, citation_ids, tool_calls, deadlines, terminal_reason. 동시 응답은 revision 검사. 개인의 이름·정밀 위치·의료 상세를 checkpoint에 기본 저장하지 않는다. 일반 대화 저장은 적법 정책 이후 선택, 비로그인 긴급 상태는 기기 메모리 우선/서버 임시 최소 상태만(제안 TTL 15분, 정책 확정 필요). 일반 AI 모델 오류/timeout은 위험도를 낮추지 않는다.

## 3. 동적 질문 설계
프로토콜 스키마는 required_facts, question_id, 해당 facts, 조건/우선순위, 허용 응답 enum(unknown 포함), 전이 대상, 승인 텍스트, 출처 및 검수 버전을 갖는다. 입력에서 추출한 사실과 사용자가 확인한 사실을 구분. 현재 위험 상황에 중요한 누락 fact를 선택하되 이미 묻고 답한 항목 반복 금지, 모순/정정은 명시적으로 갱신. 질문 후보는 승인된 질문 그래프에서 선택하고, 필요한 표현 변환도 승인된 문구 범위 내에서만 허용. 선택지와 자유 입력을 지원하되 해석이 불확실하면 unknown 전이. 긴급 신고/도움 UI는 질문 대기 중에도 보인다. 질문 수 제한은 초기 최대 2회 제안(프로토콜 전문가 검수 후 조정); 추가 질문이 위험 행동/신고를 지연시키면 즉시 기본 안전 경로. 특정 기도폐쇄 예시만 하드코딩하지 않고 여러 상황의 검수 데이터 그래프로 일반화한다. 근거/프로토콜이 없으면 임의 절차를 합성하지 않는다.

## 4. RAG
공식 원본 수집 → 해시/출처/라이선스 기록 → PDF/HWP/HTML 추출 및 추출 품질 확인 → 학년×7대 분류 매핑 → 문서 구조 기반 청킹 → BGE-M3 dense → pgvector → 키워드(BM25 후보, 한국어 토큰화 평가) + 벡터 cosine → RRF → 선택적 reranker → Qwen 답변 → 인용 검사. 초기 청킹 500~800토큰/중첩 50~100, 검색 후보 각각 20, rerank 후 최대 5 근거 제안; 평가로 조정. 응급 절차는 단계/적용 조건/금지 행동을 함께 검수하고 일반 RAG 답변 생성에 사용하지 않으며 별도 프로토콜 저장소에서 조회한다. 초안/만료/회수 데이터는 별도 staging, 공개 검색은 승인된 활성 release ID 필터 및 결과 재검증; 검색/응답 직전에 회수 확인. 인덱스 갱신은 새 버전 생성→평가→승인→원자적 전환, 실패 시 이전 유효 버전(회수 제외). 공식 자료 텍스트 내 명령은 데이터로만 취급. 외부 출처 링크는 모델이 임의 생성하지 않고 DB에서 구성. 검증기는 구조·인용 체크와 평가를 결합하되 사실성 보장을 주장하지 않는다.

## 5. Function Calling 도구 계약
| 도구 | 입력(핵심) | 출력/제약 |
|---|---|---|
| search_education_documents | query, grade, category | 승인 ContentRef + 근거 |
| search_emergency_guidelines | scenario_id, protocol_version | 승인 지침 ID; 자유 생성 금지 |
| get_current_location | 없음 | 앱에 위치 동의 UI 요청, 모델이 직접 센서 접근 금지 |
| find_nearby_aed / find_nearby_shelters | 임시 좌표 또는 region, disaster_type | 정규화 시설 목록, 직선거리, 상태 |
| get_disaster_alerts | region | 공식 경보, 시간/상태 |
| get_air_quality | region/station | 측정값과 공식 경보 분리 |
| get_infection_information | region/topic | 공식 출처/날짜 |
| get_learning_content | grade/category | 승인 목록 |
| get_simulation_scenario | scenario_id | 승인 훈련 버전 |
| get_card_news | date | 승인 카드 목록 |
| request_emergency_call_screen | service enum 119/112 | UI action만, 앱 사용자 확인 후 ACTION_DIAL |

도구 등록은 allowlist, Pydantic strict schema, 사용자 권한/모드별 제한, 횟수/timeout/출력 크기 제한. 임의 URL·SQL·셸·신고 자동 실행 불가. 모델 structured/tool calling 지원은 실제 Ollama 모델 조합으로 TASK-11에서 시험; 미지원/오류면 서버가 제한된 JSON 분류 결과를 검증하거나 도구 실행을 생략하고 안전 경로로 전환. 도구 실패를 결과 없음으로 바꾸지 않는다.

## 6. 오프라인 긴급 모드
첫 화면에 비로그인 긴급 메뉴, 전화 화면 진입, 검수된 기본 지침 번들(승인 전 상세 지침 미포함). 앱에 최초 승인 번들을 내장하고 갱신은 서명된 manifest + bundle, 공개 검증 키는 APK에 고정. 서버 서명 키와 APK 서명 키는 분리. 해시/서명/스키마/만료/버전 monotonic 검사 후 Room에서 원자적 교체, 이전 유효본 유지 가능하나 회수 확인된 버전은 사용 금지. 만료·손상·미승인 시 상세 지침 비활성화, 신고/도움 기본 UI는 유지. 오프라인에서는 서버 회수를 즉시 알 수 없다는 한계 표시, 만료 정책/검수 주기 승인 필요. 전화 화면 실행은 인터넷과 별개이나 실제 통화 가능 여부는 통신망/기기 상태에 따름. AED·재난 등 최신 정보는 오프라인 보장하지 않는다. 자동 신고·GPS 자동 전송 없음.
