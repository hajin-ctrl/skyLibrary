# Function Calling 내부 계약

`FUNCTION_CALLING.json`은 12개 도구의 입력과 결과 JSON Schema, 허용 모드, 시간 제한, 정책을 명시한다. `ai/contracts/tools.py`가 설계 원본이며 실제 함수 실행 코드가 아니다. 모델 tool calling에는 name/description/input_schema만 필요한 provider 형식으로 전달하고, 서버가 출력과 모드/권한 검증을 수행한다. `$defs` 및 cross-field validator는 실제 provider 호환성과 관계없이 서버에서 검증한다. 모델이 생성한 arguments는 신뢰하지 않는다. 함수명 allowlist, strict DTO, request-bound 권한, 출처/버전/최신성 확인, 출력 최대 크기와 요청 deadline. 임의 SQL/URL/셸 호출 및 자동 신고 불가.

| 도구 | 권한·실행 방식 |
|---|---|
| search_education_documents | 승인된 활성 교육 인덱스의 실제 근거 ID와 excerpt만, 최대 5 |
| search_emergency_guidelines | deterministic engine만; 모델에 자유 생성용 긴급 지침 미전달 |
| get_current_location | 앱 위치 요청 action, 직접 센서 접근 없음 |
| find_nearby_aed | 동의 후 앱 좌표를 신뢰된 gateway가 삽입; 모델 좌표는 무시/거부 |
| find_nearby_shelters | 위와 동일 및 재난 유형 필터 |
| get_disaster_alerts | coarse region, 갱신·가용 상태 |
| get_air_quality | 측정/경보 독립 |
| get_infection_information | 공식 출처 우선, 진단 금지 |
| get_learning_content | 공개 교육 콘텐츠만 |
| get_simulation_scenario | 공개 훈련 요약, 미공개 정답 제외 |
| get_card_news | KST 날짜의 승인된 최대 3개 |
| request_emergency_call_screen | deterministic engine만; 앱 사용자 탭으로 ACTION_DIAL |

일반 AI 사용자 turn당 도구 3회, 도구 인수 8KiB/결과 64KiB 이하 초기 권장, queue deadline 30초 목표 별도 부하 시험. 긴급 동기 경로는 이 제한과 모델을 기다리지 않고 안전 fallback. 도구 실패/timeout/quota는 오류 또는 unavailable로 처리하고 데이터 없음으로 바꾸지 않는다. 모델 호출 지원·JSON Schema 호환성은 TASK-11의 실제 Qwen/Ollama 환경에서 확인.

## 내부 JobEnvelope / JobResult
`backend/contracts/models.py`의 `JobEnvelope`(job_id,kind,request_id,actor_ref,scoped_resource_id,idempotency_key hash,deadline,schema_version), `JobResult`(job_id,status,result_ref,error_code,finished_at) 사용. 큐 메시지는 참조 ID만, 입력 원문·토큰·좌표·의료 정보 금지. jobs/outbox 동일 트랜잭션. Worker 실행 직전 소유권·권한·deadline 및 상태 검증, 중복 전달 idempotency, 취소시 late result 폐기. ephemeral 비긴급 입력 저장소는 암호화/TTL/백업 제외; 긴급 상태는 앱 메모리 또는 별도 최소 구조화 TTL 저장소. 사용자에게 반환하는 결과는 공개 REST DTO로 제한.
