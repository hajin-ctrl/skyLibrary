# TASK-22 공식 자료 확보·비공개 검수 작업 가이드

2026-12-13 KST. 개발 전용, PARTIAL / NO_GO. 신규 프로젝트 TASK21 기준. 원본 및 허가 증빙은 ZIP에 포함하지 않는다.

## 1. 공식 사이트에서 실제 원본 확보

- 학교안전지원시스템 전체 체계표 및 고시안: https://www.schoolsafe24.or.kr/front/rpstr/selectRpstrInfo.do?menuSn=185&rpstrPstSn=4885&upperMenuSn=148 (2025-08-29 게시, 2025-11-06 수정).
- 학년별 자료집: https://www.schoolsafe24.or.kr/front/rpstr/selectRpstrInfo.do?menuSn=185&rpstrPstSn=4886&upperMenuSn=148 (2025-08-29 게시, 2026-07-28 수정). 고등 고정기어·트랙 자전거 항목 이동, 초등 3~4 개인형 이동장치 관련 오토바이 안전 항목 삭제 공지 확인. 공지 내용만으로 원본 분류 확정 금지.
- 부산교육청 영역별 게시판: `GRADE_TAXONOMY_TASK22.csv`의 alternate_board. 35개 제목을 확인했지만 본문 전체 및 원본 버전 동일성 확인은 미완료.
- 교육부 콘텐츠 메타정보 XLSX 제공처: https://www.data.go.kr/data/15148674/fileData.do. 메타정보 자체의 이용조건과 개별 영상/자료의 이용조건은 다르다.
- 질병관리청 2025 심폐소생술 가이드라인: https://www.kdca.go.kr/injury/biz/injury/recsroom/ruleNdManual/ruleNdManualView.do?no=213 (2026-01-29 게시, 2026-02-09 수정). PDF 웹 텍스트 일부 접근은 가능했으나 실제 다운로드 및 페이지 이미지 검사 실패. 새 기준에 따라 기존 CPR 후보 검수 필요.

각 URL의 최신 게시·수정일, 실제 파일명·바이트·형식, 다운로드 시각, 제공기관, 접근 허가를 확인한다. 원본은 프로젝트 외부 제한 저장소에서 검사한 후 개발 환경 `data/raw/`에만 복사한다. ZIP 첨부는 허용된 압축을 별도 격리 환경에서 검사·해제하고, 구성 파일별 해시와 상위 ZIP 해시 관계를 보존한다. 기존 파이프라인은 일반 ZIP 자동 추출을 하지 않는다. HWP는 검증된 외부 변환기 및 원본 페이지 대응 검토 필요. 문서 자체를 신뢰 가능한 뷰어에서 열어 페이지/절을 대조할 것. 최신 여부는 재수집할 때 다시 확인한다.

## 2. 이용권 및 원본 확인

`RIGHTS_REVIEW_TASK22.csv`는 게시 페이지 표시조건 조사표이며 권리 승인표가 아니다. 각 원본/영상별 비공개 추출, 온라인 표시, 오프라인 배포, RAG 활용, 가공, 임베드의 허가를 별도로 확인한다. 공공누리 4유형은 출처표시·비상업·변경금지 조건이므로 변형 퀴즈, 요약, RAG, 앱 배포 등에 자동 적용하지 않는다. 제3자 권리·초상권·플랫폼 조건도 검토한다. 원본 파일 및 허가 증빙의 SHA-256을 계산하고 `PERMISSION_TEMPLATE_TASK22.json`을 복사해 실제 증빙을 기입한다. 빈 템플릿은 실행되지 않는다. 검수자와 작성자를 구분하고 증빙의 진위, 범위, 만료일을 사람이 확인한다. CLI는 문자열과 해시·형식 일치만 검사하며 실제 신원·법적 권리를 증명하지 않는다.

## 3. 실제 로컬 실행

프로젝트 루트, TASK21 개발 환경 및 Python 의존성 설치 후:

```bash
python -m scripts.task22_content validate
python -m scripts.task22_content register-new
python -m pytest -q backend/tests/test_task22_content.py
python -m scripts.validate_api_contract
```

`register-new` 기본은 dry-run이다. 격리된 개발 DB와 0006 마이그레이션 확인 후 `register-new --apply`로 신규 외부 영상 6개를 후보로만 등록한다. 운영 공개·승인 금지. TASK09 카탈로그와 별도 저장하여 기존 해시/ID 유지. 실제 DB 실행은 이번 환경에서 하지 않았다.

