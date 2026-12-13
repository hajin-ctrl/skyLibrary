# TASK-10 — RAG 시스템 개발 보고서 (부분 완료)

기준: SkyLibrary_New_TASK09.zip. 신규 개발 프로젝트만 사용. 이전 프로젝트의 가공 RAG나 영상 목록 재사용 없음.

## 구현
- 원문 권한 및 해시와 결합된 페이지/절 단위 청킹(1800 UTF-8 bytes, overlap 180; 조정 가능; 실제 토큰 수 별도 기록).
- Ollama `/api/tags` 및 `/api/embed` BGE-M3 실제 호출 adapter, 전체 SHA-256 digest 전후 확인, truncate=false, 1024차원 검증.
- PostgreSQL 기존 RAG 테이블에 staging 등록, 원문/추출본/매핑/청크/벡터 manifest 해시 검증. 학년·분류 및 하위 분류 필터, pgvector cosine exact search, BM25/한국어 어절+bigram, RRF, 어휘 재정렬.
- 공개 조회는 승인된 active index와 published_content 기반 뷰, passed extraction, 출처 및 manifest 검증을 요구한다. 실제 활성화 명령 없음. 일반 AI/콘텐츠 공개 플래그 기본 false. 긴급 지침과 교육 자료 분리, 미승인 데이터 공개/자동 생성 응답 금지.
- 내부 EducationSearch/EvidenceList/Citation 계약 연결 및 인용 메타데이터 비교. LLM 답변 생성, LangGraph, 전체 도구 dispatcher는 TASK-11.
- Hit@5, Recall@5, Precision@5, MRR@5 계산, 평가셋 hash와 결과 DB 기록. 합성 평가 결과는 자동 승인 근거가 아니며 invalid로 저장. 실제 90% 달성 미검증.
- 새 테이블/마이그레이션/HTTP route 없음: 총 85개 테이블, Alembic head 0004_learning_runtime, 기존 설계 135개 REST 작업/실제 등록 50개 유지. 이전 probe_dependencies의 오래된 revision 검사 수정. Dockerfile에 실제 콘텐츠 파서 의존성과 RAG CLI 포함; CI에 PG probe 추가. 별도 읽기 전용 자료 mount overlay.

## 실제 검증
- Python 3.13.5: 백엔드 69/69 (이전 46 + TASK-10 신규 23) 통과. 신규 테스트는 HTTP mock, 합성 청킹·권한/hash, 순위 계산, SQL dialect 컴파일, gate, manifest 변조, 출처 회수 시 대역 기반 재조회, 인용, 평가 지표. 실제 Ollama/pgvector 결과가 아님.
- 기존 API 계약 정적 검사 18/18 통과; TASK-09 후보 검증 통과(26 출처, 22 초안, 15 긴급 후보, 공개 0). Alembic heads 확인. Python compileall 및 YAML 구문 파싱 통과. TestClient 실제 앱 health 200/ready 503(미준비)/education videos 403(공개 제한)/AI chat 404(미구현). 외부 HTTP 서버는 이번 단계에서 실행하지 않음.
- 원본 ZIP 207개 파일 모두 경로 보존, 198개 바이트 동일, 9개 수정. 신규 18개, 통합 225개. ZIP 생성 후 testzip 검사.

## 미완료 / 차단
- 실제 신규 공식 원문 0, 원문 이용허가·전체 공식 세부 분류·교육 및 긴급 전문가 승인 미확보. 이번 ZIP의 실제 청크 0, 실제 벡터 0, 실제 공개 인덱스 0. DB에 자동 등록하지 않았다.
- PostgreSQL/psycopg/pgvector/Docker/Ollama 실행 환경 미확보. 통합 probe 작성했으나 미실행. 실제 BGE-M3 차원·토큰 수·GPU, 문서 검색 및 독립 평가셋 성능 미검증. HWP 변환 및 시각적 원문 검수 미완료. Docker 이미지/CI/Windows 실제 실행 미검증.
- BM25 초기 한국어 tokenizer, heuristic reranker, byte-budget 청킹은 성능평가 전 기준; 500–800 token target의 실제 분포 미검증. 학습된 reranker와 HNSW, 타임아웃/동시성/부하 미검증. 현재 max 10,000 후보의 정확 검색 개발용.
- 기존 TASK-09의 파일 hash별 새 문서 ID 방식 유지; 문서 계보, 서명된 전문가 승인, 원자적 활성 인덱스 전환/회수/rollback, DB 권한 분리 및 최종 응답 직전 재검증은 후속 TASK-11/14/16. 운영자 CLI의 권한 문서는 진짜 법적 이용허가를 자동 판정하지 않으며 접근이 통제된 개발 환경에서만 사용.
- 사용자 개인정보 공개 조건 및 미검수 공개 제한 유지. 실제 운영 배포 없음.

## 상태
119개 요구사항 유지. RAG-04/05/07/09/10/11 6개 MISSING→PARTIAL. MISSING 57, PARTIAL 58, IMPLEMENTED 4, VERIFIED 0, 전체 검증 NOT_TESTED 119. TASK-10은 코드 개발 완료 범위를 명시한 부분 완료이며 TASK-09의 원본/권리 보완이 계속 필요하다. 다음 TASK-11 프롬프트: `docs/NEXT_TASK11_PROMPT.md`.
