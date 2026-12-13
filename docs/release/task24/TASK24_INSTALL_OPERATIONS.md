# TASK-24 설치 및 서버 운영 (비공개 개발 전용)

현재 NO_GO. APK가 없으므로 학생용 설치 파일을 제공하지 않는다. 기존 개발용 환경 구축 상세 절차: `../../environment/TASK21_RUN_GUIDE.md`, `../../deployment/TASK16_DEPLOY_GUIDE.md`, `../TASK19_INSTALL_OPERATIONS.md`, `../../integration/task23/TASK23_RUN_GUIDE.md` (이 파일 위치 기준). 실제 계정, API 키, 인증서 개인키, 승인 서명키는 저장소 밖에 둔다.

## 1. Windows/Ubuntu 개발 PC
Python 3.12, Docker Compose, JDK17, Gradle8.9, SDK35, Build Tools35.0.0을 공식 배포처에서 설치하고 버전 및 공식 체크섬을 확인한다. ZIP은 프로젝트 루트에서 실행한다. Windows PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements-dev.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m pytest -q backend/tests
.\.venv\Scripts\python.exe -m scripts.validate_api_contract
```
Ubuntu에서는 `python3.12 -m venv .venv` 후 `source .venv/bin/activate` 사용. 실제 후보 패키지 설치가 실패하거나 pip check가 실패하면 원인을 해결하고 재실행한다. 비공개 GitHub 저장소에서 기존 `.github/workflows/task21-environment.yml` 수동 실행도 가능하나 이번에 실행하지 않았다. Debug 산출물은 실제 빌드 성공 시에만 사용한다.

## 2. 중앙 스테이징 서버
기존 TASK16/21 가이드대로 실제 Ubuntu에 Docker·Nginx 및 실제 사설 테스트 IP 허용 목록, 공인 인증서, 도메인, 접근 통제·비밀 환경 설정을 준비한다. 실제 서버 운영자가 `SKY_STAGE_DIR` 등을 구성한 뒤 `infrastructure/staging/stage.sh config --quiet`, `infrastructure/staging/stage.sh up -d --build --wait --wait-timeout 240` 수행. 실제 일회용 PG에서 `verify_db.sh`, `verify_task17_pg --disposable`, `verify_task18_pg_refresh --disposable`, `verify_task21_pg --disposable` 조건을 확인 후 실행. 테스트 DB 전용이며 운영 DB에 합성 데이터를 넣지 않는다. 스키마 head `0006_privacy_runtime` 유지. 권리 증빙은 TASK23 가이드대로 실제 파일 및 독립 증빙을 다시 등록하고 기존 기록을 보존한다. Redis/Celery/Ollama/SMTP/API는 실제 키와 승인된 비공개 환경에서 확인한다. 백업 복원은 별도의 일회용 복구 환경에서 검증한다.

## 3. Android
JDK17 및 SDK35에서 실제 비공개 중앙 HTTPS 도메인을 확보한 경우에만 개발자 빌드 설정에 고정한다. `DOMAIN`은 사용자가 실제 확인한 도메인 환경변수이다.

```bash
gradle -p android --no-daemon assembleDebug lintDebug testDebugUnitTest "-PskyDebugBaseUrl=https://$DOMAIN/api/v1/"
```
실제 파일이 생성되면 `android/app/build/outputs/apk/debug/app-debug.apk`의 서명·패키지명(kr.skylibrary.app.dev)·버전·SHA-256을 검사한다. 허용된 성인 테스터 갤럭시에만 설치하여 다른 Wi-Fi와 LTE/5G, 영상/지도/Room/WorkManager/권한/접근성/회수/오프라인 경로를 검증한다. 실제 긴급기관 전화 발신을 하지 말고 사용자 탭 다이얼 화면까지만 검사한다. Debug를 Release로 표시하지 않는다.

## 4. 보안·릴리스
신뢰된 보안 도구 설치 후 pip-audit, Bandit, 실제 이미지 digest별 Syft SBOM·Trivy 및 Android 의존성 검사를 실행한다. `python -m scripts.task19_preflight`는 NO_GO/exit2로 차단한다(읽기 전용 인벤토리 `--inventory-only`는 성공해도 승인 아님). 실제 서명된 별도 Release 후보가 존재하고 독립 승인된 경우에만 `scripts.verify_task19_apk`를 사용한다. 현재 Release variant 및 서버 공개 플래그를 변경하지 않는다. `RELEASE_GATE_TASK24.md`의 모든 항목 해결 및 독립 승인을 거쳐 별도 재심사해야 한다.

최종 목표는 승인된 중앙 HTTPS 주소가 APK에 내장되어 사용자가 APK만 설치하면 되는 구조이다. 일반 사용자는 Python/Docker/Ollama 설치나 수동 IP 입력·동일 Wi-Fi·USB 연결이 필요하지 않도록 설계했으나 실제 서비스 검증은 아직 하지 못했다.
