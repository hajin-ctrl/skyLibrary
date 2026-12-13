# TASK-18 실제 검사 재현 및 차단 해소 가이드

**비공개 개발 환경 전용. 실제 학생 자료, 실사용 토큰 및 승인되지 않은 콘텐츠 사용 금지.** 이 단계의 배포 판정은 NO_GO. 다음 명령들은 실제 도구/계정/서버가 확보된 환경에서만 실행한다.

## 1. Python 3.12 clean 환경 및 보안
별도 신규 가상환경을 만들고 `python -m pip install -r backend/requirements-dev.txt`, `python -m pip check`를 실행. 변경한 후보 pin 3개는 이번 환경에서 다운로드 실패했다. 기존 pytest의 실제 설치 버전은 VALIDATION_TASK18.json에 기록. 환경을 새로 준비한 후 전 테스트 재실행과 버전 대조 필요. 현재 전역 환경의 MoviePy/Pillow 충돌은 프로젝트 전용 의존성 오류로 단정하지 않는다.

```bash
python -m pytest -q backend/tests
python -m scripts.validate_api_contract
python -m scripts.task09_content validate
python -m scripts.verify_task18_load
python -m scripts.verify_task16_tls
python -m scripts.verify_task16_backup
python -m scripts.verify_task13_jvm
python -m scripts.verify_task15_jvm
python -m scripts.verify_task17_jvm
python -m scripts.check_task15_syntax
```
기본 gate 전수 검사는 `.env` 없이 격리된 기본 설정에서 실행한다. 보안 도구를 신뢰된 배포처에서 설치하고 `pip-audit -r backend/requirements.txt -r backend/requirements-content.txt`, `bandit -r backend/app -f json`, `trivy fs --scanners vuln,secret,misconfig .` 등을 수행한다. 실제 이미지는 digest 고정 후 `trivy image --severity HIGH,CRITICAL <실제 검증된 이미지>` 및 SBOM 생성. 취약점별 실제 호출 가능성·수정·재시험·독립 검토를 남긴다. 이 단계에서 도구 설치·CVE DB 전수 조회는 미실행. 공개 권고 일부만 직접 대조했다.

## 2. PostgreSQL 및 실제 동시성
빈 폐기용 개발 Compose 또는 별도 비공개 staging. TASK-16 가이드의 서비스별 권한과 서버 비밀값 외부 보관을 준수한다. DB head 0006_privacy_runtime, 88개 테이블. 운영자 승인 없이는 운영 DB 사용 금지.

```bash
docker compose config --quiet
docker compose up -d --build --wait
# 새 일회용 DB만
docker compose exec -T api python -m scripts.verify_task17_pg --disposable
```
신규 `verify_task18_pg_refresh`는 **빈 일회용 DB, ENABLE_AUTH_TEST=true, auth 키, `task18-refresh@example.invalid`의 명시적 시험 허용 목록**이 필요하다. 실행 중 합성 계정을 실제 DB에 일시 커밋하고, 두 스레드의 refresh 경쟁 및 reuse로 session family 폐기 여부를 검사하고 해당 합성 계정을 제거한다. 도구/DB가 없어 이번에는 미실행. 실제 서버에서 `docker compose exec -T api python -m scripts.verify_task18_pg_refresh --disposable`. 기존 TASK-06~10 실제 DB 검증도 각 가이드에 따라 실행한다. 서비스 계정 권한은 staging `verify_db.sh` 사용. 모델 작업 중 회수 및 Outbox 실제 Redis 재시도는 별도 통합 환경에서 두 DB 세션, 모델 응답 지연, Redis 장애를 조합하여 테스트한다. 단위 테스트와 기존 PG advisory/row lock primitive 검사만으로 실제 업무 경쟁이 검증된 것은 아니다.

## 3. 실제 AI, 공공 API, SMTP, 중앙 서버
TASK-11~12 및 TASK-16 가이드에 따라 실제 모델 digest, API 이용조건·인증키·SMTP 설정 및 테스트 수신자, 비공개 HTTPS 도메인과 신뢰된 인증서를 준비. `probe-model`, `probe-state`, 실제 Provider refresh와 SMTP probe를 실행. 합성 응답을 실제 정보로 사용하지 않는다. DB/AI/Redis 장애 상황에서도 오프라인 기본 도움과 전화 화면 접근을 테스트한다. 운영자 승인 후 별도 staging에서 CPU/RAM/GPU, 동시 연결, AI 큐 대기·취소·시간 제한·재시작, 백업 DB 복구·롤백을 실제 측정한다. `verify_task18_load`는 오직 로컬 loopback 120개 HTTP 요청, 8 동시성의 간단한 무DB smoke이며 실제 운영 부하 평가 아님.

## 4. Android
JDK 17, Android SDK 35, build-tools 35, Gradle 8.9 설치 후 `cd android; gradle --no-daemon assembleDebug`. 현재 명령은 gradle 없음으로 실패. 실제 생성된 debug APK만 `apksigner verify --verbose --print-certs`와 `aapt2 dump badging` 검사. 갤럭시에서 테스트 IP를 허용한 실제 HTTPS staging, 별도 Wi-Fi 및 셀룰러 네트워크를 각각 사용. Media3·Room·WorkManager·Keystore·지도 SDK·접근성(글꼴 크기, TalkBack, 화면 회전, 터치 영역) 및 긴급 ACTION_DIAL 전화 화면을 실제 시험. 전화 실제 연결을 시험하지 않는다. 전체 컴파일 이전에는 APK 존재 또는 성공 주장 금지. Release variant는 계속 disabled.

## 5. 공식 콘텐츠 및 최종 승인
`EXPERT_EVALUATION_PROTOCOL.md` 및 `EXPERT_EVALUATION_STATUS.json` 참조. 실제 원본/권리/전문가/평가셋이 없는 현재 결과는 NOT_RUN. `REQUIREMENT_AUDIT_TASK18.csv`의 전체 119행에 코드와 검증 범위 및 남은 조건을 분리 기록했다. `SECURITY_FINDINGS.md`의 잔여 항목과 `VALIDATION_TASK18.json`의 외부 차단을 해소하고 독립 승인 전 공개 기능 플래그·Release APK는 켜지 않는다.
