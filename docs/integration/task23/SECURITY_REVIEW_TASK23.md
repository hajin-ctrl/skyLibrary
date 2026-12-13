# TASK-23 보안 보완 및 한계

판정: PARTIAL / NO_GO. 새 운영 권한을 만들지 않았다. 이전 TASK18/19 보안 결과 및 미완료 조건을 유지한다.

| 항목 | 실제 변경 및 검사 | 잔여 위험 |
|---|---|---|
| S23-01 권리 증빙의 경로별 우회 | TASK09 운영 CLI, TASK10 공통 prepare/stage, TASK17 admin ingest, TASK22 intake에 같은 파일/기간/권리 검증. 추론 전후 검증. | 증빙 문서가 실제 이용허가인지 독립 확인 필요; 파일 저장소 운영자 신뢰 및 동시 파일 수정 방어 강화 필요 |
| S23-02 관리자 free-text 출처 허가 | 기존 admin_source_evidence.permission_ref를 task23-source-rights-v1 정규 JSON으로 저장. 원본 및 별도 증빙 SHA256, 검수자 실제 계정, 별도 활성 편집자, 명시 6개 권리, UTC 날짜, 90일 이하 DB 기간. | 예전 free-text 증빙은 새 승인/인덱스 검사에서 실패. 실제 DB 이전 및 원본별 증빙 새 등록 정책 필요. 기존 일반 교육 목록 SQL 조회를 모두 재작성한 것은 아님. |
| S23-03 임베딩의 권리 연결 | manifest rights_receipt_sha256 추가, 재색인 및 공개 RAG citation 시 현재 승인과 원본/권리 증빙 대조; 변경/누락 차단. 카드·퀴즈 파생 사용 전 adaptation 요구. | 기존 manifest는 새 검사 실패, 실제 모델 및 PG 대형 원문 검증 부하 미측정. 승인 전 재구축 필요. |
| S23-04 긴급 지침 | 온라인 상세 및 서명 번들 재구성 시 현재 원본/권리 증빙, 발행·작성·검수 분리, 만료 검사; 증빙 변경 시 상세 사용 실패. | 실제 전문가 검수 없음. 이미 오프라인인 기기의 즉시 회수 불가능. 원본 파일 재검사의 성능·장애 안전성을 실제 DB에서 확인 필요. |
| S23-05 경로 검사 | raw 내부 부모 이동·심볼릭 링크 제한. | 신뢰된 운영자 파일 저장소 및 쓰기 권한 격리, OS 파일 경합·악성코드 샌드박스 별도 필요. |
| S23-06 예약 재색인 | 독립 기본 비활성 flag, 설정된 합성 편집자/인증 버전/모델 digest 및 일별 중복키, 실행 직전 재검사. 기존 private staging Worker 사용. | 실제 PG 잠금/ACL·APScheduler·Celery 검증 필요. 예약은 새 원본 수집이나 자동 승인 아님; 불필요한 버전 누적/보존 정책 추가 필요. |

## 공개 권고 확인 (2026-12-13)
- PyJWT 공식 변경 이력: https://github.com/jpadilla/pyjwt/blob/master/CHANGELOG.rst
- PyJWT 공식 권고 목록: https://github.com/jpadilla/pyjwt/security/advisories
- pypdf 공식 권고 목록: https://github.com/py-pdf/pypdf/security/advisories (최근 권고 포함, 전체 영향도 평가 미완료)
- TASK18/19의 cryptography, PyJWT, pypdf 권고 및 후보 핀 유지. 이번 신규 버전 설치 실패; 기존 전역 환경 테스트로 대체. 후보 버전의 전체 취약점 부재/호환성을 보장하지 않는다.
- pip-audit / Trivy / Bandit / Syft 없음. 전체 CVE/컨테이너 SBOM/침투 검사 미실행. `installed_environment_inventory.json`은 현재 환경 패키지 인벤토리일 뿐 SBOM이나 공급망 승인 아님.
- pip check는 기존 MoviePy 2.2.1과 Pillow 12.3.0 충돌을 보고했다. Clean 설치 실패는 네트워크 차단과 일치하나 핀의 실제 설치 가능 여부도 별도 검증 필요.
- 법적 개인정보 처리, MFA 최종 복구, 실DB 백업·복원·삭제, FCM, Android 권한/웹뷰/지도/접근성, 외부망 침투·부하 및 실제 APK 서명은 여전히 미검증.