아래의 경로는 명령 예시이며 제공 파일이 아니다. 실제 운영자가 확보한 원본과 증빙으로만 실행한다.

```bash
python -m scripts.task22_content extract-local std-E12 data/raw/original.hwp data/raw/permission.json
python -m scripts.task22_content stage-check std-E12 data/raw/original.hwp data/raw/permission.json
python -m scripts.task22_content stage-private data/raw/intake_manifest.json --release 1
```

- extract-local: 원본·증빙 해시 및 기간·추출 범위 검사, 기존 TASK09 추출기 사용, 비공개 JSON 저장. PDF/HWP/HWPX/HTML 지원 조건은 기존 추출기 가이드 참조. ZIP 자체는 추출 입력 아님.
- stage-check: 추출 JSON의 정규 해시, 교육 전용 및 비긴급 자료 선언, RAG 이용허가, 학년별 실제 검수된 DB 분류 UUID와 매핑 증빙 확인. 최초 추출 후 실제 원문 대조하고 정규 해시를 기입해야 한다.
- stage-private: manifest는 `[{"source_id":"std-E12","original":"data/raw/original.hwp","permission":"data/raw/permission.json"}]` 형식. 최대 100개, 중복 원본 거부. 기본 dry-run. 전체 원문이 교육 전용임을 확인할 수 없으면 이 경로를 사용하지 않는다. 긴급 대응 지침은 별도 전문가 프로토콜 경로 사용.
- `--apply`는 실제 pgvector·BGE-M3·모델 digest 및 승인된 학년/분류 ID가 존재하는 격리 개발 환경에서만 허용. 기존 prepare/stage 호출로 청킹·임베딩 및 비공개 staging을 수행. 재추출·해시 재대조, 기존 릴리스 중복 차단. 실행 자체가 공개나 전문가 승인은 아님. 이 경로의 실제 모델/DB 적용은 미검증이다. 후보 등록의 기존 exact-match 조건 때문에 이미 검증/수정된 출처 레코드와 충돌할 수 있으므로 신규 후보 전용 DB에서만 사용하고 검증된 출처는 기존 관리자 ingest 경로를 별도 검토한다. 현재 TASK22 신규 영상·게시판 메타데이터는 RAG 원문 입력 대상 아님. 기존 다른 CLI 전체에 이번 추가 증빙 검사가 강제된 것은 아니다.

## 4. 콘텐츠 검수 및 평가

- `GRADE_TAXONOMY_TASK22.csv`: 학년×대분류의 게시 제목 확인표. 중분류·소분류의 빈 칸은 미확인, `GENERAL_CATEGORY_HINTS.csv`의 공통 중분류 25개는 학년별 2025 트리가 아니다. 실제 원본 locator와 버전·해시를 근거로 별도 매핑을 작성해 독립 검수한다.
- `VIDEO_VERIFICATION_TASK22.csv`: 18개 후보. 관찰된 임베드 참조 8개는 접속 실패로 실제 재생 확인이 아니다. 공식 상세 페이지 링크만 후보 카탈로그에 등록한다. 영상 전체 재생, 연령 적합성, 화면·자막·행동 내용, 최신 지침, 임베드 허용과 가공 허용을 확인하고 기존 TASK09 review 및 TASK14 독립 승인 절차를 사용한다.
- `CONTENT_REVIEW_QUEUE.json`: 기존 5개 퀴즈 묶음과 5개 훈련 초안 검수 작업, 카드 3개 주제 작업 지시. 새 공식 정답·행동·카드 본문은 작성하지 않았다.
- `EMERGENCY_REVIEW_QUEUE.json`: 15개 비실행 검수 양식. 전문가가 실제 원문, 필수 신고·행동·금지 행동, 모름/정정/복합 상황/회수·장애 분기를 원문과 대조해 독립 승인해야 한다. 현재 행동/분기는 비어 있고 실행 불가.
- TASK18 `EXPERT_EVALUATION_PROTOCOL.md` 및 TASK13 canonical seal, TASK14 RBAC/MFA/공개 분리를 사용한다. 독립 검수자와 승인 운영자가 실제로 평가한다. `EXPERT_REVIEW_TEMPLATE_TASK22.json`은 준비 양식일 뿐 승인 도구가 아니다.
- 실제 검수 평가셋과 실행 결과 없는 Hit@5, 위험 행동 및 필수 신고 누락 수치는 null. 검수 전 공개 인덱스 및 번들 생성 금지.
