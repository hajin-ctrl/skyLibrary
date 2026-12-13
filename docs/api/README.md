# TASK-04 REST API 상세 설계

TASK-03 스키마와 TASK-02 경계를 유지한다. 이번 단계는 실행 가능한 API 서버가 아니라 **실행 가능한 Pydantic 계약 코드와 정적 API 설계**이다. FastAPI 라우터, 의존성, 권한·DB 서비스, Celery, AI 모델 및 공공 API는 후속 구현 대상이다.

- `openapi.yaml` / `openapi.json`: OpenAPI 3.1 계약, 상대 URL `/api/v1`, 요청·응답·query/path/header 스키마 및 권한.
- `ENDPOINTS.csv` / `ENDPOINTS.md`: 전체 REST 작업, DB 매핑, 권한 및 처리 규칙.
- `API_RULES.md`: 공통 응답, 보안, 상태 전이, 데이터 공개, 외부 API 처리.
- `FUNCTION_CALLING.json`: 12개 내부 도구 입출력 JSON Schema, 모드/시간 제한.
- `FUNCTION_CALLING.md`: 실행 권한 및 내부 작업 계약.
- `ERROR_CODES.json`: HTTP 오류코드 사전.
- `EXAMPLES.json`: 합성 요청/응답 예제(실제 서비스 데이터 아님).
- `REQUIREMENTS_TRACE_TASK04.csv`: 119개 요구사항과 관련 계약/후속 구현.
- `VALIDATION_REPORT.json`: 실제 실행한 정적 및 DTO 검증 결과.
- `backend/contracts/models.py`, `routes.py`, `ai/contracts/tools.py`: 설계 원본.

Python Pydantic v2 설치 환경에서 `python scripts/generate_api_contract.py`, `python scripts/validate_api_contract.py` 실행. 버전 고정 및 FastAPI 실제 연동은 TASK-05/06. 생성 JSON의 schema를 Android client 설계의 기준으로 삼고, 교차 필드 및 서버 검증 규칙은 별도 문서를 함께 적용한다. 모든 엔드포인트는 아직 미배포 상태이다.
