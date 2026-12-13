# pgvector 및 RAG 인덱스 설계
- BGE-M3 dense 1024차원 후보, `vector(1024)` + 모델 digest/config. 실제 Ollama 응답 길이, 유한 값, 비영벡터, 모델 digest 확인 후 TASK-05/10에서 확정. 차원 변경 시 별도 테이블/마이그레이션 및 재임베딩; 혼용 금지.
- 문서 version → chunk(ordinal, locator, SHA-256) → embedding(chunk+model unique) → index membership(index+chunk unique) → index release. FK로 모델·청크 일치. 교육용 공개 검색만, 긴급 프로토콜은 별도 규칙 저장소. 청킹/검색 후보 수는 TASK-02 초기값 유지.
- 초기에는 소규모 정확 검색 사용. 아래는 파라미터 바인딩 개념 SQL, 실행용 literal 아님. 공개 조건+학년 및 분류 먼저 적용, top-k 이후 출처/회수 재검사. 유효 결과 부족 시 근거 없음 응답. 단일 active release partial unique. 준비→평가→승인→트랜잭션 내 이전 retired/새 active. 실패 시 이전 유효 버전 유지하되 회수본 재활성 금지. RAG 평가 지표/데이터셋 digest 저장.
```sql
SELECT p.chunk_id, p.body, p.locator,
       p.embedding <=> CAST(:query_vector AS vector(1024)) AS distance
FROM skylibrary.public_rag_candidates p
WHERE EXISTS (SELECT 1 FROM skylibrary.content_grade_mappings g
              WHERE g.version_id=p.document_version_id AND g.grade_code=:grade_code)
ORDER BY distance, p.chunk_id LIMIT :k;
```
분류 선택 시 content_category_mappings EXISTS를 추가. keyword는 한국어 형태소/토큰화 평가 후 search_terms 적재 및 GIN 검색 또는 BM25 별도 구현. GIN/ts_rank 자체는 BM25가 아님. RRF 결합 + reranker 평가 후 적용. SQL 파라미터는 SQLAlchemy driver에 맞게 변환.
- ANN 선택지: PostgreSQL/pgvector 버전 호환 확인 및 정확 검색 대비 Recall@K/Hit@5 평가 후 `CREATE INDEX ... ON skylibrary.rag_embeddings USING hnsw (embedding vector_cosine_ops)`를 별도 migration으로 적용. ANN 후보에서 공개 조건/학년 필터 후 결과 부족 가능: overfetch/iterative scan 지원 확인, 정확 검색 fallback. HNSW를 생성한 것으로 표시하지 않는다. pgvector 기본 설치 및 활성화, role 권한 및 실제 계획 확인 필요.
- 공개 인덱스 초기 멤버 0건, 프로토콜 0건. 실제 문서/모델/검수/검색 평가 없음.
